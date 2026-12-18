"""Opções a mais da Mão francesa (17/dez: modelar braços e plataformas laterais reais só pelas configurações da
ferramenta — nucleo/mao_francesa.py chama aqui):

- inclinada que começa afastada da raiz da viga (mf_inc_ini) e VÁRIAS inclinadas por mão francesa (mf_alturas: altura
  de cada uma na torre; mf_pontos: onde cada uma encontra a viga — uma lista só, a outra repete);
- suporte por CABOS em vez de inclinada (mf_suporte = "cabos"): cabo só tração do topo do pendural de cada posição
  (mf_cabo_pos) até o ponto de ancoragem (mf_anc_x/y/z; mf_anc_dz sobe a ancoragem a cada posição, da torre para a
  ponta), apoio engastado na ancoragem (olhal na estrutura existente);
- transversais em posições dadas (mf_transv_pos) por cima, por baixo ou dos dois lados do feixe da viga
  (mf_transv_lado) e diagonais em planta entre as mãos francesas repetidas (mf_planta), por cima e/ou por baixo, um
  painel entre transversais vizinhas, alternando;
- coluna na raiz (mf_coluna: comprimento abaixo da viga, mf_n_col tubos) — a mão francesa sobre o próprio montante,
  com o pé apoiado (plataforma lateral, patamar);
- guarda-corpo (mf_gc_h: altura dos postes acima da viga; mf_gc_alt: altura de cada corrimão; postes na ponta, a
  mf_gc_recuo dela, ou nas duas pontas) — corrimãos atravessam todas as mãos francesas repetidas.

Pendural que não fica sob nenhuma inclinada (além do encontro, ou com cabos) vira montante curto amarrando o feixe
da viga (mf_sobra além dele dos dois lados)."""
from __future__ import annotations

import math

import numpy as np

SUPORTE = {"inclinada": "Inclinada (escora ou tirante)", "cabos": "Cabos até a ancoragem (só tração)"}
LADOS = {"cima": "Por cima do feixe da viga", "baixo": "Por baixo do feixe da viga", "ambos": "Por cima e por baixo"}
PLANTA = {"nenhum": "Sem diagonal em planta", "cima": "Por cima", "baixo": "Por baixo", "ambos": "Por cima e por baixo"}
GC_ONDE = {"ponta": "Postes na ponta", "ambas": "Postes na ponta e na raiz"}
PADRAO_X = dict(mf_inc_ini=0.0, mf_alturas="", mf_pontos="", mf_suporte="inclinada", mf_cabo_pos="", mf_anc_x=0.0,
                mf_anc_y=0.0, mf_anc_z=0.0, mf_anc_dz=0.0, mf_cabo_d=16.0, mf_transv_pos="", mf_transv_lado="cima",
                mf_planta="nenhum", mf_coluna=0.0, mf_n_col=1, mf_gc_h=0.0, mf_gc_alt="", mf_gc_onde="ponta",
                mf_gc_recuo=0.0)
TXT_X = ("mf_alturas", "mf_pontos", "mf_suporte", "mf_cabo_pos", "mf_transv_pos", "mf_transv_lado", "mf_planta",
         "mf_gc_alt", "mf_gc_onde")
_Z = np.array([0.0, 0.0, 1.0])


def _p(t: dict, k: str):
    return t.get(k, PADRAO_X[k])


def _lista(t: dict, k: str) -> list[float]:
    from nucleo.andaime import lista_vaos
    return lista_vaos(_p(t, k))


def inclinadas(t: dict, L: float, x0: float, ponto: float, modo: str, altura: float, angulo: float) -> list:
    """[(H, xe, ângulo)] de cada inclinada: H = altura na torre (acima/abaixo da viga), xe = encontro com a viga (da
    raiz). Sem as listas: uma só, pelos campos de sempre (altura ou ângulo e o encontro). Com cabos: nenhuma."""
    if _p(t, "mf_suporte") == "cabos":
        return []
    hs, ps = _lista(t, "mf_alturas"), _lista(t, "mf_pontos") or [ponto or L]
    if not hs:
        if modo == "angulo":
            if not 0 < angulo < 90:
                raise ValueError("o ângulo da inclinada tem de ficar entre 0° e 90°")
            hs = [(p - x0) * math.tan(math.radians(angulo)) for p in ps]
        else:
            if altura <= 0:
                raise ValueError("a altura da inclinada na torre tem de ser maior que zero")
            hs = [altura]
    if len(hs) == 1 < len(ps):
        hs = hs * len(ps)
    if len(ps) == 1 < len(hs):
        ps = ps * len(hs)
    if len(hs) != len(ps):
        raise ValueError(f"{len(hs)} altura(s) e {len(ps)} encontro(s) da inclinada: dê o mesmo número (ou só um)")
    out = []
    for H, xe in zip(hs, ps):
        if not x0 < xe <= L + 1e-6:
            raise ValueError(f"o encontro da inclinada com a viga ({xe:g} mm) tem de ficar no braço, depois do início "
                             f"dela ({x0:g} mm) e até {L:.0f} mm")
        out.append((float(H), float(xe), math.degrees(math.atan2(H, xe - x0))))
    return out


def transversais(t: dict, L: float) -> list[float] | None:
    """Posições dadas das transversais (mm da raiz) ou None (usar quantidade, recuo e distância)."""
    xs = _lista(t, "mf_transv_pos")
    if not xs:
        return None
    if any(x > L + 1e-6 for x in xs):
        raise ValueError(f"transversal fora do braço (até {L:.0f} mm)")
    return xs


def cabos_pos(t: dict, L: float, R0=(0.0, 0.0, 0.0), d=(1.0, 0.0, 0.0)) -> list[float]:
    """Posições dos cabos (mm da raiz) — vazio = as dos pendurais. Como nos pendurais, cada entrada pode ser um ponto
    (x, y, z) projetado no eixo do braço (raiz R0, direção d)."""
    from nucleo.mao_francesa_pos import posicoes
    xs = posicoes(_p(t, "mf_cabo_pos"), R0, d) if _p(t, "mf_suporte") == "cabos" else []
    if any(x >= L for x in xs):
        raise ValueError(f"cabo fora do braço (até {L:.0f} mm)")
    if xs and not any(_p(t, k) for k in ("mf_anc_x", "mf_anc_y", "mf_anc_z")):
        raise ValueError("cabos: dê o ponto de ancoragem (X, Y, Z)")
    return xs


def topo_pendural(incs: list, x0: float, x: float) -> tuple[float, float] | None:
    """(altura acima/abaixo da viga, ângulo) da inclinada mais alta que passa sobre a posição x, ou None."""
    acima = [(H * (1 - (x - x0) / (xe - x0)), ang) for H, xe, ang in incs if x0 < x < xe - 1.0]
    return max(acima) if acima else None


def guarda(t: dict, apoio: float = 0.0) -> tuple[float, list[float]]:
    """(altura dos postes, alturas dos corrimãos) — sem guarda-corpo: (0, []). Padrão: corrimão no topo, no meio e
    um apoiado na viga (apoio = altura do eixo dele, encostado no feixe) — com as abraçadeiras girando, o poste preso
    só na viga giraria; o corrimão de baixo, abraçado na viga, trava o conjunto."""
    h = float(_p(t, "mf_gc_h"))
    if h <= 0:
        return 0.0, []
    alts = _lista(t, "mf_gc_alt") or [h, h / 2] + ([apoio] if 0 < apoio < h / 2 else [])
    if any(a > h + 1e-6 for a in alts):
        raise ValueError("corrimão acima do poste do guarda-corpo")
    return h, alts


def extras(t: dict, g: dict, R0, df, s, afast: bool, hv: float, D: float) -> list:
    """Coluna na raiz, postes e corrimãos do guarda-corpo de uma face (R0, df): segmentos (a, b, papel). Coluna e
    postes no eixo (o deslocamento os põe ao lado da viga); corrimão já afastado Ø para fora do poste."""
    segs = []
    gh, alts = guarda(t, hv - float(t.get("mf_sobra", 100.0)) + D / 2)
    x0, L, ambas = g["x0"], g["L"], _p(t, "mf_gc_onde") == "ambas"
    col = float(_p(t, "mf_coluna"))
    xp = L - float(_p(t, "mf_gc_recuo"))
    linhas_gc = ([xp] if gh else []) + ([x0] if gh and ambas else [])
    for o in g["offs"]:
        R = R0 + s * o
        if col > 0:
            c = R + df * x0
            segs.append((c - _Z * col, c + _Z * (gh if gh and ambas else hv), "coluna"))
        for x in linhas_gc:
            if x == x0 and col > 0:
                continue
            c = R + df * x
            segs.append((c - _Z * hv, c + _Z * gh, "poste"))
    os_ = sorted(g["offs"])
    bal = float(t.get("mf_balanco", 300.0))
    for x in linhas_gc:
        off = (D if afast else 0.0) * (1.0 if x == xp else -1.0)
        base = R0 + df * (x + off)
        for h in alts:
            segs.append((base + s * (os_[0] - bal) + _Z * h, base + s * (os_[-1] + bal) + _Z * h, "corrimao"))
    return segs


def planta(t: dict, g: dict, R0, df, s, afast: bool, dz: float = 0.0) -> list:
    """Diagonais em planta entre mãos francesas vizinhas, um painel entre transversais vizinhas (alternando). Tubos
    afastados: dz acima (planta) ou abaixo (planta_inf) do eixo da viga — encostadas nas transversais; no eixo:
    no nível da viga."""
    lado = _p(t, "mf_planta")
    if lado == "nenhum":
        return []
    papeis = {"cima": ["planta"], "baixo": ["planta_inf"], "ambos": ["planta", "planta_inf"]}[lado]
    if not afast:
        papeis = papeis[:1]
    xs, os_ = sorted(g["trans"]), sorted(g["offs"])
    segs = []
    for p in papeis:
        for i, (xa, xb) in enumerate(zip(xs[:-1], xs[1:])):
            for k, (oa, ob) in enumerate(zip(os_[:-1], os_[1:])):
                a, b = (xa, xb) if (i + k) % 2 == 0 else (xb, xa)
                z = _Z * (dz if afast else 0.0) * (-1.0 if p == "planta_inf" else 1.0)
                segs.append((R0 + s * oa + df * a + z, R0 + s * ob + df * b + z, p))
    return segs


def cabos(m, t: dict, g: dict, tubos: list) -> list[int]:
    """Cabos (só tração) do topo do pendural de cada posição de cabo até a ancoragem; apoio engastado na ancoragem.
    tubos = (a, b, papel, chave) reais da feature. Devolve as barras novas (cabos)."""
    if _p(t, "mf_suporte") != "cabos":
        return []
    from nucleo import cabos as CB
    from nucleo.modelador import adicionar_barra, adicionar_no, definir_apoio
    xs = sorted(g["cabos"] or g["pend"])
    anc = np.array([_p(t, "mf_anc_x"), _p(t, "mf_anc_y"), _p(t, "mf_anc_z")], float)
    dz = float(_p(t, "mf_anc_dz"))
    sec = CB.secao_cabo(m, float(_p(t, "mf_cabo_d")))
    pend = [(np.asarray(a, float), np.asarray(b, float)) for a, b, p, _ in tubos if p == "pendural"]
    s = np.cross(_Z, g["d"])
    D = float(t.get("diametro", 48.3))
    novas = []
    for R0, df in g["faces"]:
        for o in g["offs"]:
            for k, x in enumerate(xs):
                pb = R0 + s * o + df * x
                topo = next((max((a, b), key=lambda q: q[2]) for a, b in pend
                             if np.linalg.norm((a - pb)[:2]) <= D + 2.0), None)
                if topo is None:
                    continue
                n1 = next((n for n, c in m.juntas.items() if np.linalg.norm(np.asarray(c) - topo) <= 1.0), None)
                if n1 is None:
                    continue
                n2 = adicionar_no(m, *(anc + _Z * dz * k), tol=1.0)
                definir_apoio(m, n2, (True,) * 6)
                f = adicionar_barra(m, n1, n2, sec)
                CB.definir(m, f)
                novas.append(f)
    return novas
