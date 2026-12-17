"""Cargas da combinação na malha de cálculo (nucleo.sap.mastan) e a MALHA REAPROVEITADA entre combinações (17/dez).

A malha (nós, cortes das barras, trechos rígidos, links, cintas, abraçadeiras que giram) só depende da combinação
pelos pontos onde as cargas começam e terminam (cortes das barras). montar_mastan levava ~1 s por combinação num
andaime de tubos soltos de 8 mil elementos — 80 % do fluxo de 1ª ordem com 25 combinações —, quase tudo montando a
mesma malha de novo. Agora a 1ª montagem guarda um MOLDE (a malha e, por barra, os elementos, os eixos e os cortes);
as combinações com os mesmos pontos de carga (assinatura) copiam o molde e recebem só as cargas, com as MESMAS
funções e na mesma ordem da montagem completa — o resultado é bit a bit o mesmo.

Fica de fora (montagem completa a cada combinação, como antes): malha com cascas ou carga em casca (a carga das
cascas vai para os nós da malha das áreas)."""
from __future__ import annotations

import numpy as np

from nucleo.sap.constantes import GRAVIDADE, SAP_PARA_MASTAN
from nucleo.sap.geometria import _media_trapezios

MAX_MOLDES = 4                 # assinaturas diferentes guardadas por projeto (cada molde é uma malha inteira)
ZERO6 = (0.0,) * 6             # carga / recalque de nó sem carga (o padrão de nucleo.modelo.No)


def cargas_da_combinacao(m, casos: list) -> dict:
    """Cargas da combinação já multiplicadas pelos fatores: por barra (direção, trechos), pontuais, nodais, recalques,
    deformações, cascas — e o peso próprio (barras e acessórios). Mesma conta que ficava em montar_mastan."""
    from nucleo.sap.areas_sap import _cargas_area_analise
    from nucleo.sap.modelo_sap import padrao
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
    return {"barra": cargas_barra, "pontuais": pontuais, "nodais": nodais, "recalques": recalques,
            "deformacoes": deformacoes, "casca": cargas_casca}


def assinatura(cg: dict) -> dict:
    """O que a carga muda na malha: os pontos de início/fim dos trechos e das cargas pontuais de cada barra (viram
    cortes). Mesma assinatura = mesma malha."""
    out: dict = {}
    for f, lst in cg["barra"].items():
        out.setdefault(f, set()).update(x for _, tr in lst for a, c, _, _ in tr for x in (a, c))
    for f, lst in cg["pontuais"].items():
        out.setdefault(f, set()).update(("P", float(x)) for x, _ in lst)
    return {f: frozenset(v) for f, v in out.items()}


def aplicar_nodais(mod, juntas: dict, ligados: set, cg: dict) -> np.ndarray:
    """Cargas nodais e recalques (eixos MASTAN2) nos nós da malha; devolve a carga perdida (nó inativo)."""
    perdida = np.zeros(3)
    for j, F in cg["nodais"].items():
        if j not in ligados:      # carga em nó inativo: o SAP2000 também não a aplica
            perdida += F[:3]
            continue
        n = mod.no(juntas[j])
        Fx, Fy, Fz, Mx, My, Mz = F
        n.carga = (Fx, Fz, -Fy, Mx, Mz, -My)
    for j, U in cg["recalques"].items():           # deslocamento imposto no apoio (eixos MASTAN2)
        n = mod.no(juntas[j])
        n.recalque = (U[0], U[2], -U[1], U[3], U[5], -U[4])
    return perdida


def carga_trecho(lst: list, R: np.ndarray, a: float, c: float) -> tuple:
    """Carga uniforme do trecho [a, c] da barra nos eixos locais (resultante exata do trecho)."""
    q = np.zeros(3)
    for dvec, tr in lst:
        q += dvec * _media_trapezios(tr, a, c)
    return tuple(float(v) for v in R @ (SAP_PARA_MASTAN @ q))


def temperatura(cg: dict, f: int) -> tuple:
    """Deformação imposta da barra no campo temperatura (dT = ε, α = 1)."""
    e = cg["deformacoes"].get(f)
    return (e, 0.0, 0.0, 1.0) if e else (0.0, 0.0, 0.0, 0.0)


def aplicar_barra(mod, f: int, ids: list, R: np.ndarray, cortes: list, nos_b: list, cg: dict) -> None:
    """Carga de cada trecho, deformação imposta e forças pontuais (nó do corte mais próximo) da barra f."""
    lst = cg["barra"].get(f, [])
    tp = temperatura(cg, f)
    for k, e in enumerate(ids):
        b = mod.barras[e - 1]
        b.carga_unif = carga_trecho(lst, R, cortes[k], cortes[k + 1])
        b.temperatura = tp
    for x, F in cg["pontuais"].get(f, []):         # força pontual → nó do corte (eixos MASTAN2)
        k = int(np.argmin([abs(c - x) for c in cortes]))
        n = mod.no(nos_b[k])
        Fm = SAP_PARA_MASTAN @ F
        n.carga = tuple(np.add(n.carga, [Fm[0], Fm[1], Fm[2], 0.0, 0.0, 0.0]))


def molde_valido(mod, cg: dict) -> bool:
    """Dá para reaproveitar esta malha? Cascas e cargas em casca ficam na montagem completa."""
    return not mod.cascas and not cg["casca"]


def com_molde(molde: dict, cg: dict, titulo: str) -> tuple:
    """(modelo, mapa) da combinação a partir do molde: cópia da malha, cargas zeradas e aplicadas como em
    montar_mastan (nodais → barras na ordem do modelo → giro das cargas nas abraçadeiras que giram)."""
    from nucleo.abracadeira_giro import girar_carga
    mod = molde["modelo"].copia()
    mod.titulo = titulo
    for n in mod.nos:
        n.carga = n.recalque = ZERO6
    mapa = dict(molde["mapa"])
    perdida = aplicar_nodais(mod, mapa["juntas"], molde["ligados"], cg)
    mapa["recalques"] = len(cg["recalques"])
    for f, (ids, R, cortes, nos_b) in molde["barras"].items():
        aplicar_barra(mod, f, ids, R, cortes, nos_b, cg)
    giros = molde["giros"]
    antes = {fonte: mod.barras[fonte - 1].carga_unif for _, fonte, *_ in giros}
    for e, fonte, R0, R1 in giros:
        mod.barras[e - 1].carga_unif = girar_carga(R0, R1, antes[fonte])
    mapa["carga_perdida"] = perdida.tolist()
    return mod, mapa


def malha(m, combo: str, moldes: list, **kw) -> tuple:
    """montar_mastan com a malha reaproveitada: moldes = lista (do Projeto) de (assinatura, opções, molde). O molde
    vale só para o mesmo objeto de modelo (a interface troca proj.sap ao reler a origem ou desenhar um esboço) e
    quem edita o modelo descarta os moldes (Projeto.atualizar)."""
    from pathlib import Path

    from nucleo.sap.mastan import montar_mastan
    from nucleo.sap.modelo_sap import expandir
    cg = cargas_da_combinacao(m, expandir(m, combo))
    ass, opc = assinatura(cg), tuple(sorted(kw.items()))
    for a, o, molde in list(moldes):
        if molde["sap"] is m and o == opc and a == ass and molde_valido(molde["modelo"], cg):
            return com_molde(molde, cg, f"{Path(m.arquivo).stem} — {combo}")
    reg: dict = {}
    mod, mapa = montar_mastan(m, combo, cargas=cg, registro=reg, **kw)
    if molde_valido(mod, cg):
        reg.update(modelo=mod.copia(), mapa=dict(mapa), sap=m)
        moldes.append((ass, opc, reg))
        del moldes[:-MAX_MOLDES]
    return mod, mapa
