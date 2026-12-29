"""Montagem do modelo de análise (formato MASTAN/OpenSees) a partir do ModeloSAP."""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np
from nucleo import areas as AR
from nucleo.modelo import Barra, Ligacao, Material, Modelo, No, Secao
from nucleo.sap.constantes import MODS, SAP_PARA_MASTAN, cruz
from nucleo.sap.modelo_sap import LINK_FATOR, ModeloSAP, expandir
from nucleo.sap.links_analise import _links_para_analise
from nucleo.sap.nos_meio_lote import comprimentos_barras
from nucleo.sap import mastan_cargas as MC
from nucleo.sap.areas_sap import _areas_na_malha, _tipo_area
from nucleo.sap.constantes import SINAL_ABAS_U
from nucleo import liberacoes_instaveis as LI
from nucleo.sap.geometria import (_ligacao, _offset_cardinal, acoplamento_u, angulo_principal, centro_cisalhamento_u,
                                  deslocamentos_no, nos_no_meio)
from nucleo.sap import mastan_trechos as MT
from nucleo.sap import offsets_barra as OB
from nucleo.sap import molas_linha as ML
from nucleo.sap.mastan_trechos import (EM_LOTE, _cortes, _guardado, _nos_adiados,  # noqa: F401 — r51
                                       para_mastan)


_ZERO3 = np.zeros(3)             # offset nulo (só leitura): card + 0,0, a mesma conta de deslocamentos_no

RIGIDO_FATOR = 30.0      # trecho rígido = 30 × a maior barra (a flambagem usa flambagem_esparsa.RIGIDO_FLAMB)


NP_DIV = 4                     # barra não prismática: trechos ÷ 4 (seção constante equivalente em cada um)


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

    def secao_de(nm: str, mb: dict | None = None, s: dict | None = None) -> int:
        """Seção do MASTAN2 com os modificadores da seção × os da barra (uma por combinação diferente). s = a seção
        já pronta (trecho de barra não prismática, nome próprio: erros-37)."""
        if not mb and nm in sem_mod:            # barra sem modificador: a mesma conta de antes, guardada por seção
            return sem_mod[nm]
        s = m.secoes[nm] if s is None else s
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
    from nucleo.casca_config import tolerancia as _tol_casca
    nas_barras = pontos_nas_barras(m, malhas, _tol_casca(m))       # tolerância de união (CASCAS; senão TOL)
    from nucleo.sap import cruzamentos as CZ                        # erros-42: AtFrames (nó comum no cruzamento)
    if any(b.get("malha_cruz") for b in m.barras.values()):
        nas_barras = CZ.juntar(nas_barras, _guardado(cache, "cruzamentos", lambda: CZ.cruzamentos(m)))
    comp = None
    ligados = {b[k] for b in m.barras.values() for k in ("i", "j")} | {j for v in internos.values() for _, j in v}
    from nucleo import links_mola as LM               # link de comprimento nulo com rigidez até o chão: mola
    lks_mola = LM.links(m) if m.links else {}
    lks_par = LM.entre_nos(m, lks_mola) if m.links else []          # mola entre dois nós livres (erros-25)
    links_barra, links_vinc, unir, mapa["avisos"] = _links_para_analise(m, set(lks_mola) | set(lks_par))
    mapa["avisos"] += LI.aviso(m)                    # liberação instável (nucleo/liberacoes_instaveis)
    ligados |= {m.links[k][c] for k, _ in links_barra + links_vinc for c in ("i", "j")}
    ligados |= {j for par in lks_mola.values() for j in par}
    ligados |= {m.links[k][c] for k in lks_par for c in ("i", "j")}
    ligados |= {m.links[k][c] for k in m.links if m.links[k].get("cinta") for c in ("i", "j")}   # nucleo/cintas
    ligados |= {j for par in unir for j in par}
    ligados |= {j for a in m.areas.values() if _tipo_area(m, a) in AR.COM_RIGIDEZ for j in a["nos"]}
    if getattr(m, "casca_convertido", False):         # barras em cascas: a junta liga pelo corpo rígido das pontas
        ligados |= {j for a in m.areas.values() if _tipo_area(m, a) in AR.RESTRICAO for j in a["nos"]}
        from nucleo.casca_rotulas import juntas as _juntas_rotula
        ligados |= _juntas_rotula(m)                 # rótula da barra em casca: junta ↔ nó mestre (molas)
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
    from nucleo.apoio_local import aplicar as _apoio_local          # apoio nos eixos locais do nó (erros-25)
    _apoio_local(m, mod, mapa, novo_no)
    from nucleo.sapatas_molas import aplicar as _molas_sapatas      # sapata com molas: apoio elástico (22/dez)
    _molas_sapatas(m, mod, mapa)
    from nucleo.molas_no import aplicar as _molas_no                # molas de nó do SAP2000 (erros-15)
    _molas_no(m, mod, mapa)
    LM.aplicar(m, mod, mapa, lks_mola)
    LM.aplicar_entre(m, mod, mapa, lks_par)
    if getattr(m, "casca_rotulas", None):           # rótula/liberação da barra em casca (nucleo/casca_rotulas)
        from nucleo.casca_rotulas import aplicar as _rotulas_casca
        _rotulas_casca(m, mod, mapa)
    for k, gdl in links_vinc:                        # link de comprimento nulo que não prende tudo: GDL iguais
        lk = m.links[k]
        mod.vinculos.append((mapa["juntas"][lk["i"]], mapa["juntas"][lk["j"]], gdl))

    # cargas por barra e nodais, já multiplicadas pelos fatores da combinação
    cargas_barra, pontuais, cargas_casca = cg["barra"], cg["pontuais"], cg["casca"]
    perdida = MC.aplicar_nodais(mod, mapa["juntas"], ligados, cg, mapa.get("apoio_local"))
    mapa["recalques"] = len(cg["recalques"])
    if cg.get("momentos_dist"):                              # erros-38: esforços do momento distribuído
        mapa["momento_dist"] = cg["momentos_dist"]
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
        cortes = _cortes(b, f, L, trecho_max / NP_DIV if s.get("np") else trecho_max, cargas_barra, pontuais, internos,
                         nas_barras)                       # não prismática: trechos de 1/4 (erros-37: 0,3 % → 0,02 %)
        meio = cortes.pop()
        if b.get("mola_linha"):                            # mola de linha (erros-38): pontos da divisão do SAP2000
            cortes = ML.cortes(L, cortes)
        if b.get("off"):                                   # end offsets (erros-37): faces e trechos rígidos
            cortes = OB.cortes(b, L, cortes)
        no_meio = {x: j for x, j in meio}
        nos_b = [ni]
        for c in cortes[1:-1]:
            j = no_meio.get(c)
            if isinstance(j, tuple):                       # nó da malha de uma chapa sobre a barra
                comp = comp or CZ.Compartilhados(novo_no)  # cruzamento ("X"): o mesmo nó nas duas barras
                if tem_desloc:                             # barra fora do eixo: barra rígida até o nó da chapa
                    nos_b.append(novo_no(xi + di + (xj + dj - xi - di) * (c / L)))
                    nq = comp.no(j[1]) if j[0] == "X" else novo_no(j[1])
                    barras_mod.append(Barra(len(barras_mod) + 1, nq, nos_b[-1], sec_rigida, mat_b))
                    rigidas.append(len(barras_mod))
                else:
                    nos_b.append(comp.no(j[1]) if j[0] == "X" else novo_no(j[1]))
                continue
            if j is not None and not tem_desloc:
                nos_b.append(mj[j])                        # o nó do SAP2000 que está sobre a barra
                continue
            if MT.EM_LOTE:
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
        rig, k0, k1 = OB.faixas(b, L, cortes) if b.get("off") else ((), 0, ult)
        if s.get("np"):                                    # não prismática (erros-37): seção de cada trecho
            from nucleo.sap.nao_prismatica import props_trecho
            secs = [secao_de(f"{b['secao']} @{f}.{k}", b.get("mod"),
                             props_trecho(m.secoes, s, L, cortes[k], cortes[k + 1])) for k in range(ult + 1)]
        for k in range(ult + 1):
            lig_i, lig_j = lig_i0 if k == k0 else Ligacao(), lig_j0 if k == k1 else Ligacao()
            # erros-47: trecho rígido do offset com a rigidez do link (30× a maior barra cedia: com carga 0,2 % fora)
            sec_k = OB.secao_rigida(mod, sec_b, maior.Izz * f_link, maior.Zzz * f_link) if k in rig \
                else secs[k] if s.get("np") else sec_b
            mod.barras.append(Barra(len(mod.barras) + 1, nos_b[k], nos_b[k + 1], sec_k, mat_b, beta=beta,
                                    lig_i=lig_i, lig_j=lig_j))
            ids.append(len(mod.barras))
            if k in rig:
                rigidas.append(len(mod.barras))
        # saltos: estações internas com força concentrada (pontual na barra, nó intermediário) — a tabela de esforços
        # dá os dois lados aí, como o SAP2000 (23/dez)
        saltos = sorted({c for c in [min(max(float(x), 0.0), L) for x, _ in pontuais.get(f, [])] + [x for x, _ in meio]
                         if 1e-6 < c < L - 1e-6})
        if b.get("off"):                                   # esforços só no comprimento livre (erros-37)
            mapa["barras"][f] = {"elementos": ids[k0:k1 + 1], "estacoes": cortes[k0:k1 + 2], "theta": theta,
                                 "saltos": [x for x in saltos if cortes[k0] < x < cortes[k1 + 1]]}
        else:
            mapa["barras"][f] = {"elementos": ids, "estacoes": cortes, "theta": theta, "saltos": saltos}
        plano[f] = (list(ids), R, list(cortes), list(nos_b))
        pend.append((f, ids, R, cortes, nos_b))
        if adiados and adiados[-1][1] == ib:
            desl[ib] = (xi, xj, di, dj)
    _nos_adiados(nos_mod, adiados, desl)
    ML.aplicar(m, mod, mapa, plano, novo_no)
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
    from nucleo.sap.constraints_sap import na_malha as _constraints     # Body/Diaphragm de terceiros (erros-31)
    _constraints(m, mod, mapa)
    # Translada para perto da origem (canto mínimo → 0): o MASTAN2 enquadra a vista isométrica incluindo a origem
    # global (onde desenha o triedro) — com coordenadas de planta (X 18 m, EL 36 m) o modelo saía minúsculo nos
    # prints (03/dez). Não muda a análise; coordenada MASTAN2 + mapa["origem"] = coordenada original.
    o = np.zeros(3)
    if transladar and mod.nos:
        o = np.min([[n.x, n.y, n.z] for n in mod.nos], axis=0)
        for n in mod.nos:
            n.x, n.y, n.z = n.x - o[0], n.y - o[1], n.z - o[2]
    if cg.get("casca_temp"):                         # temperatura nas áreas (erros-35): F = K·d_livre nos nós
        from nucleo.sap.temperatura_area import aplicar as _temp_areas
        _temp_areas(mod, mapa, cg["casca_temp"])
    mapa["origem"] = o.tolist()
    mapa["carga_perdida"] = perdida.tolist()
    if registro is not None:
        registro.update(barras=plano, giros=giros, ligados=ligados, malhas=malhas, trecho=trecho_max)   # r53: cascas
    return mod, mapa
