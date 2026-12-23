"""Deslocamentos em serviço pela NBR 8800 Anexo C (20/dez): combinações de serviço (as do modelo marcadas
"Deflection", como no SAP2000; sem elas, geradas dos padrões com fatores 1,0), flecha medida no vão do ELEMENTO
(barras colineares em sequência, entre apoios, links ou fim da linha — não em cada trecho da malha) e limite da
Tabela C.1 por tipo de elemento (automático ou escolhido). Balanço: L de referência = 2 × comprimento; pilar:
deslocamento horizontal do topo em relação à base, H/…"""
from __future__ import annotations

import numpy as np

from nucleo.memoria_calculo.calculos import _geo_flechas
from nucleo.normas import combinacoes as CB

# Tabela C.1 (valores; nome próprio): chave → (elemento, divisor, grandeza de referência)
TABELA_C1 = {
    "viga_piso": ("Viga de piso", 350, "L"),
    "viga_cobertura": ("Viga de cobertura", 250, "L"),
    "viga_pilar": ("Viga que suporta pilar", 500, "L"),
    "terca": ("Terça / travessa de fechamento", 180, "L"),
    "rolamento_200": ("Viga de rolamento (ponte < 200 kN)", 600, "L"),
    "rolamento_mais": ("Viga de rolamento (ponte ≥ 200 kN)", 800, "L"),
    "pilar_galpao": ("Pilar de galpão (topo × base)", 300, "H"),
    "pilar_edificio": ("Pilar de edifício de 2 ou mais pavimentos (topo × base)", 400, "H"),
}
AUTO = {"viga": "viga_piso", "pilar": "pilar_galpao"}
SERVICO = "Deflection"                    # SteelDesign da combinação no SAP2000 (verificação de flecha)
PREFIXO_GERADA = "ELS-"


# ---- combinações de serviço ------------------------------------------------------------------------------------------
def combos_servico(m) -> list[str]:
    return [c for c, d in m.combos.items() if d.get("aco") == SERVICO]


def gerar_servico(padroes: dict, combos: dict | None = None) -> dict:
    """{nome: casos} das combinações de serviço com fator 1,0. Com combinações de projeto no modelo: uma por
    combinação, com os mesmos padrões e fator 1,0 (posições de carga móvel e ações alternativas continuam separadas
    — 20/dez: somar todas as variáveis punha a talha em todas as posições ao mesmo tempo). Sem combinações: permanentes
    + variáveis com fator 1,0; cada ação ambiental (vento…) numa combinação própria."""
    vistos, out = set(), {}
    for d in (combos or {}).values():
        if d.get("aco") == SERVICO or not d.get("casos"):
            continue
        casos = [(p, 1.0 if float(f) >= 0 else -1.0) for p, f in d["casos"] if p in padroes]
        chave = tuple(sorted(casos))
        if len(casos) == len(d["casos"]) and chave not in vistos:     # só padrões (combinação de combinações: fora)
            vistos.add(chave)
            out[f"{PREFIXO_GERADA}{len(out) + 1:02d}"] = casos
    if out:
        return out
    g = CB._grupos(padroes)
    base = [(p, 1.0) for p, _ in g["G"] + g["Q"] + g["T"]]
    for amb in [None] + g["E"]:
        casos = base + ([(amb[0], 1.0)] if amb else [])
        if casos:
            out[f"{PREFIXO_GERADA}{len(out) + 1:02d}"] = casos
    return out


def rodadas_servico(proj, analise: str = "1a", motor: str = "interno") -> tuple[dict, bool]:
    """({combo: Rodada}, geradas). Usa as combinações de serviço do modelo (rodando as que faltam); sem nenhuma, gera
    as de fatores 1,0, roda e as tira do modelo de novo (o modelo do usuário não muda)."""
    from nucleo import cache_disco as CD
    m = proj.sap
    nomes = combos_servico(m)
    if nomes:
        rods = {}
        with CD.congelado(proj):      # o modelo não muda aqui: o hash dele (cache em disco) uma vez só (rodada 11)
            for c in nomes:
                rods[c] = proj.rodadas.get((c, analise)) or proj.rodar(c, analise, motor)
        return rods, False
    novas = {c: casos for c, casos in gerar_servico(m.padroes, m.combos).items() if c not in m.combos}
    rods = {}
    try:
        for c, casos in novas.items():
            m.combos[c] = {"tipo": "Linear Add", "aco": SERVICO, "casos": casos}
            with CD.congelado(proj):
                rods[c] = proj.rodar(c, analise, motor)
    finally:
        for c in novas:
            m.combos.pop(c, None)
            proj.rodadas.pop((c, analise), None)
    return rods, True


# ---- elementos (vãos) ----------------------------------------------------------------------------------------------
def _eixo(m, f):
    b = m.barras[f]
    d = np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)
    n = float(np.linalg.norm(d))
    return d / n if n > 1e-9 else d, n


def elementos(m) -> list[dict]:
    """Barras colineares em sequência formam um elemento; ele termina em apoio, em ponta de link ou onde não há
    continuação reta única. [{"barras": [(f, sentido)], "nos": [j0, j1], "L", "U", "tipo": viga|pilar, "balanco"}]
    balanco = "i"/"j" se essa ponta é livre (só o elemento chega nela, sem apoio)."""
    no_barras: dict = {}
    for f, b in m.barras.items():
        for j in (b["i"], b["j"]):
            no_barras.setdefault(j, []).append(f)
    trava = {j for j, r in m.restricoes.items() if any(r)}
    for lk in getattr(m, "links", {}).values():
        trava.update((lk["i"], lk["j"]))
    eixo = {f: _eixo(m, f) for f in m.barras}

    def seguinte(f, j):
        if j in trava:
            return None
        cand = [g for g in no_barras[j] if g != f and abs(float(eixo[f][0] @ eixo[g][0])) > 0.9995]
        return cand[0] if len(cand) == 1 else None

    vistos, out = set(), []
    for f0 in m.barras:
        if f0 in vistos or eixo[f0][1] < 1e-6:
            continue
        cadeia = [(f0, 1)]
        vistos.add(f0)
        for lado in (-1, 1):                               # para trás (pelo nó i) e para frente (pelo nó j)
            f, s = f0, 1
            while True:
                j = m.barras[f]["j"] if s * lado > 0 else m.barras[f]["i"]
                g = seguinte(f, j)
                if g is None or g in vistos:
                    break
                sg = 1 if (m.barras[g]["i"] == j) == (lado > 0) else -1
                vistos.add(g)
                cadeia = cadeia + [(g, sg)] if lado > 0 else [(g, sg)] + cadeia
                f, s = g, sg
        ini = m.barras[cadeia[0][0]]["i" if cadeia[0][1] > 0 else "j"]
        fim = m.barras[cadeia[-1][0]]["j" if cadeia[-1][1] > 0 else "i"]
        p0, p1 = np.asarray(m.juntas[ini], float), np.asarray(m.juntas[fim], float)
        L = float(np.linalg.norm(p1 - p0))
        U = (p1 - p0) / L
        livre = {k: (len(no_barras[j]) == 1 and j not in trava) for k, j in (("i", ini), ("j", fim))}
        bal = "i" if livre["i"] and not livre["j"] else "j" if livre["j"] and not livre["i"] else None
        tipo = _tipo(m, U, ini, fim, p0, p1)
        if tipo:
            out.append({"barras": cadeia, "nos": [ini, fim], "L": L, "U": U, "balanco": bal, "tipo": tipo})
    return _so_vigas_carregadas(m, out)


def _carga_direta(m) -> tuple[set, set]:
    """(barras, nós) com carga aplicada diretamente (barra, ponto, nó, área) em algum padrão — sem o peso próprio."""
    bs, ns = set(), set()
    for pad in getattr(m, "padroes", {}).values():
        bs.update(c.barra for c in getattr(pad, "barras", []))
        bs.update(c.barra for c in getattr(pad, "pontos", []))
        ns.update(j for j, _ in getattr(pad, "nos", []))
        for c in getattr(pad, "areas", []):
            nos_a = set(getattr(m, "areas", {}).get(c.area, {}).get("nos", []))
            bs.update(f for f, b in m.barras.items() if b["i"] in nos_a and b["j"] in nos_a)
    return bs, ns


def _so_vigas_carregadas(m, els: list) -> list:
    """Viga = elemento que recebe carga (no vão ou nos nós internos); barra de treliçamento/travamento sem carga
    própria (só peso próprio) não é viga da Tabela C.1 (20/dez: tubo de 250 mm do treliçado da coluna aparecia como
    viga de piso). Modelo sem nenhuma carga além do peso próprio: todas as vigas ficam."""
    bs, ns = _carga_direta(m)
    if not bs and not ns:
        return els
    out = []
    for el in els:
        fs = [f for f, _ in el["barras"]]
        internos = {m.barras[f][k] for f in fs for k in ("i", "j")} - set(el["nos"])
        if el["tipo"] != "viga" or bs.intersection(fs) or ns & internos:
            out.append(el)
    return out


def _tipo(m, U, ini, fim, p0, p1) -> str | None:
    """Tabela C.1 vale para viga (até 30° com a horizontal) e pilar (vertical nascendo num apoio). Montante e
    diagonal de treliça / contraventamento (inclinado, ou vertical sem apoio na base) não entram (20/dez: o
    montante de 600 mm da treliça era verificado como pilar de galpão, H/300)."""
    if abs(U[2]) <= 0.5:
        return "viga"
    base = ini if p0[2] <= p1[2] else fim
    if abs(U[2]) > 0.7 and any(m.restricoes.get(base, ())):
        return "pilar"
    return None


def _pontos(proj, combo):
    """{barra: (índices dos nós da malha em ordem de t, t)} e o índice do nó da malha de cada junta de ponta."""
    prep = _geo_flechas(proj, combo)
    if prep is None:
        return None, None
    no, seg, barras, L, U, t, ni, nj = prep
    o = np.lexsort((t, seg))
    # seg[o] em ordem: os nós de cada barra são uma fatia contígua de o (a mesma de o[seg[o] == s], na mesma
    # ordem; rodada 11 de tempo: a máscara por barra eram 17 mil × 30 mil comparações por combinação)
    so = seg[o]
    ini = np.searchsorted(so, np.arange(len(barras)), "left")
    fim = np.searchsorted(so, np.arange(len(barras)), "right")
    por = {}
    for s, f in enumerate(barras):
        k = o[ini[s]:fim[s]]
        por[int(f)] = (no[k], t[k])
    return por, prep


def flecha(proj, rod, el: dict, por: dict, D: np.ndarray | None = None,
           comps: dict | None = None) -> tuple[float, float]:
    """(Δ mm, x mm do início): viga = maior deslocamento perpendicular ao eixo descontada a reta entre as pontas
    (balanço: descontado só o deslocamento da ponta apoiada); pilar = deslocamento horizontal do topo − base.
    D = proj.deslocamentos_sap(rod)[:, :3] e comps = {barra: comprimento} já calculados (verificar: uma vez por
    combinação, não por elemento — rodada 11 de tempo)."""
    D = proj.deslocamentos_sap(rod)[:, :3] if D is None else D
    nos, xs, off = [], [], 0.0
    m = proj.sap
    for f, s in el["barras"]:
        idx, t = por[f]
        Lf = _eixo(m, f)[1] if comps is None else comps[f]
        if s < 0:
            idx, t = idx[::-1], 1 - t[::-1]
        nos.extend(idx.tolist())
        xs.extend((off + t * Lf).tolist())
        off += Lf
    nos, xs = np.asarray(nos), np.asarray(xs)
    d0, d1 = D[nos[np.argmin(xs)]], D[nos[np.argmax(xs)]]
    if el["tipo"] == "pilar":
        base, topo = (d0, d1) if el["U"][2] > 0 else (d1, d0)
        return float(np.linalg.norm((topo - base)[:2])), float(el["L"])
    r = xs / max(el["L"], 1e-9)
    if el["balanco"] == "j":
        rel = D[nos] - d0
    elif el["balanco"] == "i":
        rel = D[nos] - d1
    else:
        rel = D[nos] - ((1 - r)[:, None] * d0 + r[:, None] * d1)
    rel = rel - (rel @ el["U"])[:, None] * el["U"]
    d = np.linalg.norm(rel, axis=1)
    k = int(np.argmax(d))
    return float(d[k]), float(xs[k])


def chave_tipo(el: dict, escolha: dict | None = None) -> str:
    escolha = escolha or {}
    return escolha.get(el["tipo"]) or AUTO[el["tipo"]]


def verificar(proj, rods: dict, escolha: dict | None = None) -> list[dict]:
    """Uma linha por elemento (a pior combinação de serviço), ordenadas pela razão Δ/Δadm (maior primeiro).
    escolha = {"viga": chave da TABELA_C1, "pilar": chave} (sem = automático)."""
    m = proj.sap
    els = elementos(m)
    pior: dict = {}
    comps = {f: _eixo(m, f)[1] for el in els for f, _ in el["barras"]}
    for c, rod in rods.items():
        if rod.passos[-1].desloc is None:
            continue
        por, _ = _pontos(proj, c)
        if por is None:
            continue
        D = proj.deslocamentos_sap(rod)[:, :3]
        for k, el in enumerate(els):
            if any(f not in por for f, _ in el["barras"]):
                continue
            dlt, x = flecha(proj, rod, el, por, D, comps)
            if k not in pior or dlt > pior[k][0]:
                pior[k] = (dlt, x, c)
    out = []
    for k, (dlt, x, c) in pior.items():
        el = els[k]
        tk = chave_tipo(el, escolha)
        nome, div, gr = TABELA_C1[tk]
        Lref = el["L"] * (2 if el["balanco"] and el["tipo"] == "viga" else 1)
        adm = Lref / div
        fs = [f for f, _ in el["barras"]]
        out.append({"elemento": str(fs[0]) if len(fs) == 1 else f"{fs[0]}–{fs[-1]} ({len(fs)} barras)",
                    "barras": fs, "secao": m.barras[fs[0]]["secao"], "L": el["L"], "Lref": Lref, "x": x,
                    "delta": dlt, "adm": adm, "razao": dlt / adm if adm > 0 else 0.0, "combo": c, "tipo": nome,
                    "div": div, "gr": gr,
                    "limite": f"{gr}/{div}" + (" (L = 2 × balanço)" if Lref != el["L"] else ""),
                    "ok": dlt <= adm})
    return sorted(out, key=lambda r: -r["razao"])
