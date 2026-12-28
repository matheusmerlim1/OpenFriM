"""Cargas de área (one way / two way) e áreas na malha, com as regras do SAP2000."""
from __future__ import annotations
import numpy as np
from nucleo import areas as AR
from nucleo.modelo import Modelo
from nucleo.sap.modelo_sap import ModeloSAP, Padrao
from nucleo.sap import areas_sap_bordas as _AB
from nucleo.sap.constantes import GRAVIDADE, SAP_PARA_MASTAN


# bordas e repartição da carga: em nucleo/sap/areas_sap_bordas (rodada 21); os mesmos nomes aqui
(_geometria_barras, _barras_na_borda, eixos_area, _aplicar_borda, _um_sentido, _dois_sentidos_retangulo,
 _retangulo) = (_AB._geometria_barras, _AB._barras_na_borda, _AB.eixos_area, _AB._aplicar_borda, _AB._um_sentido,
                _AB._dois_sentidos_retangulo, _AB._retangulo)


def nos_das_areas(T: dict) -> dict:
    """{área: [nós]} de CONNECTIVITY - AREA, juntando as linhas de continuação do SAP2000 (área com mais de 4 nós:
    "Area=X Joint1=…" sem NumJoints, de 4 em 4 — erros-32; antes o 5º nó em diante se perdia ou dava KeyError)."""
    out: dict = {}
    for r in T.get("CONNECTIVITY - AREA", []):
        nome = str(r["Area"])
        js = [r[f"Joint{k}"] for k in range(1, 5) if f"Joint{k}" in r]
        if "NumJoints" in r or nome not in out:
            n = int(float(r.get("NumJoints", len(js)) or len(js)))
            out[nome] = (n, [*js, *(r[f"Joint{k}"] for k in range(5, n + 1) if f"Joint{k}" in r)])
        else:
            out[nome][1].extend(js)
    return {a: js[:n] for a, (n, js) in out.items()}


def _cargas_de_area(m: ModeloSAP, T: dict, modo: str, rj=None, f_area: float = 1.0, aviso=lambda t: None,
                    fL: float = 1.0):
    rj = rj or (lambda x: int(float(x)))
    areas = {a: [rj(j) for j in js] for a, js in nos_das_areas(T).items()}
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
        from nucleo.sap.areas_terceiros import direcao      # erros-39: Dir=3 lido como 3.0 também
        x = direcao(nome, cantos, ang.get(str(r["Area"]), 0.0))
        if x is None:
            aviso(f"carga de área na direção '{nome}' ignorada")
            continue
        dirg, w = np.asarray(x[0], float), w * x[1]         # projetada: por área projetada → por área real
        pad = m.padroes[r["LoadPat"]]
        if tipo == "One way":
            perfis = _um_sentido(cantos, e1, e2, w)
        elif _retangulo(cantos):
            perfis = _dois_sentidos_retangulo(np.array(cantos), w)
        elif _AB.two_way_do_sap(cantos):
            perfis = _AB.dois_sentidos(cantos, w)
        else:
            aviso("carga de área Two way em área não convexa ou com mais de 4 nós aproximada por metade em cada "
                  "direção local")
            p1, p2 = _um_sentido(cantos, e1, e2, w / 2), _um_sentido(cantos, e2, e1, w / 2)
            perfis = {k: p1[k] + p2[k] for k in p1}
        for k, perfil in perfis.items():
            if perfil:
                pa, pb = cantos[k], cantos[(k + 1) % len(cantos)]
                _aplicar_borda(m, pad, dirg, pa, pb, perfil, (nos[k], nos[(k + 1) % len(nos)]), modo, aviso, geo)


def _areas_nativas(m: ModeloSAP, T: dict, rj, fF: float = 1.0, fL: float = 1.0, aviso=lambda t: None) -> None:
    """Áreas gravadas por escrever_s2k: seções (tipo do programa), conectividade, seção de cada área e cargas."""
    for r in T.get("OPENSEES INTERFACE - SECOES DE AREA", []):
        mat = str(r.get("Material", "-"))
        m.secoes_area[str(r["Secao"])] = AR.secao_area_padrao(str(r["Tipo"]), "" if mat == "-" else mat,
                                                              float(r.get("Espessura", 0.0) or 0.0) * fL,
                                                              str(r.get("Distribuicao", "Two way")))
    for r in T.get("AREA SECTION PROPERTIES", []):    # Shell-Thin/Plate-Thin de volta (erros-35: placa DKQ)
        s = m.secoes_area.get(str(r.get("Section", "")))
        if s is not None and str(r.get("Type", "")) in FINAS and s["tipo"] in ("placa", "casca"):
            s["sap_tipo"] = str(r["Type"])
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
    for nome, js in nos_das_areas(T).items():
        try:
            k = int(float(nome))
        except ValueError:
            k = max(m.areas, default=0) + 1
            m.rotulos.setdefault("areas", {})[k] = nome
        ra[nome] = k
        m.areas[k] = {"nos": [rj(j) for j in js], "secao": secao.get(nome, ""),
                      **extra.get(nome, {})}
    from nucleo.sap.areas_terceiros import direcao                  # erros-39: eixos locais e projetadas também
    ang = {str(r["Area"]): float(r.get("Angle", 0.0) or 0.0) for r in T.get("AREA LOCAL AXES ASSIGNMENTS 1 - TYPICAL", [])}
    for tab in ("AREA LOADS - UNIFORM TO FRAME", "AREA LOADS - UNIFORM"):
        for r in T.get(tab, []):
            k = ra.get(str(r["Area"]))
            if k is None or r["LoadPat"] not in m.padroes:
                continue
            x = direcao(str(r.get("Dir", "Gravity")), AR.cantos(m, k), ang.get(str(r["Area"]), 0.0))
            if x is None:
                aviso(f"carga de área na direção '{r.get('Dir')}' ignorada")
                continue
            m.padroes[r["LoadPat"]].areas.append(AR.CargaArea(k, np.array(x[0], float),
                                                              float(r["UnifLoad"]) * x[1] * fF / fL ** 2))


FINAS = ("Shell-Thin", "Plate-Thin")     # flexão DKQ como o SAP2000 (nucleo/casca_dkq, erros-35)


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
                if getattr(ca, "fatores", None) or str(getattr(ca, "face", None) or "").isdigit():   # erros-39
                    from nucleo.sap.pressao_area import vetor
                    w = vetor(m, ca, fc)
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
            elif _AB.two_way_do_sap(list(P)):
                perfis = _AB.dois_sentidos(list(P), q)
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
                    from nucleo.casca_config import peso_area
                    gama, t = peso_area(m, k, s)              # CASCAS: espessura/material ajustados
                    from nucleo.sap.modificadores_area import peso as _wmod
                    w = GRAVIDADE * gama * t * p.peso_proprio * fc * _wmod(a)     # WeightMod (erros-36)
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
    from nucleo import casca_config as CC
    loc = Localizador(CC.tolerancia(m))              # união casca–barra: tolerância das cascas (só em CASCAS)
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
        from nucleo.sap import modificadores_area as MA                 # modificadores de membrana (erros-35)
        e1 = MA.eixo1(m, a)
        mo = MA.do_elemento(m, a, e1) if a.get("mod") else None
        ex = dict({"mod": mo} if mo else {}, **({"dkq": True} if s.get("sap_tipo") in FINAS else {}))   # erros-35
        ex["e1a"] = tuple(map(float, e1))             # erros-38: tensões/momentos saem nos eixos da área
        mf = MA.flexao_do_elemento(a, e1) if a.get("mod") and ex.get("dkq") else None
        if mf:
            ex["modf"] = mf                           # erros-36: m11, m22, m12 na placa DKQ
        for e in elem:
            mod.cascas.append({"nos": [ids[i] for i in e], "E": mt["E"], "nu": mt["nu"], "t": float(s["espessura"]),
                               "tipo": tipo, "area": k, **ex})
            lista.append(len(mod.cascas) - 1)
        mapa["cascas"][k] = lista
    CC.aplicar(m, mod)                                # CASCAS: espessura, material, Fina, deslocamento (casca_config)
