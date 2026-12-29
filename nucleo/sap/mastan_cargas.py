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


def cargas_da_combinacao(m, casos: list, cache: dict | None = None, barras: bool = True) -> dict:
    """Cargas da combinação já multiplicadas pelos fatores: por barra (direção, trechos), pontuais, nodais, recalques,
    deformações, cascas — e o peso próprio (barras e acessórios). Mesma conta que ficava em montar_mastan. cache =
    dict do Projeto (vale enquanto o modelo é o mesmo objeto e não muda — Projeto.atualizar o esvazia): guarda as
    cargas nodais de cada padrão em arrays e o comprimento/peso por metro de cada barra (nucleo.sap.nodais).
    barras=False: sem as listas por barra ("barra" = None) nem cargas de área — a malha leve tira as cargas
    distribuídas direto dos padrões (malha_leve.estrutura_casos); só para combinação sem carga de área."""
    from nucleo.sap.areas_sap import _cargas_area_analise
    from nucleo.sap.modelo_sap import padrao
    from nucleo.sap.nodais import Nodais, do_padrao
    from nucleo.sap.temperatura_area import da_combinacao as _temp_areas
    _validar(m, cache)
    cargas_barra: dict[int, list] = {}
    pontuais: dict[int, list] = {}
    momentos: dict[int, list] = {}               # erros-37: momento concentrado na barra (vetor global, N·mm)
    nodais = Nodais()
    recalques: dict[int, np.ndarray] = {}
    deformacoes: dict[int, float] = {}
    curvaturas: dict = {}                        # barra → α·∇T global (eixos do SAP2000), 1/mm
    distorcoes: dict = {}                        # barra → (γ·direção, κ1·e1, e1) globais (erros-47)
    peso = 0.0
    for caso, fc in casos:
        p = _padrao(m, caso, cache)
        peso += fc * p.peso_proprio
        J, V = do_padrao(p, cache, caso)
        nodais.somar(J, fc * V)                      # = nodais[j] = nodais.get(j, 0) + fc·F, carga a carga
        for cb in p.barras if barras else ():
            cargas_barra.setdefault(cb.barra, []).append((fc * cb.direcao, cb.trechos))
        for cp in getattr(p, "pontos", []):
            pontuais.setdefault(cp.barra, []).append((cp.dist, fc * cp.P * cp.direcao))
        for cp in getattr(p, "momentos", []):        # o corte vem de uma força nula; o momento vai ao nó dele
            pontuais.setdefault(cp.barra, []).append((cp.dist, np.zeros(3)))
            momentos.setdefault(cp.barra, []).append((cp.dist, fc * cp.P * cp.direcao))
        for j, U in getattr(p, "recalques", []):
            recalques[j] = recalques.get(j, np.zeros(6)) + fc * U
        for f, e in getattr(p, "deformacoes", []):
            deformacoes[f] = deformacoes.get(f, 0.0) + fc * e
        for f, a2, a3 in getattr(p, "curvaturas", []):           # gradiente de temperatura (erros-16)
            _, e2, e3 = m.eixos_sap(f)
            curvaturas[f] = curvaturas.get(f, 0.0) + fc * (a2 * e2 + a3 * e3)
        for f, g2, g3, k1 in getattr(p, "distorcoes", []):        # distorção/torção imposta (erros-47)
            e1, e2, e3 = m.eixos_sap(f)
            v = distorcoes.get(f, np.zeros(9))
            distorcoes[f] = np.r_[v[:6] + fc * np.r_[g2 * e2 + g3 * e3, k1 * e1], e1]
    cargas_casca = (_cargas_area_analise(m, casos, cargas_barra, nodais, peso_padrao=lambda c: padrao(m, c))
                    if barras else {})
    if peso and barras:
        g = peso * GRAVIDADE
        for f, L, q in _pesos_barras(m, cache):
            cargas_barra.setdefault(f, []).append((g, [(0.0, L, q, q)]))
    if peso:                                         # tampas e cordões de solda: peso no nó (nucleo.acessorios)
        from nucleo.acessorios import pesos as _pesos_acessorios
        for j, w in _pesos_acessorios(m):
            nodais[j] = nodais.get(j, np.zeros(6)) + np.r_[peso * w * GRAVIDADE, 0.0, 0.0, 0.0]
    return {"barra": cargas_barra if barras else None, "pontuais": pontuais, "momentos": momentos, "nodais": nodais,
            "recalques": recalques, "deformacoes": deformacoes,
            "curvaturas": curvaturas, "distorcoes": distorcoes, "casca": cargas_casca, "casos": list(casos),
            "casca_temp": _temp_areas(m, casos) if barras else {},         # α·ΔT por área (erros-35)
            "peso": peso, "pesos": _pesos_barras(m, cache) if peso and not barras else [],
            "momentos_dist": _momentos_dist(m, casos, lambda c: _padrao(m, c, cache)),   # erros-38
            "curv_var": _curv_var(m, casos, lambda c: _padrao(m, c, cache))}             # erros-47


def _curv_var(m, casos, padrao) -> dict:
    from nucleo.sap.curvatura_linear import da_combinacao
    return da_combinacao(m, casos, padrao)


def _momentos_dist(m, casos, padrao) -> dict:
    from nucleo.sap.momento_distribuido import da_combinacao
    return da_combinacao(m, casos, padrao)


SO_CARGAS = ("padroes", "combos", "casos")   # campos do ModeloSAP que só têm cargas (a malha não depende deles)


def assinatura_estrutural(m) -> str | None:
    """Hash do ModeloSAP sem as cargas (SO_CARGAS) nem o caminho do arquivo (r28): igual = a mesma malha para os
    mesmos pontos de carga (a assinatura do molde cobre os pontos). None = algo sem hash estável (não reaproveita).
    r31: dicionários grandes (juntas, barras, rótulos…) por colunas (nucleo/hash_tabela), sem um f-string por número."""
    from nucleo.cache_disco import campos_modelo
    from nucleo.hash_tabela import NaoHashavel, hash_campos
    try:
        return hash_campos(campos_modelo(m, SO_CARGAS))
    except NaoHashavel:
        return None


def _validar(m, cache: dict | None) -> None:
    """O cache vale para um objeto de modelo só (a interface troca proj.sap ao reler a origem)."""
    if cache is not None and cache.get("sap") is not m:
        cache.clear()
        cache["sap"] = m


def _padrao(m, nome: str, cache: dict | None):
    """modelo_sap.padrao, guardado no cache (o de aceleração é gerado barra a barra a cada chamada)."""
    from nucleo.sap.modelo_sap import padrao
    if cache is None:
        return padrao(m, nome)
    ch = ("padrao", nome)
    if ch not in cache:
        cache[ch] = padrao(m, nome)
    return cache[ch]


def chave_rapida(m, casos: list, cache: dict | None) -> tuple | None:
    """O que define a assinatura sem montar as listas por barra: os casos com carga distribuída ou pontual em barra
    (os pontos de corte são os trechos e distâncias deles, independem do fator) e se há peso próprio (trechos 0–L
    de todas as barras). None = algum caso com carga de área (as bordas recebem trechos que dependem da conta)."""
    ps = [(nome, fc, _padrao(m, nome, cache)) for nome, fc in casos]
    if any(getattr(p, "areas", None) for _, _, p in ps):
        return None
    peso = 0.0
    for _, fc, p in ps:
        peso += fc * p.peso_proprio
    return frozenset(n for n, _, p in ps if p.barras or getattr(p, "pontos", None) or getattr(p, "momentos", None)), \
        bool(peso)


def _pesos_barras(m, cache: dict | None) -> list:
    """[(barra, L, peso por comprimento)] de todas as barras (guardado no cache)."""
    if cache is not None and "pesos" in cache:
        return cache["pesos"]
    out = []
    for f, b in m.barras.items():
        s, mt = m.secoes[b["secao"]], m.materiais[m.secoes[b["secao"]]["Material"]]
        L = np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]])
        wm = float(s.get("WMod", 1.0) or 1.0) * b.get("mod", {}).get("WMod", 1.0)
        out.append((f, L, mt["gama"] * s["Area"] * wm))
    if cache is not None:
        cache["pesos"] = out
    return out


def assinatura(cg: dict) -> dict:
    """O que a carga muda na malha: os pontos de início/fim dos trechos e das cargas pontuais de cada barra (viram
    cortes). Mesma assinatura = mesma malha."""
    out: dict = {}
    for f, lst in cg["barra"].items():
        out.setdefault(f, set()).update(x for _, tr in lst for a, c, _, _ in tr for x in (a, c))
    for f, lst in cg["pontuais"].items():
        out.setdefault(f, set()).update(("P", float(x)) for x, _ in lst)
    return {f: frozenset(v) for f, v in out.items()}


def assinatura_rapida(m, casos: list, cache: dict | None) -> dict | None:
    """= assinatura(cargas_da_combinacao(m, casos, cache)) sem montar as listas por barra (rodada 10 de tempo, 23/dez:
    ~0,1 s por combinação nova no andaime grande, contando a malha leve pelas listas). Os cortes só dependem de QUAIS
    padrões têm carga em barra (trechos e distâncias, não o fator) e de haver peso próprio (trechos 0–L de todas as
    barras) — a chave_rapida —, então a assinatura fica guardada por chave. None = sem cache, com áreas no modelo
    (as bordas recebem trechos da conta das áreas) ou caso com carga de área."""
    if cache is None or getattr(m, "areas", None):
        return None
    ch = chave_rapida(m, casos, cache)
    if ch is None:
        return None
    k = ("assinatura", ch)
    if k not in cache:
        out: dict = {}
        for nome in ch[0]:
            p = _padrao(m, nome, cache)
            for cb in p.barras:
                out.setdefault(cb.barra, set()).update(x for a, c, _, _ in cb.trechos for x in (a, c))
            for cp in getattr(p, "pontos", []) + getattr(p, "momentos", []):
                out.setdefault(cp.barra, set()).add(("P", float(cp.dist)))
        if ch[1]:
            for f, L, _ in _pesos_barras(m, cache):
                out.setdefault(f, set()).update((0.0, L))
        cache[k] = {f: frozenset(v) for f, v in out.items()}
    return cache[k]


def aplicar_nodais(mod, juntas: dict, ligados: set, cg: dict, apoio_local: dict | None = None) -> np.ndarray:
    """Cargas nodais e recalques (eixos MASTAN2) nos nós da malha; devolve a carga perdida (nó inativo). apoio_local =
    mapa["apoio_local"]: o recalque do nó com apoio/mola nos eixos locais vai ao nó auxiliar preso (erros-26)."""
    perdida = np.zeros(3)
    for j, F in cg["nodais"].items():
        if j not in ligados:      # carga em nó inativo: o SAP2000 também não a aplica
            perdida += F[:3]
            continue
        n = mod.no(juntas[j])
        Fx, Fy, Fz, Mx, My, Mz = F
        n.carga = (Fx, Fz, -Fy, Mx, Mz, -My)
    for j, U in cg["recalques"].items():           # deslocamento imposto no apoio (eixos MASTAN2)
        n = mod.no((apoio_local or {}).get(juntas[j], juntas[j]))
        n.recalque = (U[0], U[2], -U[1], U[3], U[5], -U[4])
    return perdida


def carga_trecho(lst: list, R: np.ndarray, a: float, c: float) -> tuple:
    """Carga uniforme do trecho [a, c] da barra nos eixos locais (resultante exata do trecho)."""
    q = np.zeros(3)
    for dvec, tr in lst:
        q += dvec * _media_trapezios(tr, a, c)
    return tuple(float(v) for v in R @ (SAP_PARA_MASTAN @ q))


def variacao_trecho(lst: list, R: np.ndarray, a: float, c: float) -> tuple:
    """Δw = w(c) − w(a) da carga linear do trecho [a, c] nos eixos locais (nucleo.carga_linear; 0 se uniforme)."""
    from nucleo.carga_linear import variacao_trapezios
    q = np.zeros(3)
    for dvec, tr in lst:
        q += dvec * variacao_trapezios(tr, a, c)
    return tuple(float(v) for v in R @ (SAP_PARA_MASTAN @ q))


def temperatura(cg: dict, f: int, R: np.ndarray | None = None) -> tuple:
    """Deformação imposta da barra no campo temperatura (dT = ε, α = 1); com gradiente (erros-16) o α·∇T global
    nos eixos do elemento (R): grad y' = a·y', grad z' = a·z'."""
    e = cg["deformacoes"].get(f)
    a = cg.get("curvaturas", {}).get(f)
    d = cg.get("distorcoes", {}).get(f)
    if d is not None and R is not None:          # erros-47: + (γy', γz', κx') — sentido da barra no elemento (sg)
        t0 = temperatura(dict(cg, distorcoes={}), f, R)
        sg = 1.0 if (R @ (SAP_PARA_MASTAN @ d[6:]))[0] >= 0 else -1.0
        g, k = sg * (R @ (SAP_PARA_MASTAN @ d[:3])), sg * (R @ (SAP_PARA_MASTAN @ d[3:6]))
        return (t0[0], t0[1], t0[2], 1.0, float(g[1]), float(g[2]), float(k[0]))
    if a is not None and R is not None:
        loc = R @ (SAP_PARA_MASTAN @ a)
        return (e or 0.0, float(loc[1]), float(loc[2]), 1.0)
    return (e, 0.0, 0.0, 1.0) if e else (0.0, 0.0, 0.0, 0.0)


def aplicar_barra(mod, f: int, ids: list, R: np.ndarray, cortes: list, nos_b: list, cg: dict) -> None:
    """Carga de cada trecho, deformação imposta e forças pontuais (nó do corte mais próximo) da barra f."""
    lst = cg["barra"].get(f, [])
    from nucleo.sap.curvatura_linear import rigidos, temperaturas
    tps = temperaturas(cg, f, R, cortes, len(ids), temperatura(cg, f, R), rigidos(mod, ids))   # erros-47
    for k, e in enumerate(ids):
        b = mod.barras[e - 1]
        b.carga_unif = carga_trecho(lst, R, cortes[k], cortes[k + 1])
        b.carga_var = variacao_trecho(lst, R, cortes[k], cortes[k + 1]) if lst else (0.0, 0.0, 0.0)
        b.temperatura = tps[k]
    aplicar_pontuais(mod, f, cortes, nos_b, cg)


def aplicar_pontuais(mod, f: int, cortes: list, nos_b: list, cg: dict) -> None:
    """Forças pontuais da barra f → nó do corte mais próximo (eixos MASTAN2)."""
    for x, F in cg["pontuais"].get(f, []):         # força pontual → nó do corte (eixos MASTAN2)
        k = int(np.argmin([abs(c - x) for c in cortes]))
        n = mod.no(nos_b[k])
        Fm = SAP_PARA_MASTAN @ F
        n.carga = tuple(np.add(n.carga, [Fm[0], Fm[1], Fm[2], 0.0, 0.0, 0.0]))
    for x, M in cg.get("momentos", {}).get(f, []):  # momento concentrado (erros-37) → nó do corte
        k = int(np.argmin([abs(c - x) for c in cortes]))
        n = mod.no(nos_b[k])
        Mm = SAP_PARA_MASTAN @ M
        n.carga = tuple(np.add(n.carga, [0.0, 0.0, 0.0, Mm[0], Mm[1], Mm[2]]))


def molde_valido(mod, cg: dict, molde: dict | None = None) -> bool:
    """Dá para reaproveitar esta malha? Sem cascas, sempre; com cascas (r53), se o molde sabe pôr as cargas delas
    (nucleo.sap.malha_leve_casca.preparo: o nó de cada ponto da malha das áreas)."""
    if not mod.cascas and not cg["casca"]:
        return True
    if molde is None or not mod.cascas:
        return False
    from nucleo.sap.malha_leve_casca import preparo
    return preparo(molde, molde["sap"]) is not None


def com_molde(molde: dict, cg: dict, titulo: str) -> tuple:
    """(modelo, mapa) da combinação a partir do molde: cópia da malha com as cargas da combinação, as mesmas de
    montar_mastan (nodais → barras na ordem do modelo → giro das cargas nas abraçadeiras que giram), calculadas em
    arrays pela malha leve (nucleo.sap.malha_leve; a versão objeto a objeto de antes fica nos testes)."""
    from nucleo.sap.malha_leve import MalhaLeve
    leve = MalhaLeve(molde, cg, dict(molde["mapa"]), titulo)
    return leve.modelo(), leve.mapa


def malha(m, combo: str, moldes: list, leve: bool = False, cache: dict | None = None, **kw) -> tuple:
    """montar_mastan com a malha reaproveitada: moldes = lista (do Projeto) de (assinatura, opções, molde). O molde
    vale só para o mesmo objeto de modelo (a interface troca proj.sap ao reler a origem ou desenhar um esboço) e
    quem edita o modelo descarta os moldes (Projeto.atualizar). leve = com molde, devolve (MalhaLeve, mapa) — só as
    cargas, sem copiar o Modelo (nucleo.sap.malha_leve). cache: o de cargas_da_combinacao; com ele, combinação com
    a mesma chave_rapida de uma já feita usa o molde dela sem montar as listas por barra nem a assinatura."""
    from pathlib import Path

    from nucleo.sap.malha_leve import MalhaLeve
    from nucleo.sap.mastan import montar_mastan
    from nucleo.sap.modelo_sap import expandir
    casos, opc, titulo = expandir(m, combo), tuple(sorted(kw.items())), f"{Path(m.arquivo).stem} — {combo}"
    _validar(m, cache)
    ch = chave_rapida(m, casos, cache) if leve and cache is not None else None
    if ch is not None:
        molde = cache.get(("molde", ch, opc))
        if (molde is not None and molde["sap"] is m and any(mo is molde for _, _, mo in moldes)
                and not molde["modelo"].cascas):          # cargas leves não têm as das cascas (r53)
            ml = MalhaLeve(molde, cargas_da_combinacao(m, casos, cache, barras=False), dict(molde["mapa"]), titulo)
            return ml, ml.mapa
        ass = assinatura_rapida(m, casos, cache)   # chave nova: molde com a mesma assinatura, sem as listas por barra
        for a, o, molde in list(moldes) if ass is not None else ():
            if molde["sap"] is m and o == opc and a == ass and not molde["modelo"].cascas:   # = molde_valido sem área
                cache[("molde", ch, opc)] = molde
                ml = MalhaLeve(molde, cargas_da_combinacao(m, casos, cache, barras=False), dict(molde["mapa"]), titulo)
                return ml, ml.mapa
    cg = cargas_da_combinacao(m, casos, cache)
    ass = assinatura(cg)
    for a, o, molde in list(moldes):
        if molde["sap"] is m and o == opc and a == ass and molde_valido(molde["modelo"], cg, molde):
            if not leve:
                return com_molde(molde, cg, titulo)
            if ch is not None and not molde["modelo"].cascas:
                cache[("molde", ch, opc)] = molde
            ml = MalhaLeve(molde, cg, dict(molde["mapa"]), titulo)
            return ml, ml.mapa
    reg: dict = {}
    mod, mapa = montar_mastan(m, combo, cargas=cg, registro=reg, cache=cache, **kw)   # geometria guardada
    reg.update(modelo=mod, mapa=dict(mapa), sap=m)
    if molde_valido(mod, cg, reg):
        reg.update(modelo=mod if leve else mod.copia())   # leve: a malha vira o molde
        moldes.append((ass, opc, reg))
        del moldes[:-MAX_MOLDES]
        if leve:                                     # sem a cópia (~0,3 s em 30 mil elementos)
            if ch is not None and not mod.cascas:
                cache[("molde", ch, opc)] = reg
            ml = MalhaLeve(reg, cg, mapa, mod.titulo)
            return ml, ml.mapa
    return mod, mapa
