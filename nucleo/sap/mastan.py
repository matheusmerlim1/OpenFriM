"""Montagem do modelo de análise (formato MASTAN/OpenSees) a partir do ModeloSAP."""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np
from nucleo import areas as AR
from nucleo.modelo import Barra, Ligacao, Material, Modelo, No, Secao
from nucleo.sap.constantes import GRAVIDADE, MODS, SAP_PARA_MASTAN, _GDL_NULO_MASTAN, cruz
from nucleo.sap.modelo_sap import LINK_FATOR, LINK_NULO, ModeloSAP, expandir, padrao
from nucleo.sap.areas_sap import _areas_na_malha, _cargas_area_analise, _tipo_area
from nucleo.sap.geometria import _ligacao, _media_trapezios, _offset_cardinal, angulo_principal, deslocamentos_no, nos_no_meio


def montar_mastan(m: ModeloSAP, combo: str, trecho_max: float = 500.0, dam: bool = False,
                  rigido_fator: float = 30.0, transladar: bool = True) -> tuple[Modelo, dict]:
    """Modelo do MASTAN2 (coordenadas MASTAN2) para uma combinação. Retorna (modelo, mapa) — mapa liga juntas/barras do
    SAP aos nós/elementos do MASTAN2."""
    casos = expandir(m, combo)
    mod = Modelo(titulo=f"{Path(m.arquivo).stem} — {combo}", unidades="N, mm")
    mapa = {"juntas": {}, "barras": {}, "ligacoes_rigidas": []}

    # materiais
    nomes_mat = list(m.materiais)
    for k, nm in enumerate(nomes_mat, start=1):
        d = m.materiais[nm]
        E, nu = d["E"], d["nu"]
        if dam:
            G = E / (2 * (1 + nu))
            E = 0.8 * E
            nu = E / (2 * G) - 1
        mod.materiais.append(Material(k, nm + (" (DAM)" if dam else ""), E, nu, d.get("Fy", 0.0), d.get("gama", 0.0)))
    mat_id = {nm: k for k, nm in enumerate(nomes_mat, start=1)}

    # seções
    sec_id, sem_mod = {}, {}

    def secao_de(nm: str, mb: dict | None = None) -> int:
        """Seção do MASTAN2 com os modificadores da seção × os da barra (uma por combinação diferente)."""
        if not mb and nm in sem_mod:            # barra sem modificador: a mesma conta de antes, guardada por seção
            return sem_mod[nm]
        s = m.secoes[nm]
        md = {k: float(s.get(k, 1.0) or 1.0) * (mb or {}).get(k, 1.0) for k in MODS}
        chave = (nm, tuple(round(md[k], 9) for k in MODS))
        if chave not in sec_id:
            A, I33, I22, J = s["Area"] * md["AMod"], s["I33"] * md["I3Mod"], s["I22"] * md["I2Mod"],                 s["TorsConst"] * md["JMod"]
            th = angulo_principal(s)
            if th:                                 # cantoneira etc.: flexão nos eixos principais (o SAP2000 usa I23)
                c, sn, I23 = math.cos(th), math.sin(th), float(s.get("I23", 0.0) or 0.0) * md["I3Mod"] ** 0.5 * md["I2Mod"] ** 0.5
                I33, I22 = (c * c * I33 + sn * sn * I22 + 2 * c * sn * I23, sn * sn * I33 + c * c * I22 - 2 * c * sn * I23)
            d, tf = s.get("t3", 0.0), s.get("tf", 0.0)
            cw = I22 * (d - tf) ** 2 / 4 if s.get("Shape") == "I/Wide Flange" else 0.0
            as2, as3 = s.get("AS2") or np.inf, s.get("AS3") or np.inf
            mod.secoes.append(Secao(len(mod.secoes) + 1, nm if chave[1] == (1.0,) * len(MODS) else f"{nm} (mod.)",
                                    A, I33, I22, J, cw, s.get("Z33", 0.0), s.get("Z22", 0.0),
                                    as2 * md["A2Mod"], as3 * md["A3Mod"]))
            sec_id[chave] = len(mod.secoes)
        if not mb:
            sem_mod[nm] = sec_id[chave]
        return sec_id[chave]

    for nm in m.secoes:
        secao_de(nm)
    maior = max(mod.secoes, key=lambda s: s.Izz, default=Secao(0, "_", 1.0, 1.0, 1.0, 1.0, 0.0, 1.0, 1.0))  # só cascas
    mod.secoes.append(Secao(len(mod.secoes) + 1, "RIGIDO", maior.A * rigido_fator, maior.Izz * rigido_fator,
                            maior.Izz * rigido_fator, maior.Izz * rigido_fator, 0.0,
                            maior.Zzz * rigido_fator, maior.Zzz * rigido_fator))   # Z grande: nunca plastifica
    sec_rigida = len(mod.secoes)
    # links com comprimento: bem mais rígidos que o trecho rígido de barra (o SAP2000 trata o link rígido como
    # vínculo perfeito; com 30× a maior barra a torção do link ainda girava 2 % — teste de simulação, 09/dez)
    f_link = rigido_fator * LINK_FATOR
    mod.secoes.append(Secao(len(mod.secoes) + 1, "RIGIDO_LINK", maior.A * f_link, maior.Izz * f_link,
                            maior.Izz * f_link, maior.Izz * f_link, 0.0, maior.Zzz * f_link, maior.Zzz * f_link))
    sec_link = len(mod.secoes)

    def novo_no(p_sap: np.ndarray) -> int:
        x, y, z = SAP_PARA_MASTAN @ p_sap
        mod.nos.append(No(len(mod.nos) + 1, float(x), float(y), float(z)))
        return len(mod.nos)

    internos = nos_no_meio(m)
    # chapas: malha feita antes das barras, que são partidas em todo nó de malha que cai no eixo delas
    from nucleo.sap.chapas_sap import malhas_areas, pontos_nas_barras
    malhas, juntas_malha = malhas_areas(m, float(getattr(m, "malha_area", 0) or trecho_max),
                                        lambda a: _tipo_area(m, a))
    nas_barras = pontos_nas_barras(m, malhas)
    ligados = {b[k] for b in m.barras.values() for k in ("i", "j")} | {j for v in internos.values() for _, j in v}
    links_barra, links_vinc, unir, mapa["avisos"] = _links_para_analise(m)
    ligados |= {m.links[k][c] for k, _ in links_barra + links_vinc for c in ("i", "j")}
    ligados |= {m.links[k][c] for k in m.links if m.links[k].get("cinta") for c in ("i", "j")}   # nucleo/cintas
    ligados |= {j for par in unir for j in par}
    ligados |= {j for a in m.areas.values() if _tipo_area(m, a) in AR.COM_RIGIDEZ for j in a["nos"]}
    ligados |= juntas_malha
    rep = {j: j for j in m.juntas}                   # link rígido de comprimento nulo: os dois nós viram um só

    def raiz(j):
        while rep[j] != j:
            rep[j] = rep[rep[j]]
            j = rep[j]
        return j
    for a, c in unir:
        ra, rc = raiz(a), raiz(c)
        if ra != rc:
            rep[max(ra, rc)] = min(ra, rc)
    grupo: dict[int, list] = {}
    for j in m.juntas:
        grupo.setdefault(raiz(j), []).append(j)
    criado = {}
    for j, p in m.juntas.items():
        r0 = raiz(j)
        if r0 in criado:
            mapa["juntas"][j] = criado[r0]
            continue
        criado[r0] = mapa["juntas"][j] = novo_no(p)
        rs = [m.restricoes[x] for x in grupo[r0] if m.restricoes.get(x)]
        if rs:  # GDL SAP (U1 U2 U3 R1 R2 R3) → MASTAN (X, Y=Zs, Z=−Ys)
            r = tuple(any(t[g] for t in rs) for g in range(6))
            mod.nos[-1].restricao = (r[0], r[2], r[1], r[3], r[5], r[4])
        if not any(x in ligados for x in grupo[r0]):   # nó sem barra (canto de área, ponto solto): inativo
            mod.nos[-1].restricao = (True,) * 6
    mapa["inativos"] = sorted(j for j in m.juntas if not any(x in ligados for x in grupo[raiz(j)]))
    for k, gdl in links_vinc:                        # link de comprimento nulo que não prende tudo: GDL iguais
        lk = m.links[k]
        mod.vinculos.append((mapa["juntas"][lk["i"]], mapa["juntas"][lk["j"]], gdl))

    # cargas por barra e nodais, já multiplicadas pelos fatores da combinação
    cargas_barra: dict[int, list] = {}
    pontuais: dict[int, list] = {}
    nodais: dict[int, np.ndarray] = {}
    recalques: dict[int, np.ndarray] = {}
    deformacoes: dict[int, float] = {}
    peso = 0.0
    for caso, fc in casos:
        p = padrao(m, caso)
        peso += fc * p.peso_proprio
        for j, F in p.nos:
            nodais[j] = nodais.get(j, np.zeros(6)) + fc * np.asarray(F, float)   # carga salva como lista também
        for cb in p.barras:
            cargas_barra.setdefault(cb.barra, []).append((fc * cb.direcao, cb.trechos))
        for cp in getattr(p, "pontos", []):
            pontuais.setdefault(cp.barra, []).append((cp.dist, fc * cp.P * cp.direcao))
        for j, U in getattr(p, "recalques", []):
            recalques[j] = recalques.get(j, np.zeros(6)) + fc * U
        for f, e in getattr(p, "deformacoes", []):
            deformacoes[f] = deformacoes.get(f, 0.0) + fc * e
    cargas_casca = _cargas_area_analise(m, casos, cargas_barra, nodais, peso_padrao=lambda c: padrao(m, c))
    for f, b in m.barras.items():
        if peso:
            s, mt = m.secoes[b["secao"]], m.materiais[m.secoes[b["secao"]]["Material"]]
            L = np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]])
            wm = float(s.get("WMod", 1.0) or 1.0) * b.get("mod", {}).get("WMod", 1.0)
            q = mt["gama"] * s["Area"] * wm
            cargas_barra.setdefault(f, []).append((peso * GRAVIDADE, [(0.0, L, q, q)]))
    if peso:                                         # tampas e cordões de solda: peso no nó (nucleo.acessorios)
        from nucleo.acessorios import pesos as _pesos_acessorios
        for j, w in _pesos_acessorios(m):
            nodais[j] = nodais.get(j, np.zeros(6)) + np.r_[peso * w * GRAVIDADE, 0.0, 0.0, 0.0]
    perdida = np.zeros(3)
    for j, F in nodais.items():
        if j not in ligados:      # carga em nó inativo: o SAP2000 também não a aplica
            perdida += F[:3]
            continue
        n = mod.no(mapa["juntas"][j])
        Fx, Fy, Fz, Mx, My, Mz = F
        n.carga = (Fx, Fz, -Fy, Mx, Mz, -My)
    for j, U in recalques.items():                 # deslocamento imposto no apoio (eixos MASTAN2)
        n = mod.no(mapa["juntas"][j])
        n.recalque = (U[0], U[2], -U[1], U[3], U[5], -U[4])
    mapa["recalques"] = len(recalques)

    # barras
    from nucleo import abracadeira_giro as AG       # abraçadeiras que giram: rótula na ponta do tubo 2 (padrão)
    giro = AG.preparar(m)
    for f, b in m.barras.items():
        s = m.secoes[b["secao"]]
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        dx = xj - xi
        L = math.sqrt(float(dx @ dx))               # = np.linalg.norm (vetor real), sem o custo de chamada
        e1 = dx / L
        e2 = m.local2(f)
        card = _offset_cardinal(b["cardinal"], s, e2, cruz(e1, e2))
        oi, oj = deslocamentos_no(m, f)
        di, dj = card + oi, card + oj
        tem_desloc = float(di @ di) > 0 or float(dj @ dj) > 0
        ni_j, nj_j = mapa["juntas"][b["i"]], mapa["juntas"][b["j"]]
        if tem_desloc:
            ni, nj = novo_no(xi + di), novo_no(xj + dj)
            for a, c in ((ni_j, ni), (nj_j, nj)):
                mod.barras.append(Barra(len(mod.barras) + 1, a, c, sec_rigida, mat_id[s["Material"]]))
                mapa["ligacoes_rigidas"].append(len(mod.barras))
        else:
            ni, nj = ni_j, nj_j
        # pontos de corte: grade regular + quebras de carga
        cortes = {0.0, L}
        nseg = 1 if b.get("cabo") else max(1, math.ceil(L / trecho_max))   # cabo: um elemento (sem flexão no vão)
        cortes |= {L * k / nseg for k in range(1, nseg)}
        for _, tr in cargas_barra.get(f, []):
            for a, c, _, _ in tr:
                cortes |= {a, c}
        for x, _ in pontuais.get(f, []):
            cortes.add(min(max(float(x), 0.0), L))
        meio = internos.get(f, [])
        xs_j = [x for x, _ in meio]
        meio = [(x, ("P", q)) for x, q in nas_barras.get(f, []) if all(abs(x - y) > 1e-3 for y in xs_j)] + meio
        for x, _ in meio:                          # malha automática nos nós intermediários (AtJoints)
            cortes = {c for c in cortes if abs(c - x) > 1e-3} | {x}
        cortes = sorted(c for c in cortes if -1e-9 <= c <= L + 1e-9)
        cortes = [c for k, c in enumerate(cortes) if k == 0 or c - cortes[k - 1] > 1e-6]
        no_meio = {x: j for x, j in meio}
        nos_b = [ni]
        for c in cortes[1:-1]:
            j = no_meio.get(c)
            if isinstance(j, tuple):                       # nó da malha de uma chapa sobre a barra
                if tem_desloc:                             # barra fora do eixo: barra rígida até o nó da chapa
                    nos_b.append(novo_no(xi + di + (xj + dj - xi - di) * (c / L)))
                    mod.barras.append(Barra(len(mod.barras) + 1, novo_no(j[1]), nos_b[-1], sec_rigida,
                                            mat_id[s["Material"]]))
                    mapa["ligacoes_rigidas"].append(len(mod.barras))
                else:
                    nos_b.append(novo_no(j[1]))
                continue
            if j is not None and not tem_desloc:
                nos_b.append(mapa["juntas"][j])            # o nó do SAP2000 que está sobre a barra
                continue
            nos_b.append(novo_no(xi + di + (xj + dj - xi - di) * (c / L)))
            if j is not None:                              # com ponto de inserção: barra rígida até o eixo
                mod.barras.append(Barra(len(mod.barras) + 1, mapa["juntas"][j], nos_b[-1], sec_rigida,
                                        mat_id[s["Material"]]))
                mapa["ligacoes_rigidas"].append(len(mod.barras))
        nos_b.append(nj)
        # eixos locais do MASTAN2 para β
        xm = SAP_PARA_MASTAN @ e1
        from nucleo.solver import eixos_locais
        R0 = eixos_locais(np.zeros(3), xm, 0.0)
        y_alvo = SAP_PARA_MASTAN @ e2
        beta = math.atan2(y_alvo @ R0[2], y_alvo @ R0[1])
        theta = angulo_principal(s)
        beta += theta                              # y' do elemento = eixo principal (2 girado de θ em torno de 1)
        ids = []
        R = eixos_locais(np.zeros(3), xm, beta)      # o mesmo em todos os trechos (fora do laço: andaime grande)
        sec_b, mat_b = secao_de(b["secao"], b.get("mod")), mat_id[s["Material"]]
        for k in range(len(cortes) - 1):
            a, c = cortes[k], cortes[k + 1]
            q = np.zeros(3)
            for dvec, tr in cargas_barra.get(f, []):
                q += dvec * _media_trapezios(tr, a, c)
            wloc = R @ (SAP_PARA_MASTAN @ q)
            lig_i = _ligacao(AG.liberacoes(m, f, "i", giro)) if k == 0 else Ligacao()
            lig_j = _ligacao(AG.liberacoes(m, f, "j", giro)) if k == len(cortes) - 2 else Ligacao()
            mod.barras.append(Barra(len(mod.barras) + 1, nos_b[k], nos_b[k + 1], sec_b, mat_b, beta=beta,
                                    lig_i=lig_i, lig_j=lig_j,
                                    carga_unif=tuple(float(v) for v in wloc),
                                    temperatura=(deformacoes.get(f, 0.0), 0.0, 0.0, 1.0) if deformacoes.get(f) else
                                    (0.0, 0.0, 0.0, 0.0)))
            ids.append(len(mod.barras))
        mapa["barras"][f] = {"elementos": ids, "estacoes": cortes, "theta": theta}
        for x, F in pontuais.get(f, []):           # força pontual → nó do corte (eixos MASTAN2)
            k = int(np.argmin([abs(c - x) for c in cortes]))
            n = mod.no(nos_b[k])
            Fm = SAP_PARA_MASTAN @ F
            n.carga = tuple(np.add(n.carga, [Fm[0], Fm[1], Fm[2], 0.0, 0.0, 0.0]))
    AG.aplicar(mod, mapa, giro)
    # links com comprimento: barra rígida entre os dois nós; rotação livre (R2/R3) = rótula na ponta J
    mapa["links"] = {}
    from nucleo.solver import eixos_locais
    for k, g in links_barra:
        lk = m.links[k]
        e1, e2, _ = m.eixos_link(k)
        xm = SAP_PARA_MASTAN @ e1
        R0 = eixos_locais(np.zeros(3), xm, 0.0)
        y_alvo = SAP_PARA_MASTAN @ e2
        beta = math.atan2(y_alvo @ R0[2], y_alvo @ R0[1])
        lig_j = Ligacao(kz=np.inf if g[5] else 0.0, ky=np.inf if g[4] else 0.0)
        mod.barras.append(Barra(len(mod.barras) + 1, mapa["juntas"][lk["i"]], mapa["juntas"][lk["j"]], sec_link, 1,
                                beta=beta, lig_j=lig_j))
        mapa["links"][k] = len(mod.barras)
    from nucleo.cintas import montar as _montar_cintas     # link-cinta: barra só axial (iterada à tração)
    _montar_cintas(m, mod, mapa, lambda j: mapa["juntas"][j])
    _areas_na_malha(m, mod, mapa, novo_no, mat_id, cargas_casca, trecho_max, malhas)
    # Translada para perto da origem (canto mínimo → 0): o MASTAN2 enquadra a vista isométrica incluindo a origem
    # global (onde desenha o triedro) — com coordenadas de planta (X 18 m, EL 36 m) o modelo saía minúsculo nos
    # prints (03/dez). Não muda a análise; coordenada MASTAN2 + mapa["origem"] = coordenada original.
    o = np.zeros(3)
    if transladar and mod.nos:
        o = np.min([[n.x, n.y, n.z] for n in mod.nos], axis=0)
        for n in mod.nos:
            n.x, n.y, n.z = n.x - o[0], n.y - o[1], n.z - o[2]
    mapa["origem"] = o.tolist()
    mapa["carga_perdida"] = perdida.tolist()
    return mod, mapa


def _links_para_analise(m: ModeloSAP):
    """Links → (com comprimento [(nº, 6 bool)], comprimento nulo parcial [(nº, 6 bool MASTAN2)], pares a unir,
    avisos). Ligado = fixo ou com rigidez (o solver não tem mola: rigidez finita vira rígida)."""
    barra, vinc, unir, avisos = [], [], [], []

    def aviso(t):
        if t not in avisos:
            avisos.append(t)
    for k, lk in sorted(m.links.items()):
        if lk["i"] not in m.juntas or lk["j"] not in m.juntas:
            continue
        pr = m.props_link.get(lk.get("prop")) or {"tipo": "Linear", "gdl": [True] * 6}
        nome = m.nome_link(k)
        if lk.get("cinta") and np.linalg.norm(m.juntas[lk["j"]] - m.juntas[lk["i"]]) >= LINK_NULO:
            continue                                     # cinta: barra própria (nucleo/cintas.montar)
        if any(v is not None and v is not True for v in pr["gdl"]):
            aviso(f"link {nome} ({lk.get('prop')}): rigidez finita tratada como rígida (o solver não tem mola)")
        if pr.get("tipo") == "Gap":
            aviso(f"link {nome} ({lk.get('prop')}): gap tratado como fechado (link linear)")
        g = [v is not None for v in pr["gdl"]]
        if not any(g):
            aviso(f"link {nome}: nenhum grau de liberdade ligado — ignorado")
            continue
        L = float(np.linalg.norm(m.juntas[lk["j"]] - m.juntas[lk["i"]]))
        if L < LINK_NULO:
            if all(g):
                unir.append((lk["i"], lk["j"]))
                continue
            if lk.get("ang") and (len(set(g[:3])) > 1 or len(set(g[3:])) > 1):
                aviso(f"link {nome}: ângulo dos eixos locais ignorado no link de comprimento nulo")
            vm = [False] * 6
            for gs, gm in enumerate(_GDL_NULO_MASTAN):
                vm[gm] = g[gs]
            vinc.append((k, tuple(vm)))
        else:
            if not all(g[:4]):
                aviso(f"link {nome}: translação/torção livre num link com comprimento não é representada — "
                      "tratado como fixo (só R2/R3 livres viram rótula)")
            barra.append((k, g))
    return barra, vinc, unir, avisos
