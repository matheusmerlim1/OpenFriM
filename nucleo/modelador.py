"""Edição do modelo sem linha de comando: nós, barras, seções (catálogo AISC ou paramétricas), materiais, apoios,
rótulas, padrões de carga, cargas nodais e distribuídas, combinações e norma — e gravação em .$2k (texto do SAP2000),
que é o próprio formato de projeto da interface (o mesmo arquivo abre no SAP2000).

Unidades internas: N, mm (iguais às do leitor). A tela converte kN, kN/m e kN·m.
"""
from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

from .conversor_sap import DIRECOES, GDL, LINK_NULO, MODS, CargaBarra, CargaPonto, ModeloSAP, Padrao

FORMAS = {"I": "I/Wide Flange", "C": "Channel", "Pipe": "Pipe"}
REL_I = ("PI", "V2I", "V3I", "TI", "M2I", "M3I")
REL_J = ("PJ", "V2J", "V3J", "TJ", "M2J", "M3J")
APOIOS = {"Livre": (False,) * 6, "Engaste": (True,) * 6, "Rótula (fixo)": (True, True, True, False, False, False),
          "Garfo (U1 U2 U3 R1)": (True, True, True, True, False, False),
          "Rolete Z": (False, False, True, False, False, False)}
# pontos de inserção do SAP2000 (cardinal points) — como o "Localizar perfil" do Membro estrutural do SOLIDWORKS
INSERCAO = {"Centroide": 10, "Topo (meio)": 8, "Base (meio)": 2, "Base esquerda": 1, "Base direita": 3,
            "Meio esquerda": 4, "Centro da caixa": 5, "Meio direita": 6, "Topo esquerda": 7, "Topo direita": 9,
            "Centro de cisalhamento": 11}
NOME_INSERCAO = {v: k for k, v in INSERCAO.items()}
MATERIAIS_PADRAO = {
    "A36": dict(E=200000.0, nu=0.3, gama=7.849e-5, Fy=250.0, Fu=400.0),
    "A572Gr50": dict(E=200000.0, nu=0.3, gama=7.849e-5, Fy=345.0, Fu=450.0),
    "A992Fy50": dict(E=200000.0, nu=0.3, gama=7.849e-5, Fy=345.0, Fu=450.0),
    "A53GrB": dict(E=200000.0, nu=0.3, gama=7.849e-5, Fy=240.0, Fu=415.0),
    "A500GrB": dict(E=200000.0, nu=0.3, gama=7.849e-5, Fy=290.0, Fu=400.0),
}


@lru_cache(maxsize=1)
def catalogo_proprio() -> dict:
    arq = Path(__file__).parent / "dados" / "perfis_aisc.json"
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}


@lru_cache(maxsize=1)
def catalogo() -> dict:
    """Catálogo próprio (AISC, Gerdau, DIN, ArcelorMittal) + a biblioteca de perfis do SOLIDWORKS desta máquina,
    se foi importada (ferramentas/importar_perfis_sw.py; dados do SOLIDWORKS ficam só no computador)."""
    from .perfis_sw import carregar
    from .perfis_usuario import carregar as meus_perfis
    cat = dict(carregar())
    cat.update(catalogo_proprio())                   # nome igual: vale o catálogo próprio
    for nome, e in meus_perfis().items():            # Meus perfis (criados pelo usuário): não tapam os do catálogo
        cat.setdefault(nome, e)
    return cat


# ---------------------------------------------------------------- modelo novo e edição

def novo_modelo() -> ModeloSAP:
    m = ModeloSAP(juntas={}, restricoes={}, barras={}, secoes={}, materiais={}, padroes={}, combos={}, grupos={},
                  preferencias_aco={"Provision": "ASD", "AnalMethod": "Direct Analysis"})
    m.materiais["A36"] = dict(MATERIAIS_PADRAO["A36"])
    m.padroes["DEAD"] = Padrao("DEAD", 1.0)
    return m


def _proximo(d: dict) -> int:
    return max(d, default=0) + 1


def adicionar_no(m: ModeloSAP, x: float, y: float, z: float, tol: float = 0.5) -> int:
    """Nó novo (ou o existente na mesma posição, a menos de tol mm)."""
    p = np.array([x, y, z], float)
    for j, q in m.juntas.items():
        if np.linalg.norm(q - p) <= tol:
            return j
    j = _proximo(m.juntas)
    m.juntas[j] = p
    return j


def adicionar_barra(m: ModeloSAP, i: int, j: int, secao: str) -> int:
    if i == j or i not in m.juntas or j not in m.juntas:
        raise ValueError("barra precisa de dois nós diferentes e existentes")
    if secao not in m.secoes:
        raise ValueError(f"seção '{secao}' não definida")
    f = _proximo(m.barras)
    m.barras[f] = dict(i=i, j=j, rel_i=(), rel_j=(), cardinal=10, secao=secao)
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
    for p in m.padroes.values():
        p.deformacoes += [(n, e) for k, e in p.deformacoes if k == f for n in novas[1:]]
        for c in [c for c in p.pontos if c.barra == f]:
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
    for k in ("ang", "mod", "malha_nos"):
        if k in b:
            nova[k] = dict(b[k]) if k == "mod" else b[k]


def remover_barra(m: ModeloSAP, f: int):
    m.barras.pop(f)
    m.rotulos.get("barras", {}).pop(f, None)
    for p in m.padroes.values():
        p.barras = [c for c in p.barras if c.barra != f]
        p.pontos = [c for c in p.pontos if c.barra != f]
        p.deformacoes = [(k, e) for k, e in p.deformacoes if k != f]
    for g in m.grupos.values():
        if f in g:
            g.remove(f)


def remover_no(m: ModeloSAP, j: int):
    for f in [f for f, b in m.barras.items() if j in (b["i"], b["j"])]:
        remover_barra(m, f)
    for k in [k for k, lk in m.links.items() if j in (lk["i"], lk["j"])]:
        remover_link(m, k)
    for k in [k for k, a in m.areas.items() if j in a["nos"]]:
        remover_area(m, k)
    m.juntas.pop(j)
    m.rotulos.get("juntas", {}).pop(j, None)
    m.restricoes.pop(j, None)
    for p in m.padroes.values():
        p.nos = [(k, F) for k, F in p.nos if k != j]
        p.recalques = [(k, U) for k, U in p.recalques if k != j]


# ---------------------------------------------------------------- áreas (como as do SAP2000; nucleo/areas.py)

def definir_secao_area(m: ModeloSAP, nome: str, tipo: str = "carga", material: str = "", espessura: float = 0.0,
                       distribuicao: str = "Two way") -> str:
    """Seção de área: tipo em areas.TIPOS (carga, diafragma, corpo, membrana, placa, casca)."""
    from . import areas as AR
    s = AR.secao_area_padrao(tipo, material or (material_padrao(m) if tipo in AR.COM_RIGIDEZ else ""),
                             espessura, distribuicao)
    AR.validar_secao(nome, s, m.materiais)
    m.secoes_area[nome] = s
    return nome


def adicionar_area(m: ModeloSAP, nos, secao: str) -> int:
    """Área de 3 ou 4 nós (na ordem do contorno) com a seção de área dada."""
    from . import areas as AR
    nos = [int(j) for j in nos]
    if len(nos) not in (3, 4) or len(set(nos)) != len(nos):
        raise ValueError("área precisa de 3 ou 4 nós diferentes, na ordem do contorno")
    if any(j not in m.juntas for j in nos):
        raise ValueError("área com nó inexistente")
    if secao not in m.secoes_area:
        raise ValueError(f"seção de área '{secao}' não definida")
    AR.plano(np.array([m.juntas[j] for j in nos]))          # erro se não tiver superfície
    k = _proximo(m.areas)
    m.areas[k] = {"nos": nos, "secao": secao}
    return k


def remover_area(m: ModeloSAP, k: int):
    m.areas.pop(k, None)
    m.rotulos.get("areas", {}).pop(k, None)
    for p in m.padroes.values():
        p.areas = [c for c in getattr(p, "areas", []) if c.area != k]


def carga_area(m: ModeloSAP, padrao: str, area: int, direcao, q: float) -> None:
    """Carga uniforme q (N/mm²; 1 kN/m² = 0,001) na área; direcao = nome de areas.DIRECOES ou vetor global."""
    from . import areas as AR
    if area not in m.areas:
        raise ValueError(f"área {area} não existe")
    v = np.asarray(AR.DIRECOES[direcao] if isinstance(direcao, str) else direcao, float)
    v = v / np.linalg.norm(v)
    m.padroes[padrao].areas.append(AR.CargaArea(area, v, float(q)))


def paineis_fechados(m: ModeloSAP, barras=None, tol_plano: float = 1.0, normal=None) -> list[list[int]]:
    """Contornos fechados de 3 ou 4 barras (painéis de piso entre vigas, por ex.), planos e sem barra/nó por
    dentro — candidatos a área. barras = só entre essas (None = todas); normal = só painéis perpendiculares a ela
    (ex. (0, 0, 1) = pisos). Já cobertos por área ficam de fora."""
    fs = set(m.barras if barras is None else barras)
    viz: dict[int, set] = {}
    for f in fs:
        b = m.barras[f]
        viz.setdefault(b["i"], set()).add(b["j"])
        viz.setdefault(b["j"], set()).add(b["i"])
    existentes = {frozenset(a["nos"]) for a in m.areas.values()}
    achados, vistos = [], set()

    def plano_ok(ciclo):
        P = np.array([m.juntas[j] for j in ciclo])
        try:
            from . import areas as AR
            c, e1, e2, e3 = AR.plano(P)
        except ValueError:
            return False
        if np.max(np.abs((P - c) @ e3)) > tol_plano:
            return False
        if normal is not None and abs(e3 @ (np.asarray(normal, float) / np.linalg.norm(normal))) < 0.99:
            return False
        uv = (P - c) @ np.array([e1, e2]).T            # convexo e sem nó por dentro
        n = len(uv)

        def x2(a, b):
            return float(a[0] * b[1] - a[1] * b[0])
        sinais = {np.sign(x2(uv[(k + 1) % n] - uv[k], uv[(k + 2) % n] - uv[(k + 1) % n])) for k in range(n)}
        if len(sinais - {0}) > 1:
            return False
        for j, q in m.juntas.items():
            if j in ciclo or abs((q - c) @ e3) > tol_plano:
                continue
            w = (q - c) @ np.array([e1, e2]).T
            dentro = all(x2(uv[(k + 1) % n] - uv[k], w - uv[k]) * next(iter(sinais - {0})) > 1e-6
                         for k in range(n))
            if dentro:
                return False
        return True
    for a in sorted(viz):
        for b in sorted(viz[a]):
            for c in sorted(viz[b] - {a}):
                if a in viz[c]:                                     # triângulo a-b-c
                    ch = frozenset((a, b, c))
                    if ch not in vistos and ch not in existentes and plano_ok([a, b, c]):
                        vistos.add(ch)
                        achados.append([a, b, c])
                for d in sorted(viz[c] - {a, b}):
                    if a in viz[d] and b not in viz[d] and c not in viz[a]:   # quadrilátero sem diagonal
                        ch = frozenset((a, b, c, d))
                        if ch not in vistos and ch not in existentes and plano_ok([a, b, c, d]):
                            vistos.add(ch)
                            achados.append([a, b, c, d])
    return achados


# ---------------------------------------------------------------- links (ligam dois nós sem barra, como no SAP2000)

TIPOS_LINK = {"Rígido": [True] * 6,                                       # peça presa: transmite forças e momentos
              "Rotulado": [True, True, True, True, None, None]}           # transmite forças e torção; gira livre (R2, R3)
NOMES_PROP_LINK = {"Rígido": "LINK_RIGIDO", "Rotulado": "LINK_ROTULADO"}


def tipo_link(gdl) -> str:
    """Nome do tipo (Rígido / Rotulado) ou "Personalizado"."""
    g = [True if v is True else v for v in gdl]
    for nome, ref in TIPOS_LINK.items():
        if g == ref:
            return nome
    return "Personalizado"


def definir_prop_link(m: ModeloSAP, nome: str, gdl, tipo: str = "Linear") -> str:
    """Cria/altera a propriedade de link. gdl = 6 valores (U1 U2 U3 R1 R2 R3): True = fixo, número > 0 = rigidez
    (N/mm, N·mm/rad), None = livre."""
    nome = str(nome).strip()
    if not nome or any(c in nome for c in " \"'"):
        raise ValueError("nome da propriedade de link vazio ou com espaço/aspas")
    gdl = list(gdl)
    if len(gdl) != 6:
        raise ValueError("a propriedade de link precisa dos 6 graus de liberdade (U1 U2 U3 R1 R2 R3)")
    out = []
    for v in gdl:
        if v is True or v is None:
            out.append(v)
        elif v is False:
            out.append(None)
        else:
            k = float(v)
            if not k > 0:
                raise ValueError("rigidez de link tem de ser positiva")
            out.append(k)
    if not any(v is not None for v in out):
        raise ValueError("link sem nenhum grau de liberdade ligado não transmite nada")
    if tipo not in ("Linear", "Gap"):
        raise ValueError(f"tipo de link '{tipo}' não suportado")
    m.props_link[nome] = {**m.props_link.get(nome, {}), "tipo": tipo, "gdl": out}
    return nome


def prop_link_para(m: ModeloSAP, gdl) -> str:
    """Propriedade existente com esses GDL (Linear) ou uma nova (LINK_RIGIDO, LINK_ROTULADO, LINK1, LINK2…)."""
    g = [None if v is False else v for v in gdl]
    for nome, pr in m.props_link.items():
        if pr.get("tipo", "Linear") == "Linear" and list(pr["gdl"]) == g:
            return nome
    nome = NOMES_PROP_LINK.get(tipo_link(g))
    k = 1
    while nome is None or nome in m.props_link:
        nome, k = f"LINK{k}", k + 1
    return definir_prop_link(m, nome, g)


def adicionar_link(m: ModeloSAP, i: int, j: int, prop: str, ang: float = 0.0) -> int:
    """Link entre os nós i e j (podem estar no mesmo lugar). Devolve o nº; o par já ligado não ganha outro."""
    if i == j:
        raise ValueError("o link liga dois nós diferentes")
    if i not in m.juntas or j not in m.juntas:
        raise ValueError("nó do link não existe")
    if prop not in m.props_link:
        raise ValueError(f"propriedade de link '{prop}' não definida")
    for k, lk in m.links.items():
        if {lk["i"], lk["j"]} == {i, j}:
            lk["prop"], lk["ang"] = prop, float(ang)
            return k
    k = _proximo(m.links)
    m.links[k] = {"i": int(i), "j": int(j), "prop": prop, "ang": float(ang)}
    return k


def ligar_nos(m: ModeloSAP, nos, prop: str, modo: str = "pares") -> list[int]:
    """Links entre os nós escolhidos: "pares" = 1º–2º, 3º–4º…; "ao primeiro" = todos ao 1º nó (peça presa a um ponto)."""
    nos = list(dict.fromkeys(nos))
    if len(nos) < 2:
        raise ValueError("escolha pelo menos dois nós")
    if modo == "pares":
        if len(nos) % 2:
            raise ValueError("em pares: número par de nós (1º com 2º, 3º com 4º…)")
        pares = list(zip(nos[0::2], nos[1::2]))
    else:
        pares = [(nos[0], n) for n in nos[1:]]
    return [adicionar_link(m, a, b, prop) for a, b in pares]


def remover_link(m: ModeloSAP, k: int):
    m.links.pop(k, None)
    m.rotulos.get("links", {}).pop(k, None)


def nos_com_link(m: ModeloSAP) -> set:
    return {lk[c] for lk in m.links.values() for c in ("i", "j")}


def definir_apoio(m: ModeloSAP, j: int, restricao: tuple):
    if any(restricao):
        m.restricoes[j] = tuple(bool(x) for x in restricao)
    else:
        m.restricoes.pop(j, None)


def definir_rotulas(m: ModeloSAP, f: int, inicio: tuple = (), fim: tuple = ()):
    """inicio/fim com nomes do SAP2000: ("M2I", "M3I") / ("M2J", "M3J"), etc."""
    b = m.barras[f]
    b["rel_i"] = tuple(k for k in REL_I if k in inicio)
    b["rel_j"] = tuple(k for k in REL_J if k in fim)


def tipo_padrao(p) -> str:
    """DesignType do padrão no SAP2000; sem tipo informado: Dead se tem peso próprio, senão Other."""
    return getattr(p, "tipo", "") or ("Dead" if p.peso_proprio else "Other")


def carga_nodal(m: ModeloSAP, padrao: str, j: int, F) -> None:
    m.padroes[padrao].nos.append((j, np.asarray(F, float).reshape(6)))


def carga_distribuida(m: ModeloSAP, padrao: str, f: int, direcao: str, qa: float, qb: float | None = None,
                      a: float = 0.0, b: float | None = None) -> None:
    """q em N/mm (= kN/m) na direção global ("Gravity", "X", "Y", "Z"); a, b em mm a partir do nó I."""
    bb = m.barras[f]
    L = float(np.linalg.norm(m.juntas[bb["j"]] - m.juntas[bb["i"]]))
    b = L if b is None else b
    if -1.0 <= a < 0:              # arredondamento de planilha (até 1 mm) é cortado na ponta da barra
        a = 0.0
    if L < b <= L + 1.0:
        b = L
    if not 0 <= a < b <= L:
        raise ValueError(f"trecho da carga fora da barra {f} (a = {a:g}, b = {b:g}, L = {L:g} mm)")
    m.padroes[padrao].barras.append(CargaBarra(f, DIRECOES[direcao], [(a, b, qa, qa if qb is None else qb)]))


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
    for p in m.padroes.values():
        p.deformacoes += [(nova, e) for k, e in p.deformacoes if k == f]
        for c in [c for c in p.pontos if c.barra == f and c.dist > s]:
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
    # a viga secundária costuma parar na face da principal, não no eixo
    eixos = [(k, a, b) for k, (a, b) in enumerate(linhas)] +         [(-1, m.juntas[b["i"]], m.juntas[b["j"]]) for b in m.barras.values()]
    for k, ln in enumerate(linhas):
        for e in (0, 1):
            p = ln[e]
            if any(np.linalg.norm(p - q) <= tol for q in m.juntas.values()):
                continue
            for kk, a, b in eixos:
                L = np.linalg.norm(b - a)
                if kk == k or L <= tol:
                    continue
                u = (b - a) / L
                s = float((p - a) @ u)
                if tol < s < L - tol and np.linalg.norm(np.cross(p - a, u)) <= tol:
                    ln[e] = a + u * s
                    break
    pontos = [p for ln in linhas for p in ln] + list(m.juntas.values())
    novas = []
    for a, b in linhas:
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        if L <= tol:
            continue
        u = (b - a) / L
        cortes = []
        for s in sorted(float((p - a) @ u) for p in pontos
                        if tol < (p - a) @ u < L - tol and np.linalg.norm(np.cross(p - a, u)) <= tol):
            if not cortes or s - cortes[-1] > tol:
                cortes.append(s)
        ss = [0.0] + cortes + [L]
        for s0, s1 in zip(ss[:-1], ss[1:]):
            i, j = adicionar_no(m, *(a + u * s0), tol=tol), adicionar_no(m, *(a + u * s1), tol=tol)
            if i != j and not any({b_["i"], b_["j"]} == {i, j} for b_ in m.barras.values()):
                novas.append(adicionar_barra(m, i, j, secao))
    for no in {m.barras[f][k] for f in novas for k in ("i", "j")}:
        p = m.juntas[no]
        for f in [f for f in m.barras if f in antigas]:
            b = m.barras[f]
            if no in (b["i"], b["j"]):
                continue
            pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
            L = float(np.linalg.norm(pj - pi))
            s = float((p - pi) @ ((pj - pi) / L))
            if tol < s < L - tol and np.linalg.norm(np.cross(p - pi, (pj - pi) / L)) <= tol:
                antigas.add(partir_barra(m, f, no))
                break
    return novas


def direcao_nome(v) -> str:
    for k, d in DIRECOES.items():
        if np.allclose(d, v):
            return k
    raise ValueError(f"direção {v} sem nome no SAP2000")


# ---------------------------------------------------------------- seções

def _ret_props(rets):
    """rets = [(y0, y1, z0, z1)] (y = eixo 2 / altura, z = eixo 3 / largura) → A, yc, zc, I33 (em torno de z),
    I22 (em torno de y), Z33, Z22 (plásticos)."""
    A = sum((y1 - y0) * (z1 - z0) for y0, y1, z0, z1 in rets)
    yc = sum((y1 - y0) * (z1 - z0) * (y0 + y1) / 2 for y0, y1, z0, z1 in rets) / A
    zc = sum((y1 - y0) * (z1 - z0) * (z0 + z1) / 2 for y0, y1, z0, z1 in rets) / A
    I33 = sum((z1 - z0) * ((y1 - yc) ** 3 - (y0 - yc) ** 3) / 3 for y0, y1, z0, z1 in rets)
    I22 = sum((y1 - y0) * ((z1 - zc) ** 3 - (z0 - zc) ** 3) / 3 for y0, y1, z0, z1 in rets)

    def plastico(eixo):
        k = 0 if eixo == "y" else 2
        lim = (min(r[k] for r in rets), max(r[k + 1] for r in rets))

        def area_abaixo(c):
            return sum(max(0.0, min(r[k + 1], c) - r[k]) * (r[3 - k] - r[2 - k] if k == 0 else r[1] - r[0])
                       for r in rets)
        lo, hi = lim
        for _ in range(80):
            c = (lo + hi) / 2
            lo, hi = (c, hi) if area_abaixo(c) < A / 2 else (lo, c)
        c = (lo + hi) / 2
        Z = 0.0
        for r in rets:
            a0, a1 = r[k], r[k + 1]
            w = r[3] - r[2] if k == 0 else r[1] - r[0]
            for s0, s1 in ((a0, min(a1, c)), (max(a0, c), a1)):
                if s1 > s0:
                    Z += w * (s1 - s0) * abs((s0 + s1) / 2 - c)
        return Z
    return A, yc, zc, I33, I22, plastico("y"), plastico("z")


def secao_parametrica(nome: str, forma: str, material: str, d: float, bf: float = 0.0, tf: float = 0.0,
                      tw: float = 0.0) -> dict:
    """Propriedades de seção (campos do SAP2000) a partir das dimensões, sem raios de concordância.
    forma: "I" (d, bf, tf, tw), "C" (d, bf, tf, tw; abas para +3) ou "Pipe" (d = Ø externo, tw = parede)."""
    s = {"SectionName": nome, "Material": material, "Shape": FORMAS[forma], "t3": d}
    if forma == "Pipe":
        D, t = d, tw
        di = D - 2 * t
        if t <= 0 or di < 0:
            raise ValueError("tubo: parede inválida")
        A = math.pi / 4 * (D ** 2 - di ** 2)
        I = math.pi / 64 * (D ** 4 - di ** 4)
        s.update(t2=D, tw=t, Area=A, I33=I, I22=I, TorsConst=2 * I, AS2=A / 2, AS3=A / 2, S33=2 * I / D, S22=2 * I / D,
                 Z33=(D ** 3 - di ** 3) / 6, Z22=(D ** 3 - di ** 3) / 6, Cw=0.0)
        return s
    if min(d, bf, tf, tw) <= 0 or 2 * tf >= d or tw >= bf:
        raise ValueError("dimensões inválidas")
    h = d - 2 * tf
    if forma == "I":
        rets = [(d / 2 - tf, d / 2, -bf / 2, bf / 2), (-d / 2, -d / 2 + tf, -bf / 2, bf / 2),
                (-h / 2, h / 2, -tw / 2, tw / 2)]
    else:
        rets = [(d / 2 - tf, d / 2, 0, bf), (-d / 2, -d / 2 + tf, 0, bf), (-h / 2, h / 2, 0, tw)]
    A, _, zc, I33, I22, Z33, Z22 = _ret_props(rets)
    # torção e empenamento pelas fórmulas do SAP2000 (placas: Σ b·t³/3·(1 − 0,63 t/b); Cw do I só com as mesas) —
    # conferidas contra as seções W150X29.8, W410X38.8 e C150X75X6.5 do caso de validação (08/dez)
    J = 2 * bf * tf ** 3 / 3 * (1 - 0.63 * tf / bf) + h * tw ** 3 / 3 * (1 - 0.63 * tw / h)
    s.update(t2=bf, tf=tf, tw=tw, t2b=bf, tfb=tf, Area=A, I33=I33, I22=I22, TorsConst=J, AS2=d * tw,
             AS3=5 / 3 * bf * tf, S33Top=2 * I33 / d, S33Bot=2 * I33 / d, Z33=Z33, Z22=Z22)
    if forma == "I":
        s.update(S22Left=2 * I22 / bf, S22Right=2 * I22 / bf, Cw=tf * bf ** 3 * (d - tf) ** 2 / 24)
    else:
        bp, hp = bf - tw / 2, d - tf
        s.update(S22Left=I22 / zc, S22Right=I22 / (bf - zc),
                 Cw=tf * bp ** 3 * hp ** 2 / 12 * (3 * bp * tf + 2 * hp * tw) / (6 * bp * tf + hp * tw))
    return s


def material_padrao(m) -> str:
    return "A36" if "A36" in m.materiais else next(iter(m.materiais), "A36")


def garantir_material(m, material: str, props: dict | None = None) -> str:
    """Põe o material no modelo se ainda não existir: props dados (diálogo Material), lista padrão (A36,
    A572Gr50…) ou a biblioteca (nucleo.materiais)."""
    if material not in m.materiais:
        if props is None and material in MATERIAIS_PADRAO:
            props = dict(MATERIAIS_PADRAO[material])
        if props is None:
            from .materiais import procurar
            mt = procurar(material)
            if mt is not None and mt.estrutural:
                props = mt.props()
        if props is None:
            raise ValueError(f"material '{material}' não existe no modelo nem na biblioteca")
        m.materiais[material] = dict(props)
    return material


def perfil_base(m, secao: str) -> str:
    """Perfil de uma seção (W250X32.7-A572Gr50 → W250X32.7), também depois de reabrir o .$2k (sufixo = material)."""
    sec = m.secoes.get(secao) or {}
    if "Perfil" in sec:
        return sec["Perfil"]
    mat = sec.get("Material", "")
    if mat and secao.endswith("-" + mat) and secao[:-len(mat) - 1]:
        return secao[:-len(mat) - 1]
    return secao


def aplicar_material(m, barras, material: str, props: dict | None = None) -> dict:
    """Troca o material das barras (Editar material do SW): cada barra vai para a seção "perfil + material".
    Devolve {barra: seção nova}."""
    garantir_material(m, material, props)
    out = {}
    for f in barras:
        b = m.barras[f]
        nova = secao_para(m, perfil_base(m, b["secao"]), material)
        b["secao"] = nova
        out[f] = nova
    return out


def secao_para(m, perfil: str, material: str | None = None) -> str:
    """Nome da seção do perfil no material pedido (cria se preciso). Seção é perfil + material (como no SAP2000):
    o mesmo perfil em outro material vira a seção "<perfil>-<material>". material None = a do modelo/A36."""
    if material is None:
        if perfil in m.secoes:
            return perfil
        material = material_padrao(m)
    garantir_material(m, material)
    base = m.secoes.get(perfil)
    if base is not None and base.get("Material") == material:
        return perfil
    if base is None and perfil not in catalogo():
        raise ValueError(f"perfil '{perfil}' não existe no modelo nem no catálogo")
    nome = perfil if base is None else f"{perfil}-{material}"
    if nome not in m.secoes:
        if perfil in catalogo():
            m.secoes[nome] = secao_catalogo(perfil, material)
            m.secoes[nome]["SectionName"] = nome
        else:
            m.secoes[nome] = dict(base, SectionName=nome, Material=material)
        if nome != perfil:
            m.secoes[nome]["Perfil"] = perfil
    elif m.secoes[nome].get("Material") != material:
        raise ValueError(f"já existe a seção '{nome}' com outro material")
    return nome


def secao_catalogo(perfil: str, material: str) -> dict:
    """Seção com as propriedades tabeladas (com raios de concordância; SOLIDWORKS: calculadas pelo contorno)."""
    return secao_de_entrada(catalogo()[perfil], perfil, material)


def secao_de_entrada(p: dict, perfil: str, material: str) -> dict:
    """Seção do SAP2000 a partir de uma entrada no formato do catálogo (catálogo, SOLIDWORKS ou perfil editado)."""
    if "secao" in p:                                 # perfil do SOLIDWORKS de outra forma (caixão, cantoneira, tê…)
        s = {"SectionName": perfil, "Material": material, **p["secao"]}
        if p.get("Editado"):
            s["Editado"] = dict(p["Editado"])
        return s
    s = {"SectionName": perfil, "Material": material, "Shape": FORMAS[p["forma"]]}
    if p["forma"] == "Pipe":
        s.update(t3=p["D"], t2=p["D"], tw=p["t"], Area=p["A"], I33=p["I"], I22=p["I"], TorsConst=p["J"],
                 AS2=p["A"] / 2, AS3=p["A"] / 2, S33=p["S"], S22=p["S"], Z33=p["Z"], Z22=p["Z"], Cw=0.0)
        if p.get("Editado"):
            s["Editado"] = dict(p["Editado"])
        return s
    s.update(t3=p["d"], t2=p["bf"], tf=p["tf"], tw=p["tw"], t2b=p["bf"], tfb=p["tf"], Area=p["A"], I33=p["Ix"],
             I22=p["Iy"], TorsConst=p["J"], AS2=p["d"] * p["tw"], AS3=5 / 3 * p["bf"] * p["tf"], S33Top=p["Sx"],
             S33Bot=p["Sx"], Z33=p["Zx"], Z22=p["Zy"], Cw=p["Cw"])
    if p["forma"] == "C":
        s.update(S22Left=p["Iy"] / p["x"], S22Right=p["Iy"] / (p["bf"] - p["x"]))
    else:
        s.update(S22Left=p["Sy"], S22Right=p["Sy"])
    if p.get("Editado"):                             # Meus perfis: forma e dimensões para reabrir a edição
        s["Editado"] = dict(p["Editado"])
    return s


# ---------------------------------------------------------------- validação

def validar(m: ModeloSAP) -> list[str]:
    """Erros que impedem a análise (lista vazia = pode rodar)."""
    err = []
    if not m.barras and not any((m.secoes_area.get(a["secao"]) or {}).get("tipo") in ("membrana", "placa", "casca")
                                for a in m.areas.values()):
        err.append("modelo sem barras")
    if not m.restricoes:
        err.append("nenhum apoio definido")
    for f, b in m.barras.items():
        if b.get("secao") not in m.secoes:
            err.append(f"barra {f}: seção '{b.get('secao')}' não definida")
        if b["i"] not in m.juntas or b["j"] not in m.juntas:
            err.append(f"barra {f}: nó inexistente")
        elif np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]) < 1e-6:
            err.append(f"barra {f}: comprimento nulo")
    for nm, s in m.secoes.items():
        if s.get("Material") not in m.materiais:
            err.append(f"seção {nm}: material '{s.get('Material')}' não definido")
    em_uso = {m.secoes[b["secao"]].get("Material") for b in m.barras.values() if b.get("secao") in m.secoes}
    for nm in sorted(em_uso & set(m.materiais)):      # materiais não usados (concreto, cabo…) não importam
        if "Fy" not in m.materiais[nm]:
            err.append(f"material {nm}: sem Fy")
    usados = set(m.barras)
    ligados = {b[k] for b in m.barras.values() for k in ("i", "j")} | nos_com_link(m)
    ligados |= {j for a in m.areas.values() for j in a["nos"]
                if (m.secoes_area.get(a["secao"]) or {}).get("tipo") in ("membrana", "placa", "casca")}
    for j in m.restricoes:
        if j not in ligados:
            err.append(f"apoio no nó {j}, que não tem barra")
    for k, lk in m.links.items():
        if lk["i"] not in m.juntas or lk["j"] not in m.juntas:
            err.append(f"link {m.nome_link(k)}: nó inexistente")
        if lk.get("prop") not in m.props_link:
            err.append(f"link {m.nome_link(k)}: propriedade '{lk.get('prop')}' não definida")
    for p in m.padroes.values():
        for j, _ in p.nos:
            if j not in m.juntas:
                err.append(f"padrão {p.nome}: carga no nó inexistente {j}")
        for c in list(p.barras) + list(p.pontos):
            if c.barra not in usados:
                err.append(f"padrão {p.nome}: carga na barra inexistente {c.barra}")
        for c in getattr(p, "areas", []):
            if c.area not in m.areas:
                err.append(f"padrão {p.nome}: carga na área inexistente {c.area}")
    from . import areas as AR
    for nm, s in m.secoes_area.items():
        try:
            AR.validar_secao(nm, s, m.materiais)
        except ValueError as e:
            err.append(str(e))
    for k, a in m.areas.items():
        if a.get("secao") not in m.secoes_area:
            err.append(f"área {k}: seção de área '{a.get('secao')}' não definida")
        if any(j not in m.juntas for j in a["nos"]):
            err.append(f"área {k}: nó inexistente")
    for c, d in m.combos.items():
        for caso, _ in d["casos"]:
            if caso not in m.padroes and caso not in m.combos and caso not in m.casos:
                err.append(f"combinação {c}: caso '{caso}' não existe")
    if not m.padroes:
        err.append("nenhum padrão de carga")
    return err


# ---------------------------------------------------------------- gravação .$2k

GEOMETRIA = ("Editado", "Contorno")                  # geometria do perfil só do programa (tabela própria, JSON)


def _v(x) -> str:
    if isinstance(x, (dict, list, tuple)):         # JSON compacto (sem espaço: o leitor separa campos por espaço)
        import json
        return json.dumps(x, separators=(",", ":"), ensure_ascii=True)
    if isinstance(x, bool):
        return "Yes" if x else "No"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        return f"{float(x):.10g}"
    s = str(x)
    return f'"{s}"' if (" " in s or not s) else s


def _linha(**kw) -> str:
    return "   " + "   ".join(f"{k}={_v(v)}" for k, v in kw.items())


@lru_cache(maxsize=1)
def biblioteca_sap() -> dict:
    """Perfis da biblioteca AISC16M do SAP2000 instalado: nome → arquivo (vazio se o SAP2000 não estiver aqui)."""
    from .sap_api import pasta_sap
    d = pasta_sap()
    if not d:
        return {}
    arq = Path(d) / "Property Libraries" / "Sections" / "AISC16M.xml"
    if not arq.exists():
        return {}
    import re
    return {n: str(arq) for n in re.findall(r"<LABEL>([^<]+)</LABEL>", arq.read_text(encoding="utf-8", errors="replace"))}


def secao_para_sap(nm: str, s: dict) -> dict:
    """Linha da seção como o SAP2000 deve recebê-la. O SAP2000 RECALCULA as propriedades de I/U/tubo pelas dimensões
    (sem raio de concordância), então: perfil AISC da biblioteca → FromFile (propriedades da AISC16M); demais
    perfis de catálogo → dimensões + modificadores de propriedade (AMod, I2Mod, I3Mod, JMod, WMod) que levam a
    análise do SAP2000 às propriedades tabeladas."""
    s = dict(s)
    for k in GEOMETRIA:                              # geometria do perfil (editado / lido do SOLIDWORKS): só do
        s.pop(k, None)                               # programa (vista 3D, edição, encaixe)
    base = s.pop("Perfil", nm)                       # W250X32.7-A572Gr50 → perfil W250X32.7 (não vai para o arquivo)
    if _sim_txt(s.get("FromFile")):
        return s
    cat = catalogo().get(base)
    if cat and str(cat.get("familia", "")).endswith("(AISC)"):
        lib = biblioteca_sap()
        if base in lib or not lib:
            s.update(FromFile=True, SectInFile=base, FileName=lib.get(base, "AISC16M.xml"))
            return s
    forma = {v: k for k, v in FORMAS.items()}.get(s.get("Shape"))
    if forma is None or not s.get("t3"):
        return s
    try:
        par = secao_parametrica(nm, forma, s["Material"], s["t3"], s.get("t2", 0.0), s.get("tf", 0.0), s.get("tw", 0.0))
    except ValueError:
        return s
    pares = {"AMod": "Area", "I3Mod": "I33", "I2Mod": "I22", "JMod": "TorsConst", "WMod": "Area"}
    for mod, prop in pares.items():
        if par.get(prop) and s.get(prop):
            r = float(s.get(mod, 1.0) or 1.0) * s[prop] / par[prop]
            if abs(r - 1) > 1e-6:
                s[mod] = r
    if "AMod" in s:
        s["MMod"] = s["AMod"]
    for k in ("Area", "I33", "I22", "TorsConst", "AS2", "AS3", "S33Top", "S33Bot", "S22Left", "S22Right", "Z33", "Z22",
              "Cw", "S33", "S22"):
        if k in par:
            s[k] = par[k]
    return s


def _sim_txt(v) -> bool:
    return v is True or str(v).strip().lower() == "yes"


def escrever_s2k(m: ModeloSAP, caminho: str | Path) -> Path:
    """Grava o modelo no formato de texto do SAP2000 (N, mm) — abre no SAP2000 (File › Import ou Open) com perfis,
    padrões, casos, cargas e combinações; ler_sap() do arquivo devolve o mesmo modelo. Nós e barras voltam com o nome
    original do SAP2000; as propriedades exatas das seções ficam também na tabela própria OPENSEES INTERFACE - SECOES."""
    T: list[tuple[str, list[str]]] = []
    J, F = m.nome_junta, m.nome_barra

    def tab(nome, linhas):
        if linhas:
            T.append((nome, linhas))

    tab("PROGRAM CONTROL", [_linha(ProgramName="SAP2000", Version="24.0.0", CurrUnits="N, mm, C",
                                   SteelCode="AISC 360-16")])
    tab("JOINT COORDINATES", [_linha(Joint=J(j), CoordSys="GLOBAL", CoordType="Cartesian", XorR=p[0], Y=p[1], Z=p[2],
                                     SpecialJt=True) for j, p in sorted(m.juntas.items())])
    tab("JOINT RESTRAINT ASSIGNMENTS", [_linha(Joint=J(j), **dict(zip(("U1", "U2", "U3", "R1", "R2", "R3"), r)))
                                        for j, r in sorted(m.restricoes.items()) if any(r)])
    tab("MATERIAL PROPERTIES 01 - GENERAL", [_linha(Material=k, Type="Steel" if "Fy" in d else "Other",
                                                    SymType="Isotropic") for k, d in m.materiais.items()])
    tab("MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES",
        [_linha(Material=k, UnitWeight=d.get("gama", 0.0), UnitMass=d.get("massa", d.get("gama", 0.0) / 9806.65), E1=d["E"],
                G12=d["E"] / (2 * (1 + d["nu"])), U12=d["nu"], A1=1.17e-5) for k, d in m.materiais.items()])
    tab("MATERIAL PROPERTIES 03A - STEEL DATA",
        [_linha(Material=k, Fy=d["Fy"], Fu=d["Fu"], EffFy=1.1 * d["Fy"], EffFu=1.1 * d["Fu"])
         for k, d in m.materiais.items() if "Fy" in d])
    tab("FRAME SECTION PROPERTIES 01 - GENERAL", [_linha(**secao_para_sap(nm, s)) for nm, s in m.secoes.items()])
    tab("CONNECTIVITY - FRAME", [_linha(Frame=F(f), JointI=J(b["i"]), JointJ=J(b["j"]), IsCurved=False)
                                 for f, b in sorted(m.barras.items())])
    tab("FRAME SECTION ASSIGNMENTS", [_linha(Frame=F(f), AutoSelect="N.A.", AnalSect=b["secao"], MatProp="Default")
                                      for f, b in sorted(m.barras.items())])
    tab("FRAME RELEASE ASSIGNMENTS 1 - GENERAL",
        [_linha(Frame=F(f), **{k: k in b["rel_i"] for k in REL_I}, **{k: k in b["rel_j"] for k in REL_J})
         for f, b in sorted(m.barras.items()) if b["rel_i"] or b["rel_j"]])
    def _jt(b):
        o = b.get("jt_off")
        if not o:
            return {}
        return dict(CoordSys=o["sis"], **{f"JtOffset{k}I": v for k, v in zip("XYZ", o["i"])},
                    **{f"JtOffset{k}J": v for k, v in zip("XYZ", o["j"])})
    tab("FRAME INSERTION POINT ASSIGNMENTS",
        [_linha(Frame=F(f), CardinalPt=b["cardinal"], **_jt(b), Mirror2=False, Mirror3=False, StiffTransform=True,
                Transform=True) for f, b in sorted(m.barras.items()) if b.get("cardinal", 10) != 10 or b.get("jt_off")])
    tab("FRAME LOCAL AXES ASSIGNMENTS 1 - TYPICAL",
        [_linha(Frame=F(f), Angle=float(b["ang"]), AdvanceAxes=False) for f, b in sorted(m.barras.items())
         if b.get("ang")])
    tab("FRAME AUTO MESH ASSIGNMENTS",
        [_linha(Frame=F(f), AutoMesh=b.get("malha_nos", True), AtJoints=b.get("malha_nos", True), AtFrames=False,
                NumSegments=0, MaxLength=0, MaxDegrees=0) for f, b in sorted(m.barras.items())])
    tab("FRAME PROPERTY MODIFIERS",
        [_linha(Frame=F(f), **{k: b["mod"].get(k, 1.0) for k in MODS}) for f, b in sorted(m.barras.items())
         if b.get("mod")])
    for nome, linhas in tabelas_link(m):
        tab(nome, linhas)
    tab("GROUPS 1 - DEFINITIONS", [_linha(GroupName=g, Selection=True) for g in m.grupos])
    tab("GROUPS 2 - ASSIGNMENTS", [_linha(GroupName=g, ObjectType="Frame", ObjectLabel=F(f))
                                   for g, fs in m.grupos.items() for f in fs if f in m.barras])
    tab("LOAD PATTERN DEFINITIONS", [_linha(LoadPat=p.nome, DesignType=tipo_padrao(p),
                                            SelfWtMult=p.peso_proprio) for p in m.padroes.values()])
    casos = {c: d for c, d in m.casos.items() if d.get("cargas")}
    for p in m.padroes.values():                     # todo padrão tem o seu caso linear (como o SAP2000 cria)
        if p.nome not in m.casos:
            casos[p.nome] = {"tipo": "LinStatic", "cargas": [(p.nome, 1.0)]}
    tipo_caso = {}
    for c, d in casos.items():
        t = d.get("tipo") or "LinStatic"
        tipo_caso[c] = t if t in ("LinStatic", "NonStatic") else "LinStatic"
    tab("LOAD CASE DEFINITIONS", [_linha(Case=c, Type=tipo_caso[c], InitialCond="Zero", DesTypeOpt="Prog Det",
                                         DesignType="Dead" if any(m.padroes[p].peso_proprio for p, _ in d["cargas"]
                                                                  if p in m.padroes) else "Other", RunCase=True)
                                  for c, d in casos.items()])
    from .conversor_sap import ACEL
    tab("CASE - STATIC 1 - LOAD ASSIGNMENTS",
        [_linha(Case=c, LoadType="Accel", LoadName="Accel " + p[len(ACEL):], TransAccSF=fc) if p.startswith(ACEL) else
         _linha(Case=c, LoadType="Load pattern", LoadName=p, LoadSF=fc) for c, d in casos.items() for p, fc in d["cargas"]])
    ms = getattr(m, "massa", None) or {"elementos": True, "cargas": []}
    regs = [dict(LoadPat=p, Multiplier=k) for p, k in ms["cargas"] if p in m.padroes] or [{}]
    tab("MASS SOURCE", [_linha(MassSource="MSSSRC1", **({"Elements": ms["elementos"], "Masses": False,
                                                         "Loads": bool(ms["cargas"]), "IsDefault": True} if k == 0 else {}),
                               **r) for k, r in enumerate(regs)])
    tab("JOINT LOADS - FORCE", [_linha(Joint=J(j), LoadPat=p.nome, CoordSys="GLOBAL",
                                       **dict(zip(("F1", "F2", "F3", "M1", "M2", "M3"), map(float, F_))))
                                for p in m.padroes.values() for j, F_ in p.nos])
    dist, pont = [], []
    for p in m.padroes.values():
        for c in p.barras:
            b = m.barras[c.barra]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            for nome_d, fat in _componentes(c.direcao):
                for a, bb, qa, qb in c.trechos:
                    dist.append(_linha(Frame=F(c.barra), LoadPat=p.nome, CoordSys="GLOBAL", Type="Force", Dir=nome_d,
                                       DistType="AbsDist", RelDistA=a / L, RelDistB=bb / L, AbsDistA=float(a),
                                       AbsDistB=float(bb), FOverLA=float(qa) * fat, FOverLB=float(qb) * fat))
        for c in p.pontos:
            b = m.barras[c.barra]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            for nome_d, fat in _componentes(c.direcao):
                pont.append(_linha(Frame=F(c.barra), LoadPat=p.nome, CoordSys="GLOBAL", Type="Force", Dir=nome_d,
                                   DistType="AbsDist", RelDist=c.dist / L, AbsDist=float(c.dist), Force=c.P * fat))
    tab("FRAME LOADS - DISTRIBUTED", dist)
    tab("FRAME LOADS - POINT", pont)
    tab("JOINT LOADS - GROUND DISPLACEMENT",
        [_linha(Joint=J(j), LoadPat=p.nome, CoordSys="GLOBAL", **dict(zip(("U1", "U2", "U3", "R1", "R2", "R3"),
                                                                       map(float, U))))
         for p in m.padroes.values() for j, U in p.recalques])
    tab("FRAME LOADS - STRAIN", [_linha(Frame=F(f), LoadPat=p.nome, Component="Strain11", Strain=float(e), JtPattern="None")
                                 for p in m.padroes.values() for f, e in p.deformacoes])
    comb = []
    for c, d in m.combos.items():
        for k, (caso, fc) in enumerate(d["casos"]):
            extra = {"ComboType": d.get("tipo") or "Linear Add", "AutoDesign": False} if k == 0 else {}
            if k == 0 and d.get("aco"):
                extra["SteelDesign"] = d["aco"]
            tipo = "Response Combo" if caso in m.combos else \
                ("Nonlinear Static" if tipo_caso.get(caso) == "NonStatic" else "Linear Static")
            comb.append(_linha(ComboName=c, **extra, CaseType=tipo, CaseName=caso, ScaleFactor=fc))
    tab("COMBINATION DEFINITIONS", comb)
    tab("PREFERENCES - STEEL DESIGN - AISC 360-16", [_linha(**m.preferencias_aco)] if m.preferencias_aco else [])
    from .esboco import tabelas_s2k
    for nome, linhas in tabelas_s2k(m):
        if linhas:
            tab(nome, [_linha(**d) for d in linhas])
    if getattr(m, "verificacao", None):
        tab("OPENSEES INTERFACE - VERIFICACAO", [_linha(**{k: v for k, v in m.verificacao.items() if v != ""})])
    from .cores_modelo import TABELA as _T_CORES, linhas_s2k as _cores_s2k
    if _cores_s2k(m):
        tab(_T_CORES, [_linha(**d) for d in _cores_s2k(m)])
    tab("OPENSEES INTERFACE - SECOES", [_linha(**s) for s in m.secoes.values()
                                         if secao_para_sap(s["SectionName"], s) != s])
    for nome, linhas in tabelas_area(m):
        tab(nome, linhas)

    caminho = Path(caminho)
    txt = [f"File {caminho.name} gravado pelo opensees-interface (N, mm)", ""]
    for nome, linhas in T:
        txt += [f'TABLE:  "{nome}"', *linhas, ""]
    txt.append("END TABLE DATA")
    caminho.write_text("\n".join(txt) + "\n", encoding="utf-8")
    m.arquivo = str(caminho)
    return caminho


def _dir_area(v) -> list[tuple[str, float]]:
    """Vetor unitário → [(Dir do SAP2000, fator)]: −Z = Gravity; senão componentes X, Y, Z."""
    v = np.asarray(v, float)
    if np.allclose(v, [0, 0, -1]):
        return [("Gravity", 1.0)]
    return [(e, float(c)) for e, c in zip("XYZ", v) if abs(c) > 1e-12]


def tabelas_area(m: ModeloSAP) -> list[tuple[str, list[str]]]:
    """Áreas no formato do SAP2000 (N, mm): conectividade, seções de casca (Shell/Membrane/Plate), atribuição
    (None nas de carga/diafragma/corpo), cargas (Uniform to Frame nas None, Uniform nas cascas), diafragma e corpo
    como constraints dos nós; o tipo de cada seção na tabela própria OPENSEES INTERFACE - SECOES DE AREA."""
    from . import areas as AR
    if not m.areas and not m.secoes_area:
        return []
    A = lambda k: str(m.rotulos.get("areas", {}).get(k, k))     # noqa: E731
    J = m.nome_junta
    T = [("CONNECTIVITY - AREA", [_linha(Area=A(k), NumJoints=len(a["nos"]),
                                        **{f"Joint{i + 1}": J(j) for i, j in enumerate(a["nos"])})
                                  for k, a in sorted(m.areas.items())])]
    T.append(("AREA SECTION PROPERTIES", [_linha(Section=nm, Material=s["Material"], MatAngle=0, AreaType="Shell",
                                                 Type=AR.SAP_TIPO[s["tipo"]], DrillDOF="Yes",
                                                 Thickness=s["espessura"], BendThick=s["espessura"])
                                          for nm, s in m.secoes_area.items() if s["tipo"] in AR.COM_RIGIDEZ]))
    T.append(("AREA SECTION ASSIGNMENTS", [_linha(Area=A(k), Section=a["secao"] if (m.secoes_area.get(a["secao"]) or {})
                                                  .get("tipo") in AR.COM_RIGIDEZ else "None", MatProp="Default")
                                           for k, a in sorted(m.areas.items())]))
    frame, unif = [], []
    for p in m.padroes.values():
        for c in getattr(p, "areas", []):
            a = m.areas.get(c.area)
            if a is None:
                continue
            s = m.secoes_area.get(a["secao"]) or {}
            for d, f in _dir_area(c.direcao):
                if s.get("tipo") in AR.COM_RIGIDEZ:
                    unif.append(_linha(Area=A(c.area), LoadPat=p.nome, CoordSys="GLOBAL", Dir=d, UnifLoad=c.q * f))
                else:
                    frame.append(_linha(Area=A(c.area), LoadPat=p.nome, CoordSys="GLOBAL", Dir=d, UnifLoad=c.q * f,
                                        DistType=s.get("distribuicao", "Two way")))
    T.append(("AREA LOADS - UNIFORM TO FRAME", frame))
    T.append(("AREA LOADS - UNIFORM", unif))
    diaf, corpo, atrib = [], [], []
    for k, a in sorted(m.areas.items()):
        tipo = (m.secoes_area.get(a["secao"]) or {}).get("tipo")
        if tipo not in AR.RESTRICAO:
            continue
        nome = f"{'DIAPH' if tipo == 'diafragma' else 'BODY'}{A(k)}"
        if tipo == "diafragma":
            diaf.append(_linha(Name=nome, CoordSys="GLOBAL", Axis="Auto", MultiLevel="No"))
        else:
            corpo.append(_linha(Name=nome, CoordSys="GLOBAL", **{g: "Yes" for g in ("UX", "UY", "UZ", "RX", "RY", "RZ")}))
        atrib += [_linha(Joint=J(j), Constraint=nome, Type="Diaphragm" if tipo == "diafragma" else "Body")
                  for j in a["nos"]]
    T.append(("CONSTRAINT DEFINITIONS - DIAPHRAGM", diaf))
    T.append(("CONSTRAINT DEFINITIONS - BODY", corpo))
    T.append(("JOINT CONSTRAINT ASSIGNMENTS", atrib))
    T.append(("OPENSEES INTERFACE - SECOES DE AREA", [_linha(Secao=nm, Tipo=s["tipo"], Material=s.get("Material") or "-",
                                                             Espessura=s.get("espessura", 0.0),
                                                             Distribuicao=s.get("distribuicao", "Two way"))
                                                      for nm, s in m.secoes_area.items()]))
    T.append(("OPENSEES INTERFACE - AREAS", [_linha(Area=A(k), Secao=a["secao"]) for k, a in sorted(m.areas.items())]
              + [_linha(Area="_malha", Secao=str(m.malha_area))]))
    return [(n, ls) for n, ls in T if ls]


def tabelas_link(m: ModeloSAP) -> list[tuple[str, list[str]]]:
    """Tabelas do SAP2000 dos links (N, mm): conectividade, propriedades (01 GENERAL, 02 LINEAR, 05 GAP), atribuição
    e eixos locais."""
    if not m.links:
        return []
    L, J = m.nome_link, m.nome_junta
    usadas = [p for p in m.props_link if any(lk["prop"] == p for lk in m.links.values())]
    lin, gap = [], []
    for p in usadas:
        pr = m.props_link[p]
        for k, v in enumerate(pr["gdl"]):
            if v is None:
                continue                                   # GDL inativo (livre): sem linha, como no SAP2000
            kk = 0.0 if v is True else float(v)
            rig = {"TransKE": kk, "TransCE": 0.0} if k < 3 else {"RotKE": kk, "RotCE": 0.0}
            if pr.get("tipo") == "Gap" and v is not True:
                gap.append(_linha(Link=p, DOF=GDL[k], Fixed=False, NonLinear=True, TransKE=kk, TransCE=0.0, TransK=kk,
                                  TransOpen=float((pr.get("abertura") or [0.0] * 6)[k])))
            else:
                lin.append(_linha(Link=p, DOF=GDL[k], Fixed=v is True, **({} if v is True else rig)))
    return [
        ("CONNECTIVITY - LINK", [_linha(Link=L(k), JointI=J(lk["i"]), JointJ=J(lk["j"]))
                                 for k, lk in sorted(m.links.items())]),
        ("LINK PROPERTY DEFINITIONS 01 - GENERAL",
         [_linha(Link=p, LinkType=m.props_link[p].get("tipo", "Linear"), Mass=0.0, Weight=0.0, RotInert1=0.0,
                 RotInert2=0.0, RotInert3=0.0, DefLength=1.0, DefArea=1.0) for p in usadas]),
        ("LINK PROPERTY DEFINITIONS 02 - LINEAR", lin),
        ("LINK PROPERTY DEFINITIONS 05 - GAP", gap),
        ("LINK PROPERTY ASSIGNMENTS", [_linha(Link=L(k), LinkProp=lk["prop"], LinkFDProp="None")
                                       for k, lk in sorted(m.links.items())]),
        ("LINK LOCAL AXES ASSIGNMENTS 1 - TYPICAL", [_linha(Link=L(k), Angle=float(lk["ang"]), AdvanceAxes=False)
                                                     for k, lk in sorted(m.links.items()) if lk.get("ang")]),
    ]


def _componentes(v) -> list[tuple[str, float]]:
    """Direção global → [(Dir do SAP2000, fator)]: nome único quando dá; senão componentes X, Y, Z."""
    try:
        return [(direcao_nome(v), 1.0)]
    except ValueError:
        return [(k, float(c)) for k, c in zip(("X", "Y", "Z"), v) if abs(c) > 1e-12]


def exportar_sap(m: ModeloSAP, caminho: str | Path) -> Path:
    """Arquivo para o SAP2000: .$2k / .s2k (texto) ou .sdb (o SAP2000 instalado abre o texto numa instância própria
    e oculta e salva o .sdb)."""
    caminho = Path(caminho)
    if caminho.suffix.lower() != ".sdb":
        return escrever_s2k(m, caminho)
    import copy
    import tempfile
    from .sap_api import gravar_sdb
    with tempfile.TemporaryDirectory() as tmp:
        txt = Path(tmp) / (caminho.stem + ".$2k")
        escrever_s2k(copy.deepcopy(m), txt)
        gravar_sdb(txt, caminho)
    return caminho


# ---------------------------------------------------------------- combinações

TIPOS_COMBO = {"Linear Add": "Soma linear", "Envelope": "Envoltória", "Absolute Add": "Soma dos absolutos",
               "SRSS": "SRSS (raiz da soma dos quadrados)"}


def definir_combinacao(m, nome: str, casos, tipo: str = "Linear Add", aco: bool = True,
                       antigo: str | None = None) -> str:
    """Cria ou edita a combinação (como Define › Load Combinations do SAP2000). casos = [(padrão ou combinação,
    fator)]; antigo = nome anterior (renomear: as combinações que a usam passam a usar o nome novo). Devolve o nome."""
    from .conversor_sap import expandir
    nome = (nome or "").strip()
    if not nome:
        raise ValueError("dê um nome à combinação")
    if any(c in nome for c in ' "'):
        raise ValueError("o nome da combinação não pode ter espaço nem aspas (SAP2000)")
    if nome in m.padroes:
        raise ValueError(f"já existe um padrão de carga chamado '{nome}'")
    if nome != antigo and nome in m.combos:
        raise ValueError(f"já existe a combinação '{nome}'")
    if tipo not in TIPOS_COMBO:
        raise ValueError(f"tipo de combinação inválido: {tipo}")
    casos = [(str(p), float(f)) for p, f in casos if float(f) != 0.0]
    if not casos:
        raise ValueError("escolha ao menos uma carga com fator diferente de zero")
    for p, _ in casos:
        if p not in m.padroes and p not in m.combos and p not in m.casos:
            raise ValueError(f"'{p}' não é padrão de carga nem combinação")
        if p in (nome, antigo):
            raise ValueError("a combinação não pode conter ela mesma")
    velho = m.combos.pop(antigo, None) if antigo else None
    novo = {"tipo": tipo, "aco": "Strength" if aco else None, "casos": casos}
    m.combos[nome] = novo
    try:
        if tipo == "Linear Add":
            expandir(m, nome)                         # circular (A contém B que contém A)?
    except ValueError as e:
        if "circular" in str(e):                      # outros motivos (caso não linear dentro): fica só gravada
            del m.combos[nome]
            if antigo:
                m.combos[antigo] = velho
            raise ValueError(str(e)) from None
    if antigo and antigo != nome:
        for c in m.combos.values():
            c["casos"] = [(nome if p == antigo else p, f) for p, f in c["casos"]]
    return nome


def formula_combinacao(casos) -> str:
    """'1,2·DEAD + 1,6·LIVE − 0,5·VENTO'."""
    out = []
    for k, (p, f) in enumerate(casos):
        s = f"{abs(f):g}".replace(".", ",")
        sinal = ("− " if f < 0 else "+ ") if k else ("−" if f < 0 else "")
        out.append(f"{sinal}{s}·{p}")
    return " ".join(out) or "—"


# ---------------------------------------------------------------- casos L1, L2, L3… (combinações das cargas)

MAX_CASOS = 256
PADRAO_CASO = re.compile(r"^L\d+$")


def combinacoes_das_cargas(fatores: dict, sempre=()) -> list[list[tuple[str, float]]]:
    """Todas as combinações das cargas: as de `sempre` (peso próprio, permanentes) entram em todas; as outras entram
    em todos os arranjos possíveis (uma, duas… todas juntas), com o fator de cada uma. Ordem: menos cargas primeiro."""
    from itertools import combinations
    ordem = [p for p in fatores if fatores[p] != 0]
    fixas = [p for p in ordem if p in set(sempre)]
    var = [p for p in ordem if p not in set(sempre)]
    if 2 ** len(var) > MAX_CASOS:
        raise ValueError(f"{len(var)} cargas variáveis dariam {2 ** len(var) - 1} casos — marque mais cargas como "
                         f"'sempre' ou desmarque algumas (máximo {MAX_CASOS})")
    out = []
    for n in range(0 if fixas else 1, len(var) + 1):
        for grupo in combinations(var, n):
            sel = set(fixas) | set(grupo)
            out.append([(p, float(fatores[p])) for p in ordem if p in sel])
    return out


def gerar_casos(m, fatores: dict, sempre=(), substituir: bool = True, aco: bool = True) -> list[str]:
    """Cria L1, L2, L3… = combinações das cargas (combinacoes_das_cargas). substituir: apaga antes os L<n> que
    nenhuma outra combinação usa. Combinação igual a uma que já existe não é repetida. Devolve os nomes criados."""
    for p in fatores:
        if p not in m.padroes:
            raise ValueError(f"'{p}' não é padrão de carga")
    lista = combinacoes_das_cargas(fatores, sempre)
    if not lista:
        raise ValueError("escolha ao menos uma carga com fator diferente de zero")
    if substituir:
        usados = {p for c in m.combos.values() for p, _ in c["casos"]}
        for nome in [c for c in m.combos if PADRAO_CASO.match(c) and c not in usados]:
            del m.combos[nome]
    existentes = {tuple(sorted(c["casos"])) for c in m.combos.values()}
    nomes, k = [], 1
    for casos in lista:
        if tuple(sorted(casos)) in existentes:
            continue
        while f"L{k}" in m.combos or f"L{k}" in m.padroes:
            k += 1
        nomes.append(definir_combinacao(m, f"L{k}", casos, aco=aco))
        existentes.add(tuple(sorted(casos)))
    return nomes


def contornos_das_barras(m: ModeloSAP, barras, tol_ang: float = 1e-3) -> tuple[list[list[int]], list[str]]:
    """Contornos fechados formados pelas barras escolhidas (cada grupo ligado em que todo nó tem 2 barras): nós
    dos cantos na ordem do contorno — nós intermediários alinhados saem. Devolve (contornos, avisos)."""
    from collections import defaultdict
    viz = defaultdict(list)
    for f in barras:
        if f in m.barras:
            b = m.barras[f]
            viz[b["i"]].append(b["j"])
            viz[b["j"]].append(b["i"])
    vistos, out, avisos = set(), [], []
    for j0 in list(viz):
        if j0 in vistos:
            continue
        grupo, pilha = set(), [j0]                     # componente ligado
        while pilha:
            j = pilha.pop()
            if j in grupo:
                continue
            grupo.add(j)
            pilha += [k for k in viz[j] if k not in grupo]
        vistos |= grupo
        if any(len(viz[j]) != 2 for j in grupo):
            avisos.append(f"as barras nos nós {', '.join(map(str, sorted(grupo)))} ainda não fecham um contorno "
                          "(cada nó precisa de exatamente 2 barras escolhidas)")
            continue
        ciclo, ant = [j0], None                         # percorre o ciclo
        while True:
            atual = ciclo[-1]
            prox = next(k for k in viz[atual] if k != ant) if ant is not None else viz[atual][0]
            if prox == j0:
                break
            ant = atual
            ciclo.append(prox)
        P = np.array([m.juntas[j] for j in ciclo])
        cantos = []
        for i in range(len(ciclo)):                    # tira os nós no meio de um lado reto
            a, b, c = P[i - 1], P[i], P[(i + 1) % len(P)]
            u, w = b - a, c - b
            if np.linalg.norm(np.cross(u / np.linalg.norm(u), w / np.linalg.norm(w))) > tol_ang:
                cantos.append(ciclo[i])
        if len(cantos) not in (3, 4):
            avisos.append(f"contorno com {len(cantos)} cantos (nós {', '.join(map(str, cantos))}): a área precisa de "
                          "3 ou 4 cantos — divida em painéis menores")
            continue
        out.append(cantos)
    return out, avisos
