"""Nós e barras: criar, dividir, partir, remover e importar linhas."""
from __future__ import annotations
import numpy as np
from nucleo.conversor_sap import DIRECOES, CargaBarra, ModeloSAP, Padrao
from nucleo.edicao.constantes import MATERIAIS_PADRAO, _proximo
from nucleo.edicao.areas import remover_area
from nucleo.edicao.links_cargas import remover_link
from nucleo.edicao.filtro_geo import IndiceEixos, cruz, no_vao, perto, pontos


def novo_modelo() -> ModeloSAP:
    m = ModeloSAP(juntas={}, restricoes={}, barras={}, secoes={}, materiais={}, padroes={}, combos={}, grupos={},
                  preferencias_aco={"Provision": "ASD", "AnalMethod": "Direct Analysis"})
    m.materiais["A36"] = dict(MATERIAIS_PADRAO["A36"])
    m.padroes["DEAD"] = Padrao("DEAD", 1.0)
    return m


def adicionar_no(m: ModeloSAP, x: float, y: float, z: float, tol: float = 0.5) -> int:
    """Nó novo (ou o existente na mesma posição, a menos de tol mm)."""
    p = np.array([x, y, z], float)
    if m.juntas:
        ks = list(m.juntas)
        for k in perto(pontos(m.juntas.values()), p, tol):      # filtro largo; o teste exato decide (mesma ordem)
            if np.linalg.norm(m.juntas[ks[k]] - p) <= tol:
                return ks[k]
    j = _proximo(m.juntas)
    m.juntas[j] = p
    return j


class _NosNovos:
    """adicionar_no repetido sem refazer a matriz de todos os nós a cada chamada (importar_linhas: ~3 600 nós num
    andaime, 0,5 ms cada só para montar a matriz). Mesma conta: filtro largo, teste exato na ordem do dicionário,
    número novo = maior + 1. Vale enquanto os nós só entram por aqui."""

    def __init__(self, m: ModeloSAP):
        self.m, self.ks, self.n = m, list(m.juntas), len(m.juntas)
        self.J = np.empty((max(2 * self.n, 64), 3))
        self.J[:self.n] = pontos(m.juntas.values())
        self.maior = max(m.juntas, default=0)

    def no(self, x: float, y: float, z: float, tol: float) -> int:
        p = np.array([x, y, z], float)
        if self.n:
            for k in perto(self.J[:self.n], p, tol):
                if np.linalg.norm(self.m.juntas[self.ks[k]] - p) <= tol:
                    return self.ks[k]
        j = self.maior + 1
        self.m.juntas[j] = p
        if self.n == len(self.J):
            self.J = np.concatenate([self.J, np.empty_like(self.J)])
        self.J[self.n] = p
        self.ks.append(j)
        self.n, self.maior = self.n + 1, j
        return j


def adicionar_barra(m: ModeloSAP, i: int, j: int, secao: str, numero: int | None = None) -> int:
    """Barra nova i–j; numero = o número que _proximo daria (quem cria muitas seguidas passa o contador e não varre
    o dicionário a cada uma — importar_linhas, 18/dez)."""
    if i == j or i not in m.juntas or j not in m.juntas:
        raise ValueError("barra precisa de dois nós diferentes e existentes")
    if secao not in m.secoes:
        raise ValueError(f"seção '{secao}' não definida")
    from nucleo.linha_tempo import agora
    f = numero if numero is not None and numero not in m.barras else _proximo(m.barras)
    m.barras[f] = dict(i=i, j=j, rel_i=(), rel_j=(), cardinal=10, secao=secao, t=agora(m))
    return f


def dividir_barra(m: ModeloSAP, f: int, partes: int) -> list[int]:
    """Divide a barra em partes iguais (cargas distribuídas são repartidas pelos trechos)."""
    b = m.barras[f]
    pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
    L = float(np.linalg.norm(pj - pi))
    nos = [b["i"]] + [adicionar_no(m, *(pi + (pj - pi) * k / partes)) for k in range(1, partes)] + [b["j"]]
    novas = [f] + [None] * (partes - 1)
    b["j"] = nos[1]
    rel_j, b["rel_j"] = b["rel_j"], ()
    for k in range(1, partes):
        novas[k] = adicionar_barra(m, nos[k], nos[k + 1], b["secao"])
        _herdar(m.barras[novas[k]], b)
    m.barras[novas[-1]]["rel_j"] = rel_j
    _offsets_partidos(m.barras[f], m.barras[novas[-1]])
    for p in m.padroes.values():
        p.deformacoes += [(n, e) for k, e in p.deformacoes if k == f for n in novas[1:]]
        p.curvaturas += [(n, a2, a3) for k, a2, a3 in p.curvaturas if k == f for n in novas[1:]]
        p.distorcoes += [(n, *c[1:]) for c in p.distorcoes if c[0] == f for n in novas[1:]]
        _partir_curvatura(p, f, [(n, k / partes, (k + 1) / partes) for k, n in enumerate(novas)])
        for c in [c for c in p.pontos + p.momentos if c.barra == f]:
            k = min(int(c.dist / (L / partes)), partes - 1)
            c.barra, c.dist = novas[k], c.dist - L * k / partes
        velhas = [c for c in p.barras if c.barra == f]
        p.barras = [c for c in p.barras if c.barra != f]
        for c in velhas:
            for a, bb, qa, qb in c.trechos:
                q = lambda s: qa + (qb - qa) * (s - a) / (bb - a) if bb > a else qa  # noqa: E731
                for k, fk in enumerate(novas):
                    s0, s1 = L * k / partes, L * (k + 1) / partes
                    lo, hi = max(a, s0), min(bb, s1)
                    if hi > lo + 1e-9:
                        p.barras.append(CargaBarra(fk, c.direcao, [(lo - s0, hi - s0, q(lo), q(hi))]))
    for g in m.grupos.values():
        if f in g:
            g.extend(novas[1:])
    return novas


def _herdar(nova: dict, b: dict):
    """Barra criada ao partir outra: mesmo ponto de inserção, ângulo de eixos locais e modificadores."""
    nova["cardinal"] = b["cardinal"]
    if b.get("jt_off"):
        nova["jt_off"] = b["jt_off"]
    if b.get("cabo"):                                   # pedaço de cabo continua cabo
        nova["cabo"] = True
    # t: o pedaço fica no mesmo ponto da linha do tempo; malha_cruz: AtFrames (erros-42)
    for k in ("ang", "giro", "mod", "malha_nos", "malha_div", "malha_cruz", "t"):
        if k in b:
            nova[k] = dict(b[k]) if k == "mod" else b[k]


def _offsets_partidos(primeira: dict, ultima: dict) -> None:
    """End offsets (erros-37) da barra partida: o de I fica na 1ª parte, o de J vai para a última."""
    off = primeira.pop("off", None)
    if off:
        if off[0] > 0:
            primeira["off"] = (off[0], 0.0, off[2])
        if off[1] > 0:
            ultima["off"] = (0.0, off[1], off[2])


def remover_barra(m: ModeloSAP, f: int):
    m.barras.pop(f)
    m.rotulos.get("barras", {}).pop(f, None)
    for p in m.padroes.values():
        p.barras = [c for c in p.barras if c.barra != f]
        p.pontos = [c for c in p.pontos if c.barra != f]
        p.momentos = [c for c in p.momentos if c.barra != f]
        p.deformacoes = [(k, e) for k, e in p.deformacoes if k != f]
        p.curvaturas = [c for c in p.curvaturas if c[0] != f]
        p.distorcoes = [c for c in p.distorcoes if c[0] != f]
        p.curvaturas_var = [c for c in p.curvaturas_var if c[0] != f]
    for g in m.grupos.values():
        if f in g:
            g.remove(f)


def remover_no(m: ModeloSAP, j: int, solto: bool = False):
    """Tira o nó e o que está ligado a ele. solto=True: quem chama já sabe que nenhuma barra, link ou área usa o nó
    (trelica3d.remover_barras) — não varre o modelo inteiro por nó (rodada 3 de tempo)."""
    if not solto:
        for f in [f for f, b in m.barras.items() if j in (b["i"], b["j"])]:
            remover_barra(m, f)
        for k in [k for k, lk in m.links.items() if j in (lk["i"], lk["j"])]:
            remover_link(m, k)
        for k in [k for k, a in m.areas.items() if j in a["nos"]]:
            remover_area(m, k, chapa=False)
    m.juntas.pop(j)
    m.rotulos.get("juntas", {}).pop(j, None)
    m.restricoes.pop(j, None)
    getattr(m, "atrito", {}).pop(j, None)
    getattr(m, "chumbadores", {}).pop(j, None)
    getattr(m, "sapatas", {}).pop(j, None)
    getattr(m, "molas_no", {}).pop(j, None)
    for c in (getattr(m, "constraints", None) or {}).values():       # erros-31
        if j in c["nos"]:
            c["nos"].remove(j)
    for p in m.padroes.values():
        p.nos = [(k, F) for k, F in p.nos if k != j]
        p.recalques = [(k, U) for k, U in p.recalques if k != j]


def partir_barra(m: ModeloSAP, f: int, no: int) -> int:
    """Parte a barra f no nó dado (que está sobre ela, a menos de uma tolerância): f vai até o nó e uma barra nova
    segue do nó ao fim. Rótula do fim, grupos e cargas acompanham. Devolve a barra nova."""
    b = m.barras[f]
    pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
    L = float(np.linalg.norm(pj - pi))
    s = float((m.juntas[no] - pi) @ ((pj - pi) / L))
    j_velho, rel_j = b["j"], b["rel_j"]
    b["j"], b["rel_j"] = no, ()
    nova = adicionar_barra(m, no, j_velho, b["secao"])
    m.barras[nova]["rel_j"] = rel_j
    _herdar(m.barras[nova], b)
    _offsets_partidos(b, m.barras[nova])
    for p in m.padroes.values():
        p.deformacoes += [(nova, e) for k, e in p.deformacoes if k == f]
        p.curvaturas += [(nova, a2, a3) for k, a2, a3 in p.curvaturas if k == f]
        p.distorcoes += [(nova, *c[1:]) for c in p.distorcoes if c[0] == f]
        _partir_curvatura(p, f, [(f, 0.0, s / L), (nova, s / L, 1.0)])
        for c in [c for c in p.pontos + p.momentos if c.barra == f and c.dist > s]:
            c.barra, c.dist = nova, c.dist - s
        velhas = [c for c in p.barras if c.barra == f]
        p.barras = [c for c in p.barras if c.barra != f]
        for c in velhas:
            for a, bb, qa, qb in c.trechos:
                q = lambda x: qa + (qb - qa) * (x - a) / (bb - a) if bb > a else qa  # noqa: E731
                if a < s:
                    p.barras.append(CargaBarra(f, c.direcao, [(a, min(bb, s), qa, q(min(bb, s)))]))
                if bb > s:
                    p.barras.append(CargaBarra(nova, c.direcao, [(max(a, s) - s, bb - s, q(max(a, s)), qb)]))
    for g in m.grupos.values():
        if f in g:
            g.append(nova)
    return nova


def importar_linhas(m: ModeloSAP, linhas, secao: str, tol: float = 1.0) -> list[int]:
    """Linhas (p1, p2) em mm → barras com a seção dada.
    - pontas a menos de tol mm viram o mesmo nó (desenhos do SOLIDWORKS raramente fecham no milímetro);
    - linha que recebe no vão a ponta de outra, ou passa por um nó existente, é dividida ali (ligação em T);
    - ponta nova que cai no vão de uma barra que JÁ estava no modelo parte essa barra (ex.: viga nova chegando na
      alma de uma viga existente importada de outro arquivo)."""
    if secao not in m.secoes:
        raise ValueError(f"seção '{secao}' não definida")
    antigas = set(m.barras)
    linhas = [[np.asarray(p, float) for p in ln] for ln in linhas]
    # ponta que cai a menos de tol do VÃO de outra linha (ou de barra existente) vai para o eixo dela: no SOLIDWORKS
    # a viga secundária costuma parar na face da principal, não no eixo. Filtros numpy (filtro_geo) acham os
    # candidatos; o teste exato de antes decide, na mesma ordem (16/dez: era O(n²) em Python)
    eixos = [(k, a, b) for k, (a, b) in enumerate(linhas)] + \
        [(-1, m.juntas[b["i"]], m.juntas[b["j"]]) for b in m.barras.values()]
    EA, EB = pontos(e[1] for e in eixos), pontos(e[2] for e in eixos)
    IE = IndiceEixos(EA, EB, tol)                   # grade: as mesmas retas de eixos_com_ponto, sem varrer todas
    J = pontos(m.juntas.values())
    for k, ln in enumerate(linhas):
        for e in (0, 1):
            p = ln[e]
            if any(np.linalg.norm(p - J[q]) <= tol for q in perto(J, p, tol)):
                continue
            for c in IE.com_ponto(p):
                kk, a, b = eixos[c]
                L = np.linalg.norm(b - a)
                if kk == k or L <= tol:
                    continue
                u = (b - a) / L
                s = float((p - a) @ u)
                if tol < s < L - tol and np.linalg.norm(cruz(p - a, u)) <= tol:
                    ln[e] = a + u * s
                    break
    pontos_ = [p for ln in linhas for p in ln] + list(m.juntas.values())
    P = pontos(pontos_)
    pares = {frozenset((b_["i"], b_["j"])) for b_ in m.barras.values()}
    novas = []
    nos = _NosNovos(m)
    prox = _proximo(m.barras)                        # só este laço cria barras: o contador = max + 1 de cada vez
    for a, b in linhas:
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        if L <= tol:
            continue
        u = (b - a) / L
        cortes = []
        for s in sorted(float((p - a) @ u) for p in (pontos_[q] for q in no_vao(P, a, u, L, tol))
                        if tol < (p - a) @ u < L - tol and np.linalg.norm(cruz(p - a, u)) <= tol):
            if not cortes or s - cortes[-1] > tol:
                cortes.append(s)
        ss = [0.0] + cortes + [L]
        for s0, s1 in zip(ss[:-1], ss[1:]):
            i, j = nos.no(*(a + u * s0), tol=tol), nos.no(*(a + u * s1), tol=tol)
            if i != j and frozenset((i, j)) not in pares:
                novas.append(adicionar_barra(m, i, j, secao, prox))
                prox = novas[-1] + 1
                pares.add(frozenset((i, j)))
    lst = None                                       # barras antigas e pontas: refeitas só quando uma é partida
    for no in {m.barras[f][k] for f in novas for k in ("i", "j")}:
        p = m.juntas[no]
        if lst is None:
            lst = [f for f in m.barras if f in antigas]
            PI = pontos(m.juntas[m.barras[f]["i"]] for f in lst)
            PJ = pontos(m.juntas[m.barras[f]["j"]] for f in lst)
            IA = IndiceEixos(PI, PJ, tol)
        if not lst:
            continue
        for c in IA.com_ponto(p):
            f = lst[c]
            b = m.barras[f]
            if no in (b["i"], b["j"]):
                continue
            pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
            L = float(np.linalg.norm(pj - pi))
            s = float((p - pi) @ ((pj - pi) / L))
            if tol < s < L - tol and np.linalg.norm(cruz(p - pi, (pj - pi) / L)) <= tol:
                antigas.add(partir_barra(m, f, no))
                lst = None
                break
    return novas


_NOMES_DIRECAO: dict = {}      # (x, y, z) → nome (ou None: sem nome) — tempo-58


def direcao_nome(v) -> str:
    """Nome do SAP2000 da direção (np.allclose com cada uma de DIRECOES). tempo-58: guardado por (x, y, z) — o
    allclose custava ~0,15 ms e cada carga de barra pedia o nome ao salvar e ao desenhar a árvore."""
    try:
        ch = tuple(float(x) for x in v)
    except (TypeError, ValueError):
        ch = None
    k = _NOMES_DIRECAO.get(ch, False) if ch is not None and len(ch) == 3 else False
    if k is False:
        k = next((n for n, d in DIRECOES.items() if np.allclose(d, v)), None)
        if ch is not None and len(ch) == 3 and len(_NOMES_DIRECAO) < 4096:
            _NOMES_DIRECAO[ch] = k
    if k is None:
        raise ValueError(f"direção {v} sem nome no SAP2000")
    return k


def _partir_curvatura(p, f: int, pedacos: list) -> None:
    from nucleo.sap.curvatura_linear import partir                   # curvatura linear (erros-47)
    partir(p, f, pedacos)
