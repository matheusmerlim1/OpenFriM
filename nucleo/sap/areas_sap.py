"""Cargas de área (one way / two way) e áreas na malha, com as regras do SAP2000."""
from __future__ import annotations
import math
import numpy as np
from nucleo import areas as AR
from nucleo.modelo import Modelo
from nucleo.sap.modelo_sap import CargaBarra, ModeloSAP, Padrao
from nucleo.sap.constantes import DIRECOES, GRAVIDADE, SAP_PARA_MASTAN


def _geometria_barras(m: ModeloSAP):
    """Nomes e extremidades (arrays nb×3) das barras — calculado uma vez por leitura para _barras_na_borda."""
    nomes = list(m.barras)
    XI = np.array([m.juntas[m.barras[f]["i"]] for f in nomes], float).reshape(-1, 3)
    XJ = np.array([m.juntas[m.barras[f]["j"]] for f in nomes], float).reshape(-1, 3)
    return nomes, XI, XJ


def _barras_na_borda(m: ModeloSAP, pa: np.ndarray, pb: np.ndarray, geo=None):
    """Barras colineares com a borda pa→pb: [(frame, s_ini, s_fim)] em coordenada s ao longo da borda.
    Vetorizado: com 16 mil nós e 1 mil barras a versão laço levava ~11 min por arquivo (P68, 08/dez)."""
    nomes, XI, XJ = geo[:3] if geo is not None else _geometria_barras(m)
    if geo is not None and len(geo) > 3:              # cache por borda (áreas vizinhas e vários padrões repetem bordas)
        ka, kb = tuple(np.round(pa, 3)), tuple(np.round(pb, 3))
        if (kb, ka) in geo[3]:
            res, L = geo[3][(kb, ka)]
            return [(f, L - si, L - sj) for f, si, sj in res], L
        if (ka, kb) not in geo[3]:
            geo[3][(ka, kb)] = _barras_na_borda(m, pa, pb, geo[:3])
        return geo[3][(ka, kb)]
    L = float(np.linalg.norm(pb - pa))
    u = (pb - pa) / L
    tol = 1e-3 * max(L, 1)
    di = np.linalg.norm(np.cross(XI - pa, u), axis=1)
    dj = np.linalg.norm(np.cross(XJ - pa, u), axis=1)
    si, sj = (XI - pa) @ u, (XJ - pa) @ u
    ok = (di <= tol) & (dj <= tol) & (np.maximum(si, sj) > 1e-6) & (np.minimum(si, sj) < L - 1e-6)
    return [(nomes[k], float(si[k]), float(sj[k])) for k in np.flatnonzero(ok)], L


def eixos_area(cantos: list, angulo: float = 0.0):
    """Eixos locais 1, 2, 3 de uma área do SAP2000: 3 normal (regra da mão direita na ordem dos nós); 2 com
    componente +Z (área horizontal: 2 = +Y); 1 = 2 × 3; girados de `angulo` graus em torno de 3."""
    P = np.array(cantos, float)
    n = np.zeros(3)
    for k in range(len(P)):
        n += np.cross(P[k], P[(k + 1) % len(P)])
    e3 = n / np.linalg.norm(n)
    if math.hypot(float(e3[0]), float(e3[1])) < 1e-3:     # horizontal como o SAP2000: sen(3, Z) < 10⁻³
        e2 = np.array([0, 1.0, 0])
    else:
        z = np.array([0, 0, 1.0])
        e2 = z - (z @ e3) * e3
        e2 /= np.linalg.norm(e2)
    e1 = np.cross(e2, e3)
    a = math.radians(angulo)
    if a:
        e1, e2 = math.cos(a) * e1 + math.sin(a) * e2, -math.sin(a) * e1 + math.cos(a) * e2
    return e1, e2, e3


def _aplicar_borda(m, pad, dirg, pa, pb, perfil, nos_canto, modo, aviso, geo=None):
    """perfil = [(s0, s1, q0, q1)] força/comprimento ao longo da borda pa→pb → cargas nas barras da borda; borda sem
    barra: resultante para os nós dos cantos (modo 'canto')."""
    fr, L = _barras_na_borda(m, pa, pb, geo)
    if not fr:
        tot = sum((q0 + q1) / 2 * (s1 - s0) for s0, s1, q0, q1 in perfil)
        mom = sum((s1 - s0) * (q0 * (2 * s0 + s1) + q1 * (s0 + 2 * s1)) / 6 for s0, s1, q0, q1 in perfil)
        if abs(tot) < 1e-12:
            return
        xb = mom / tot if L > 0 else 0.0
        for j, peso in ((nos_canto[0], 1 - xb / L), (nos_canto[1], xb / L)):
            pad.nos.append((j, np.r_[dirg * tot * peso, 0, 0, 0]))
        aviso("carga de área em borda sem barra foi para os nós dos cantos")
        return
    for f, si, sj in fr:
        lo, hi = sorted((si, sj))
        trechos = []
        for s0, s1, q0, q1 in perfil:
            a, b = max(lo, s0), min(hi, s1)
            if b <= a + 1e-9:
                continue
            q = lambda s: q0 + (q1 - q0) * (s - s0) / (s1 - s0) if s1 > s0 else q0   # noqa: E731
            da, db = abs(a - si), abs(b - si)
            trechos.append((min(da, db), max(da, db), q(a) if da <= db else q(b), q(b) if da <= db else q(a)))
        if trechos:
            pad.barras.append(CargaBarra(f, dirg, trechos))


def _um_sentido(cantos, e1, e2, w):
    """One way: faixas paralelas ao eixo 1; metade da carga de cada faixa vai para cada borda onde a faixa termina.
    Devolve {k_borda: [(s0, s1, q0, q1)]} — exato (linear por partes) para polígono convexo."""
    P = np.array(cantos, float)
    n = len(P)
    u, v = P @ e1, P @ e2
    cortes = sorted(set(np.round(v, 9)))
    perfis = {k: [] for k in range(n)}
    for t0, t1 in zip(cortes[:-1], cortes[1:]):
        if t1 - t0 < 1e-9:
            continue
        tm = (t0 + t1) / 2
        cruz = []
        for k in range(n):
            va, vb = v[k], v[(k + 1) % n]
            if min(va, vb) - 1e-12 <= tm <= max(va, vb) + 1e-12 and abs(vb - va) > 1e-12:
                cruz.append(k)
        if len(cruz) < 2:
            continue

        def ponto(k, t):
            va, vb = v[k], v[(k + 1) % n]
            r = (t - va) / (vb - va)
            return u[k] + r * (u[(k + 1) % n] - u[k]), r

        lado = sorted(cruz, key=lambda k: ponto(k, tm)[0])
        k_in, k_out = lado[0], lado[-1]
        for k in (k_in, k_out):
            Lk = float(np.linalg.norm(P[(k + 1) % n] - P[k]))
            dv_ds = abs(v[(k + 1) % n] - v[k]) / Lk
            vals = []
            for t in (t0, t1):
                larg = ponto(k_out, t)[0] - ponto(k_in, t)[0]
                vals.append((ponto(k, t)[1] * Lk, w * larg / 2 * dv_ds))
            (sa, qa), (sb, qb) = sorted(vals)
            perfis[k].append((sa, sb, qa, qb))
    return perfis


def _dois_sentidos_retangulo(cantos, w):
    lados = [np.linalg.norm(cantos[(k + 1) % 4] - cantos[k]) for k in range(4)]
    h = min(lados) / 2                         # linhas de ruptura a 45°
    perfis = {}
    for k in range(4):
        L = lados[k]
        pts = sorted({0.0, min(h, L / 2), max(L - h, L / 2), L})
        q = lambda s, L=L: w * min(s, L - s, h)     # noqa: E731
        perfis[k] = [(a, b, q(a), q(b)) for a, b in zip(pts[:-1], pts[1:]) if b > a]
    return perfis


def _retangulo(cantos) -> bool:
    if len(cantos) != 4:
        return False
    lados = [np.linalg.norm(cantos[(k + 1) % 4] - cantos[k]) for k in range(4)]
    d1, d2 = np.linalg.norm(cantos[2] - cantos[0]), np.linalg.norm(cantos[3] - cantos[1])
    return abs(lados[0] - lados[2]) < 1e-3 * lados[0] and abs(lados[1] - lados[3]) < 1e-3 * lados[1] and \
        abs(d1 - d2) < 1e-3 * d1


def _cargas_de_area(m: ModeloSAP, T: dict, modo: str, rj=None, f_area: float = 1.0, aviso=lambda t: None,
                    fL: float = 1.0):
    rj = rj or (lambda x: int(float(x)))
    areas = {}
    for r in T.get("CONNECTIVITY - AREA", []):
        n = int(r.get("NumJoints", 4))
        areas[str(r["Area"])] = [rj(r[f"Joint{k}"]) for k in range(1, n + 1) if f"Joint{k}" in r]
    ang = {str(r["Area"]): float(r.get("Angle", 0.0) or 0.0) for r in T.get("AREA LOCAL AXES ASSIGNMENTS 1 - TYPICAL", [])}
    regs = [(r, r.get("DistType", "Two way")) for r in T.get("AREA LOADS - UNIFORM TO FRAME", [])]
    if T.get("AREA LOADS - UNIFORM"):
        aviso("carga uniforme em área-casca (sem barra para receber) distribuída às barras das bordas em duas direções")
        regs += [(r, "Two way") for r in T["AREA LOADS - UNIFORM"]]
    # peso próprio das áreas com seção (Shell/Plate/Membrane): γ·t·WMod por padrão com SelfWtMult, em duas direções
    secs = {str(r["Section"]): r for r in T.get("AREA SECTION PROPERTIES", []) if str(r.get("Section", "")) != "None"}
    com_secao = [r for r in T.get("AREA SECTION ASSIGNMENTS", []) if str(r.get("Section")) in secs]
    if com_secao:
        aviso(f"{len(com_secao)} área(s) com seção de casca/membrana: entram só como peso (distribuído às barras das "
              f"bordas); a rigidez da chapa não entra na análise")
    for r in T.get("AREA SECTION ASSIGNMENTS", []):
        sec = secs.get(str(r.get("Section")))
        if not sec or str(r["Area"]) not in areas:
            continue
        mat = m.materiais.get(str(r.get("MatProp")) if str(r.get("MatProp", "Default")) != "Default" else str(sec.get("Material")))
        t = float(sec.get("Thickness", 0.0) or 0.0) * fL
        q = (mat or {}).get("gama", 0.0) * t * float(sec.get("WMod", 1.0) or 1.0)
        for pad in m.padroes.values():
            if pad.peso_proprio and q:
                regs.append(({"Area": r["Area"], "LoadPat": pad.nome, "Dir": "Gravity", "UnifLoad": q * pad.peso_proprio,
                              "_convertida": True}, "Two way"))
    geo = (*_geometria_barras(m), {}) if regs else None
    for r, tipo in regs:
        if r.get("Type", "Force") not in ("Force", None) or "UnifLoad" not in r:
            continue
        nos = areas.get(str(r["Area"]))
        if not nos:
            continue
        cantos = [m.juntas[j] for j in nos]
        w = float(r["UnifLoad"]) * (1.0 if r.get("_convertida") else f_area)
        nome = str(r.get("Dir", "Gravity"))
        e1, e2, e3 = eixos_area(cantos, ang.get(str(r["Area"]), 0.0))
        if nome in DIRECOES:
            dirg = DIRECOES[nome]
        elif nome in ("1", "2", "3"):
            dirg = {"1": e1, "2": e2, "3": e3}[nome]
        else:
            proj = {"Grav Proj": GRAVIDADE, "X Proj": DIRECOES["X"], "Y Proj": DIRECOES["Y"], "Z Proj": DIRECOES["Z"]}
            if nome not in proj:
                aviso(f"carga de área na direção '{nome}' ignorada")
                continue
            dirg = proj[nome]
            w *= abs(e3 @ dirg)                       # por área projetada → por área real
        pad = m.padroes[r["LoadPat"]]
        if tipo == "One way":
            perfis = _um_sentido(cantos, e1, e2, w)
        elif _retangulo(cantos):
            perfis = _dois_sentidos_retangulo(np.array(cantos), w)
        else:
            aviso("carga de área Two way em área não retangular aproximada por metade em cada direção local")
            p1, p2 = _um_sentido(cantos, e1, e2, w / 2), _um_sentido(cantos, e2, e1, w / 2)
            perfis = {k: p1[k] + p2[k] for k in p1}
        for k, perfil in perfis.items():
            if perfil:
                pa, pb = cantos[k], cantos[(k + 1) % len(cantos)]
                _aplicar_borda(m, pad, dirg, pa, pb, perfil, (nos[k], nos[(k + 1) % len(nos)]), modo, aviso, geo)


def _areas_nativas(m: ModeloSAP, T: dict, rj, fF: float = 1.0, fL: float = 1.0) -> None:
    """Áreas gravadas por escrever_s2k: seções (tipo do programa), conectividade, seção de cada área e cargas."""
    for r in T.get("OPENSEES INTERFACE - SECOES DE AREA", []):
        mat = str(r.get("Material", "-"))
        m.secoes_area[str(r["Secao"])] = AR.secao_area_padrao(str(r["Tipo"]), "" if mat == "-" else mat,
                                                              float(r.get("Espessura", 0.0) or 0.0) * fL,
                                                              str(r.get("Distribuicao", "Two way")))
    secao, extra = {}, {}
    for r in T.get("OPENSEES INTERFACE - AREAS", []):
        if str(r["Area"]) == "_malha":
            m.malha_area = float(r["Secao"]) * fL
        else:
            secao[str(r["Area"])] = str(r["Secao"])
            if str(r.get("Chapa", "-")).startswith("reforco:"):   # área de um reforço (nucleo.acessorios)
                extra[str(r["Area"])] = {"reforco": str(r["Chapa"])[8:]}
            elif str(r.get("Chapa", "-")) != "-":                # área de uma chapa (nucleo.chapas)
                extra[str(r["Area"])] = {"chapa": str(r["Chapa"]), "malha": float(r.get("Malha", 0) or 0) * fL}
    ra = {}
    for r in T.get("CONNECTIVITY - AREA", []):
        n = int(float(r.get("NumJoints", 4)))
        nome = str(r["Area"])
        try:
            k = int(float(nome))
        except ValueError:
            k = max(m.areas, default=0) + 1
            m.rotulos.setdefault("areas", {})[k] = nome
        ra[nome] = k
        m.areas[k] = {"nos": [rj(r[f"Joint{i}"]) for i in range(1, n + 1)], "secao": secao.get(nome, ""),
                      **extra.get(nome, {})}
    for tab in ("AREA LOADS - UNIFORM TO FRAME", "AREA LOADS - UNIFORM"):
        for r in T.get(tab, []):
            k = ra.get(str(r["Area"]))
            if k is None or r["LoadPat"] not in m.padroes:
                continue
            d = str(r.get("Dir", "Gravity"))
            v = GRAVIDADE if d == "Gravity" else DIRECOES.get(d)
            if v is None:
                continue
            m.padroes[r["LoadPat"]].areas.append(AR.CargaArea(k, np.array(v, float), float(r["UnifLoad"]) * fF / fL ** 2))


def _tipo_area(m: ModeloSAP, a: dict) -> str:
    return (m.secoes_area.get(a.get("secao")) or {}).get("tipo", "carga")


def _cargas_area_analise(m: ModeloSAP, casos, cargas_barra: dict, nodais: dict, peso_padrao) -> dict:
    """Cargas de área da combinação: áreas sem rigidez (carga, diafragma, corpo) → barras das bordas (uma ou duas
    direções, como o "Uniform to Frame" do SAP2000); áreas de casca → {área: vetor N/mm²} (vão aos nós da malha),
    com o peso próprio γ·t da casca nos padrões com peso próprio."""
    casca: dict = {}
    if not m.areas:
        return casca
    geo = None
    for caso, fc in casos:
        p = peso_padrao(caso)
        for ca in getattr(p, "areas", []):
            a = m.areas.get(ca.area)
            if a is None:
                continue
            tipo = _tipo_area(m, a)
            w = np.asarray(ca.direcao, float) * ca.q * fc
            if tipo in AR.COM_RIGIDEZ:
                casca[ca.area] = casca.get(ca.area, np.zeros(3)) + w
                continue
            if geo is None:
                geo = (*_geometria_barras(m), {})
            P = AR.cantos(m, ca.area)
            _, e1, e2, e3 = AR.plano(P)
            q = float(np.linalg.norm(w))
            if q < 1e-15:
                continue
            dirg = w / q
            if (m.secoes_area.get(a["secao"]) or {}).get("distribuicao", "Two way") == "One way":
                perfis = _um_sentido(list(P), e1, e2, q)
            elif _retangulo(list(P)):
                perfis = _dois_sentidos_retangulo(np.array(P), q)
            else:
                p1, p2 = _um_sentido(list(P), e1, e2, q / 2), _um_sentido(list(P), e2, e1, q / 2)
                perfis = {k: p1[k] + p2[k] for k in p1}
            tmp = Padrao("_area")
            nos = a["nos"]
            for k, perfil in perfis.items():
                if perfil:
                    _aplicar_borda(m, tmp, dirg, P[k], P[(k + 1) % len(P)], perfil, (nos[k], nos[(k + 1) % len(nos)]),
                                   "canto", lambda t: None, geo)
            for cb in tmp.barras:
                cargas_barra.setdefault(cb.barra, []).append((cb.direcao, cb.trechos))
            for j, F in tmp.nos:
                nodais[j] = nodais.get(j, np.zeros(6)) + F
        if p.peso_proprio:
            for k, a in m.areas.items():
                s = m.secoes_area.get(a["secao"]) or {}
                if s.get("tipo") in AR.COM_RIGIDEZ:
                    gama = m.materiais.get(s.get("Material"), {}).get("gama", 0.0)
                    w = GRAVIDADE * gama * float(s["espessura"]) * p.peso_proprio * fc
                    casca[k] = casca.get(k, np.zeros(3)) + w
    return casca


def _areas_na_malha(m: ModeloSAP, mod: Modelo, mapa: dict, novo_no, mat_id: dict, cargas_casca: dict,
                    tamanho: float, malhas: dict | None = None) -> None:
    """Cascas → malha de elementos de 4 nós (mod.cascas); diafragma/corpo → equações (mod.restricoes_lin).
    Nós da malha que coincidem (a menos de 1 mm) com nós já criados (cantos, cortes das barras) são
    reaproveitados; malhas = as feitas antes das barras (nucleo.sap.chapas_sap)."""
    mod.cascas, mod.restricoes_lin = [], []
    mapa["cascas"] = {}
    if not m.areas:
        return
    from nucleo.sap.chapas_sap import Localizador, ligacao_rotulada
    loc = Localizador()
    pre = {n.id for n in mod.nos}                     # nós das barras/juntas (antes das malhas)
    inat = {mapa["juntas"][j] for j in mapa.get("inativos", [])}
    for n in mod.nos:
        if n.id not in inat:
            loc.por((n.x, n.y, n.z), n.id)

    def no_em(p_sap):
        pm = SAP_PARA_MASTAN @ np.asarray(p_sap, float)
        k = loc.achar(pm)
        if k is None:
            k = novo_no(p_sap)
            loc.por(pm, k)
        return k
    inativos = set(mapa.get("inativos", []))
    tam = float(getattr(m, "malha_area", 0) or tamanho)
    for k, a in sorted(m.areas.items()):
        s = m.secoes_area.get(a["secao"]) or {}
        tipo = s.get("tipo", "carga")
        P = AR.cantos(m, k)
        if tipo in AR.RESTRICAO:
            nos = [mapa["juntas"][j] for j in a["nos"] if j not in inativos]
            nos = list(dict.fromkeys(nos))
            if len(nos) >= 2:
                pts = np.array([[mod.no(n).x, mod.no(n).y, mod.no(n).z] for n in nos])
                mod.restricoes_lin.append((nos, AR.equacoes(pts, tipo)))
            continue
        if tipo not in AR.COM_RIGIDEZ:
            continue
        mt = m.materiais[s["Material"]]
        if malhas and k in malhas:
            pts, elem = malhas[k]["pts"], malhas[k]["elem"]
        else:
            pts, elem = AR.malha(P, tam)
        ids = []
        perto = np.linalg.norm(np.asarray(pts, float)[:, None, :] - P[None, :, :], axis=2) < 1e-6   # (k, cantos)
        canto = np.where(perto.any(axis=1), perto.argmax(axis=1), -1).tolist()    # 1º canto perto, como o next()
        for p, c in zip(pts, canto):
            ids.append(mapa["juntas"][a["nos"][c]] if c >= 0 else no_em(p))
        if ligacao_rotulada(m, a):                    # chapa rotulada: nó próprio, só as translações iguais às da viga
            for i, n in enumerate(ids):
                if n in pre:
                    ids[i] = novo_no(pts[i])
                    mod.vinculos.append((n, ids[i], (True,) * 3 + (False,) * 3))
        F = AR.nodais_uniforme(pts, elem, cargas_casca.get(k, np.zeros(3))) if k in cargas_casca else None
        if F is not None:
            for i, fm in enumerate((F @ SAP_PARA_MASTAN.T).tolist()):   # = SAP_PARA_MASTAN @ f3 (permutação/sinal)
                n = mod.no(ids[i])
                c = n.carga
                n.carga = (c[0] + fm[0], c[1] + fm[1], c[2] + fm[2], c[3] + 0.0, c[4] + 0.0, c[5] + 0.0)
        lista = []
        for e in elem:
            mod.cascas.append({"nos": [ids[i] for i in e], "E": mt["E"], "nu": mt["nu"], "t": float(s["espessura"]),
                               "tipo": tipo, "area": k})
            lista.append(len(mod.cascas) - 1)
        mapa["cascas"][k] = lista
