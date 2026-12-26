"""Montagem do modelo de análise (formato MASTAN/OpenSees) a partir do ModeloSAP."""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np
from nucleo import areas as AR
from nucleo.modelo import Barra, Ligacao, Material, Modelo, No, Secao
from nucleo.sap.constantes import MODS, SAP_PARA_MASTAN, _GDL_NULO_MASTAN, cruz
from nucleo.sap.modelo_sap import LINK_FATOR, LINK_NULO, ModeloSAP, expandir
from nucleo.sap.nos_meio_lote import comprimentos_barras
from nucleo.sap import mastan_cargas as MC
from nucleo.sap.areas_sap import _areas_na_malha, _tipo_area
from nucleo.sap.constantes import SINAL_ABAS_U
from nucleo.sap.geometria import (_ligacao, _offset_cardinal, acoplamento_u, angulo_principal, centro_cisalhamento_u,
                                  deslocamentos_no, nos_no_meio)


_ZERO3 = np.zeros(3)             # offset nulo (só leitura): card + 0,0, a mesma conta de deslocamentos_no

EM_LOTE = True           # r31: nós dos trechos feitos juntos e grade direta com carga de 0 a L; False = como antes
RIGIDO_FATOR = 30.0      # trecho rígido = 30 × a maior barra (a flambagem usa flambagem_esparsa.RIGIDO_FLAMB)


def montar_mastan(m: ModeloSAP, combo: str, trecho_max: float = 500.0, dam: bool = False,
                  rigido_fator: float = RIGIDO_FATOR, transladar: bool = True, cargas: dict | None = None,
                  registro: dict | None = None, cache: dict | None = None) -> tuple[Modelo, dict]:
    """Modelo do MASTAN2 (coordenadas MASTAN2) para uma combinação. Retorna (modelo, mapa) — mapa liga juntas/barras do
    SAP aos nós/elementos do MASTAN2. cargas = as de mastan_cargas.cargas_da_combinacao (já calculadas); registro
    (dict) recebe o que a malha reaproveitada precisa (nucleo.sap.mastan_cargas.com_molde). cache = o de cargas do
    Projeto (vale até Projeto.atualizar): guarda o que só depende da geometria (_geometria) para o próximo molde."""
    cg = cargas if cargas is not None else MC.cargas_da_combinacao(m, expandir(m, combo))   # nucleo.sap.mastan_cargas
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
        for k in ("A2Mod", "A3Mod"):            # área de cortante × 0 = sem deformação por cortante (SAP2000)
            if s.get(k) is not None and float(s[k]) == 0.0:
                md[k] = 0.0
        chave = (nm, tuple(round(md[k], 9) for k in MODS))
        if chave not in sec_id:
            A, I33, I22 = s["Area"] * md["AMod"], s["I33"] * md["I3Mod"], s["I22"] * md["I2Mod"]
            J = s["TorsConst"] * md["JMod"]
            th = angulo_principal(s)
            if th:                                 # cantoneira etc.: flexão nos eixos principais (o SAP2000 usa I23)
                c, sn = math.cos(th), math.sin(th)
                I23 = float(s.get("I23", 0.0) or 0.0) * md["I3Mod"] ** 0.5 * md["I2Mod"] ** 0.5
                I33, I22 = (c * c * I33 + sn * sn * I22 + 2 * c * sn * I23,
                            sn * sn * I33 + c * c * I22 - 2 * c * sn * I23)
            d, tf = s.get("t3", 0.0), s.get("tf", 0.0)
            cw = I22 * (d - tf) ** 2 / 4 if s.get("Shape") == "I/Wide Flange" else 0.0
            as2, as3 = (np.inf if md[mk] == 0 else (s.get(k) or np.inf) * md[mk]       # × 0: sem deformação
                        for k, mk in (("AS2", "A2Mod"), ("AS3", "A3Mod")))
            # U: o cortante na direção 2 passa pelo centro de cisalhamento (como o SAP2000 26, que só faz isso com
            # deformação por cortante na direção 2 — AS2 = 0 tira o acoplamento com a torção)
            zsc = SINAL_ABAS_U * centro_cisalhamento_u(s) if np.isfinite(as2) and as2 > 0 else 0.0
            zsc, acop = acoplamento_u(s, zsc, as2, J)
            mod.secoes.append(Secao(len(mod.secoes) + 1, nm if chave[1] == (1.0,) * len(MODS) else f"{nm} (mod.)",
                                    A, I33, I22, J, cw, s.get("Z33", 0.0), s.get("Z22", 0.0), as2, as3, zsc=zsc,
                                    acop=acop))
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

    nos_mod = mod.nos

    def novo_no(p_sap: np.ndarray) -> int:
        nos_mod.append(No(len(nos_mod) + 1, *para_mastan(p_sap)))
        return len(nos_mod)

    internos = _guardado(cache, "nos_no_meio", lambda: nos_no_meio(m))
    # chapas: malha feita antes das barras, que são partidas em todo nó de malha que cai no eixo delas
    from nucleo.sap.chapas_sap import malhas_areas, pontos_nas_barras
    malhas, juntas_malha = malhas_areas(m, float(getattr(m, "malha_area", 0) or trecho_max),
                                        lambda a: _tipo_area(m, a))
    nas_barras = pontos_nas_barras(m, malhas)
    ligados = {b[k] for b in m.barras.values() for k in ("i", "j")} | {j for v in internos.values() for _, j in v}
    from nucleo import links_mola as LM               # link de comprimento nulo com rigidez até o chão: mola
    lks_mola = LM.links(m) if m.links else {}
    links_barra, links_vinc, unir, mapa["avisos"] = _links_para_analise(m, lks_mola)
    ligados |= {m.links[k][c] for k, _ in links_barra + links_vinc for c in ("i", "j")}
    ligados |= {j for par in lks_mola.values() for j in par}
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
    from nucleo.sapatas_molas import aplicar as _molas_sapatas      # sapata com molas: apoio elástico (22/dez)
    _molas_sapatas(m, mod, mapa)
    from nucleo.molas_no import aplicar as _molas_no                # molas de nó do SAP2000 (erros-15)
    _molas_no(m, mod, mapa)
    LM.aplicar(m, mod, mapa, lks_mola)
    for k, gdl in links_vinc:                        # link de comprimento nulo que não prende tudo: GDL iguais
        lk = m.links[k]
        mod.vinculos.append((mapa["juntas"][lk["i"]], mapa["juntas"][lk["j"]], gdl))

    # cargas por barra e nodais, já multiplicadas pelos fatores da combinação
    cargas_barra, pontuais, cargas_casca = cg["barra"], cg["pontuais"], cg["casca"]
    perdida = MC.aplicar_nodais(mod, mapa["juntas"], ligados, cg)
    mapa["recalques"] = len(cg["recalques"])
    if cg["recalques"] and mapa.get("molas"):               # recalque em GDL com mola: pela mola (erros-16)
        from nucleo.molas_no import recalque_pela_mola_nos
        recalque_pela_mola_nos(mapa, mod)
    plano, pend = {}, []                                     # barra → (elementos, eixos, cortes, nós) para o molde

    # barras
    from nucleo import abracadeira_giro as AG       # abraçadeiras que giram: rótula na ponta do tubo 2 (padrão)
    giro = _guardado(cache, "giro", lambda: AG.preparar(m))
    from nucleo.sap.eixos_lote import eixos_lote
    eixos1, eixos2, _ = _guardado(cache, "eixos", lambda: eixos_lote(m, m.barras))   # = m.eixos(f)[1], em lote
    comps = _guardado(cache, "comprimentos", lambda: comprimentos_barras(m))   # = √(dx·dx), numa conta só
    th_sec: dict = {}                                # θ (eixos principais) por seção: só depende dela
    thetas = [th_sec[b["secao"]] if b["secao"] in th_sec else th_sec.setdefault(b["secao"],
              angulo_principal(m.secoes[b["secao"]])) for b in m.barras.values()]
    from nucleo.sap.beta_lote import beta_eixos_lote
    betas, eixos_el = beta_eixos_lote(eixos1, eixos2, thetas)   # = beta_eixos(M @ e1, M @ e2, θ), em lote
    mj, rigidas, barras_mod = mapa["juntas"], mapa["ligacoes_rigidas"], mod.barras
    adiados: list = []                               # nós dos trechos: (id, barra, c, L), feitos juntos depois
    desl: dict = {}                                  # barra → (xi, xj, di, dj) das que têm nó adiado
    for ib, (f, b) in enumerate(m.barras.items()):
        s = m.secoes[b["secao"]]
        mat_b = mat_id[s["Material"]]
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        L = comps[ib]
        if b["cardinal"] in (10, 11) and not b.get("jt_off"):   # no eixo e sem offset: card = oi = oj = 0
            di = dj = _ZERO3                       # (rodada 8: sem cruz/somas/produtos que dão 0,0 em toda barra)
            tem_desloc = False
        else:
            e1, e2 = eixos1[ib], eixos2[ib]        # = dx / L (eixos_lote faz a mesma divisão)
            card = _offset_cardinal(b["cardinal"], s, e2, cruz(e1, e2))
            oi, oj = deslocamentos_no(m, f) if b.get("jt_off") else (_ZERO3, _ZERO3)   # sem offset: + 0,0 igual
            di, dj = card + oi, card + oj
            tem_desloc = float(di @ di) > 0 or float(dj @ dj) > 0
        ni_j, nj_j = mj[b["i"]], mj[b["j"]]
        if tem_desloc:
            ni, nj = novo_no(xi + di), novo_no(xj + dj)
            for a, c in ((ni_j, ni), (nj_j, nj)):
                barras_mod.append(Barra(len(barras_mod) + 1, a, c, sec_rigida, mat_b))
                rigidas.append(len(barras_mod))
        else:
            ni, nj = ni_j, nj_j
        cortes = _cortes(b, f, L, trecho_max, cargas_barra, pontuais, internos, nas_barras)
        meio = cortes.pop()
        no_meio = {x: j for x, j in meio}
        nos_b = [ni]
        for c in cortes[1:-1]:
            j = no_meio.get(c)
            if isinstance(j, tuple):                       # nó da malha de uma chapa sobre a barra
                if tem_desloc:                             # barra fora do eixo: barra rígida até o nó da chapa
                    nos_b.append(novo_no(xi + di + (xj + dj - xi - di) * (c / L)))
                    barras_mod.append(Barra(len(barras_mod) + 1, novo_no(j[1]), nos_b[-1], sec_rigida, mat_b))
                    rigidas.append(len(barras_mod))
                else:
                    nos_b.append(novo_no(j[1]))
                continue
            if j is not None and not tem_desloc:
                nos_b.append(mj[j])                        # o nó do SAP2000 que está sobre a barra
                continue
            if EM_LOTE:
                nos_mod.append(None)                       # lugar do nó (_nos_adiados: a mesma conta, em lote)
                adiados.append((len(nos_mod), ib, c, L))
                nos_b.append(len(nos_mod))
            else:                                          # um a um, como antes da r31 (referência dos testes)
                nos_b.append(novo_no(xi + di + (xj + dj - xi - di) * (c / L)))
            if j is not None:                              # com ponto de inserção: barra rígida até o eixo
                barras_mod.append(Barra(len(barras_mod) + 1, mj[j], nos_b[-1], sec_rigida, mat_b))
                rigidas.append(len(barras_mod))
        nos_b.append(nj)
        # β: y' no eixo 2 do SAP2000 + θ (y' do elemento = eixo principal, 2 girado de θ em torno de 1); R = os eixos
        # do elemento, os mesmos em todos os trechos (nucleo.sap.beta_lote = nucleo.solver.beta_eixos, bit a bit)
        theta, beta, R = thetas[ib], betas[ib], eixos_el[ib]
        sec_b = secao_de(b["secao"], b.get("mod"))
        ult = len(cortes) - 2
        # ponta sem liberação (quase todas): AG.liberacoes devolve () e _ligacao(()) = Ligacao(), sem as chamadas
        lig_i0 = _ligacao(AG.liberacoes(m, f, "i", giro), b.get("mola")) if b.get("rel_i") else Ligacao()
        lig_j0 = _ligacao(AG.liberacoes(m, f, "j", giro), b.get("mola")) if b.get("rel_j") else Ligacao()
        ids = []
        for k in range(ult + 1):
            lig_i, lig_j = lig_i0 if k == 0 else Ligacao(), lig_j0 if k == ult else Ligacao()
            mod.barras.append(Barra(len(mod.barras) + 1, nos_b[k], nos_b[k + 1], sec_b, mat_b, beta=beta,
                                    lig_i=lig_i, lig_j=lig_j))
            ids.append(len(mod.barras))
        # saltos: estações internas com força concentrada (pontual na barra, nó intermediário) — a tabela de esforços
        # dá os dois lados aí, como o SAP2000 (23/dez)
        saltos = sorted({c for c in [min(max(float(x), 0.0), L) for x, _ in pontuais.get(f, [])] + [x for x, _ in meio]
                         if 1e-6 < c < L - 1e-6})
        mapa["barras"][f] = {"elementos": ids, "estacoes": cortes, "theta": theta, "saltos": saltos}
        plano[f] = (list(ids), R, list(cortes), list(nos_b))
        pend.append((f, ids, R, cortes, nos_b))
        if adiados and adiados[-1][1] == ib:
            desl[ib] = (xi, xj, di, dj)
    _nos_adiados(nos_mod, adiados, desl)
    from nucleo.sap.cargas_barras_lote import aplicar_barras
    aplicar_barras(mod, pend, cg)                    # cargas dos trechos (em lote) e pontuais, na ordem das barras
    giros = []
    AG.aplicar(mod, mapa, giro, giros)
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
    if registro is not None:
        registro.update(barras=plano, giros=giros, ligados=ligados)
    return mod, mapa


def _nos_adiados(nos: list, adiados: list, desl: dict) -> None:
    """Nós dos trechos das barras (r31): os mesmos No que novo_no(xi + di + (xj + dj − xi − di)·(c / L)) faria um a
    um, feitos de uma vez — a mesma conta em numpy, termo a termo e na mesma ordem (bit a bit), e o para_mastan em
    colunas (+ 0.0 nas três, o sinal do zero igual); nos[id − 1] era o lugar guardado (None)."""
    if not adiados:
        return
    ids, ibs, cs, ls = zip(*adiados)
    linha = {ib: k for k, ib in enumerate(desl)}
    lin = np.array([linha[ib] for ib in ibs])
    xi, xj, di, dj = (np.array([v[k] for v in desl.values()], float)[lin] for k in range(4))
    t = (np.array(cs, float) / np.array(ls, float))[:, None]
    p = xi + di + (xj + dj - xi - di) * t
    for k, x, y, z in zip(ids, (p[:, 0] + 0.0).tolist(), (p[:, 2] + 0.0).tolist(), (-p[:, 1] + 0.0).tolist()):
        nos[k - 1] = No(k, x, y, z)


def para_mastan(p_sap) -> tuple[float, float, float]:
    """SAP_PARA_MASTAN @ p_sap (X, Y = Zs, Z = −Ys) sem o produto do numpy: as entradas da matriz são 0 e ±1, então
    cada coordenada é a do SAP exata — e o + 0.0 dá o mesmo sinal do zero que a soma com os produtos por 0 (rodada 9
    de tempo; testes/test_tempo_mastan_r9.py confere bit a bit com o produto, zeros com sinal incluídos)."""
    p0, p1, p2 = p_sap.tolist() if isinstance(p_sap, np.ndarray) else (float(v) for v in p_sap)
    return p0 + 0.0, p2 + 0.0, -p1 + 0.0


def _cortes(b: dict, f: int, L: float, trecho_max: float, cargas_barra: dict, pontuais: dict, internos: dict,
            nas_barras: dict) -> list:
    """Pontos de corte da barra (grade regular + quebras de carga + nós no meio), em ordem, e por último a lista
    `meio` [(x, nó ou ("P", ponto da chapa))] que montar_mastan usa para ligar os nós."""
    nseg = 1 if b.get("cabo") else max(1, math.ceil(L / trecho_max))   # cabo: um elemento (sem flexão no vão)
    cb = cargas_barra.get(f)
    if L / nseg > 1e-3 and not (pontuais.get(f) or internos.get(f) or nas_barras.get(f)) and (
            not cb or EM_LOTE and all(a in (0.0, L) and c in (0.0, L) for _, tr in cb for a, c, _, _ in tr)):
        # só a grade (quase todas as barras): L·k/n já em ordem e afastados > 1e-6 — o mesmo que o conjunto
        # ordenado e filtrado abaixo, sem montá-lo (rodada 9 de tempo); carga distribuída na barra inteira (de 0 a
        # L) não acrescenta corte (r31)
        return [0.0, *(L * k / nseg for k in range(1, nseg)), L, []]
    cortes = {0.0, L}
    cortes |= {L * k / nseg for k in range(1, nseg)}
    for _, tr in cargas_barra.get(f, ()):
        for a, c, _, _ in tr:
            cortes.add(a)
            cortes.add(c)
    for x, _ in pontuais.get(f, ()):
        cortes.add(min(max(float(x), 0.0), L))
    meio = internos.get(f, [])
    nb = nas_barras.get(f)
    if nb:
        xs_j = [x for x, _ in meio]
        meio = [(x, ("P", q)) for x, q in nb if all(abs(x - y) > 1e-3 for y in xs_j)] + meio
    for x, _ in meio:                          # malha automática nos nós intermediários (AtJoints)
        cortes = {c for c in cortes if abs(c - x) > 1e-3} | {x}
    cortes = sorted(c for c in cortes if -1e-9 <= c <= L + 1e-9)
    cortes = [c for k, c in enumerate(cortes) if k == 0 or c - cortes[k - 1] > 1e-6]
    cortes.append(meio)
    return cortes


def _guardado(cache: dict | None, nome: str, conta):
    """Resultado que só depende da geometria do modelo (nós no meio, abraçadeiras que giram, eixos, comprimentos),
    guardado no cache de cargas do Projeto — o mesmo que já guarda os pesos das barras e é limpo em
    Projeto.atualizar (rodada 8 de tempo: o 2º molde do F5 não refaz ~0,15 s no andaime grande). Só leitura depois
    de guardado: montar_mastan não muda nenhum deles."""
    if cache is None:
        return conta()
    ch = ("geometria", nome)
    if ch not in cache:
        cache[ch] = conta()
    return cache[ch]


def _links_para_analise(m: ModeloSAP, molas=()):
    """Links → (com comprimento [(nº, 6 bool)], comprimento nulo parcial [(nº, 6 bool MASTAN2)], pares a unir,
    avisos). Ligado = fixo ou com rigidez (rigidez finita vira rígida, menos no link até o chão — molas, os nºs dos
    links de nucleo/links_mola, que ficam fora daqui)."""
    barra, vinc, unir, avisos = [], [], [], []

    def aviso(t):
        if t not in avisos:
            avisos.append(t)
    for k, lk in sorted(m.links.items()):
        if lk["i"] not in m.juntas or lk["j"] not in m.juntas or k in molas:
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
