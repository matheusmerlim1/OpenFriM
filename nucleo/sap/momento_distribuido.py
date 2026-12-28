"""Momento DISTRIBUÍDO em barra do SAP2000 (FRAME LOADS - DISTRIBUTED com Type=Moment), erros-37/38.

Análise: o programa não tem carga de momento distribuído no elemento. O momento d·m(x) (m linear de ma em a a mb
em c) vira momentos CONCENTRADOS (Padrao.momentos: corte da barra e momento no nó) em pedaços de até PASSO mm (no
mínimo N_PEDACOS), cada um com a resultante exata do pedaço, no centroide dele. Os momentos agem no GIRO da seção,
como o momento distribuído do SAP2000 — erros-37 trocava a flexão por forças de mesmo trabalho em v' (= giro +
distorção por cortante): reações e P 0,2 % fora do SAP2000 (bateria_sap_erros38 "mdist"); com os pedaços de 100 mm,
2e-5 (o giro R2 do apoio, ~5e-4 rad, no 6º algarismo impresso pelo SAP2000).

Esforços (erros-38, como o SAP2000): entre os pedaços os momentos concentrados dão degraus no diagrama. O esforço
num corte difere do verdadeiro pela diferença das cargas que agem na parte À DIREITA do corte; com o registro do
momento distribuído (Padrao.momentos_dist, MomentoDist), cada estação da tabela de esforços (saida_sap.esforcos_
colunas) recebe, nos eixos da barra, o momento interno (da esquerda sobre a direita)
    ΔM = Σ M_p (pedaços à direita do corte) − ∫ₓᶜ m(s)·d ds      (T, M2 e M3; V2, V3 e P não mudam)
— T e M lineares/parabólicos dentro do trecho e V = dM/dx − m, como o SAP2000. O lado do corte segue a tabela:
estação da ponta i de um elemento = logo depois de x; da ponta j (e meio) = logo antes. O exportador grava o
momento distribuído de volta (Type=Moment) no lugar dos pedaços; se a barra foi editada (partida/emendada) depois
de lida, ficam os momentos concentrados (o registro deixa de valer)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from nucleo.sap.modelo_sap import CargaPonto

N_PEDACOS, PASSO = 8, 100.0


@dataclass
class MomentoDist:
    barra: int
    direcao: np.ndarray            # unitário, eixos globais SAP
    a: float
    c: float
    ma: float                      # N·mm/mm em a e em c
    mb: float
    gerados: list = field(default_factory=list)   # os momentos concentrados (objetos do padrão)


def pedacos(f: int, d, a: float, c: float, ma: float, mb: float) -> list:
    """Momento distribuído d·m(x), m linear de ma (em a) a mb (em c) → momentos concentrados (CargaPonto, P em
    N·mm) com a resultante e o centroide de cada pedaço."""
    d = np.asarray(d, float)
    if c - a <= 1e-9:
        return []
    n = max(N_PEDACOS, int(np.ceil((c - a) / PASSO - 1e-9)))
    xs = np.linspace(a, c, n + 1)
    t = lambda x: ma + (mb - ma) * (x - a) / (c - a)  # noqa: E731
    out = []
    for x0, x1 in zip(xs[:-1], xs[1:]):
        t0, t1 = t(x0), t(x1)
        R = 0.5 * (t0 + t1) * (x1 - x0)
        if abs(R) < 1e-12:
            continue
        xc = x0 + (x1 - x0) * (t0 + 2 * t1) / (3 * (t0 + t1)) if abs(t0 + t1) > 1e-12 else 0.5 * (x0 + x1)
        out.append(CargaPonto(f, d * np.sign(R), float(min(max(xc, x0), x1)), abs(R)))
    return out


def ler(m, f: int, r: dict, L: float, fF: float, fL: float, aviso, sis: dict | None) -> None:
    """Linha da FRAME LOADS - DISTRIBUTED com Type=Moment → momentos concentrados no padrão (MOverLA/MOverLB em
    força·comprimento/comprimento = força: × fF) e o registro (Padrao.momentos_dist) para os esforços e a gravação."""
    from nucleo.sap.conferencia import _direcao, _distancias
    d = _direcao(m, f, dict(r, Type="Force"), aviso, sis)
    if d is None:
        return
    a, c = _distancias(r, L, fL, "AbsDistA", "RelDistA"), _distancias(r, L, fL, "AbsDistB", "RelDistB")
    ma, mb = (float(r.get(k, 0.0) or 0.0) * fF * d[1] for k in ("MOverLA", "MOverLB"))
    momentos = pedacos(f, d[0], a, c, ma, mb)
    p = m.padroes[r["LoadPat"]]
    p.momentos += momentos
    p.momentos_dist.append(MomentoDist(f, np.asarray(d[0], float), float(a), float(c), ma, mb, momentos))


def valido(p, r: MomentoDist) -> bool:
    """O registro ainda descreve as cargas do padrão (nenhuma equivalente foi removida nem levada a outra barra)."""
    ids = {id(x) for x in (*p.barras, *p.pontos, *p.momentos)}
    return all(id(g) in ids and g.barra == r.barra for g in r.gerados)


def da_combinacao(m, casos: list, padrao) -> dict:
    """{barra: [(direção, a, c, fc·ma, fc·mb)]} dos momentos distribuídos válidos da combinação (padrao(nome) =
    o Padrao)."""
    out: dict = {}
    for caso, fc in casos:
        p = padrao(caso)
        for r in getattr(p, "momentos_dist", ()):
            if r.barra in m.barras and valido(p, r):
                out.setdefault(r.barra, []).append((r.direcao, r.a, r.c, fc * r.ma, fc * r.mb))
    return out


def _correcao(regs: list, x: float, depois: bool) -> np.ndarray:
    """Δ momento interno (vetor global, N·mm) no corte x (depois = logo depois de x, ponta i)."""
    dM = np.zeros(3)
    for d, a, c, ma, mb in regs:
        if c <= a:
            continue
        u = min(max(x, a), c)
        mu = ma + (mb - ma) * (u - a) / (c - a)
        dM -= 0.5 * (mu + mb) * (c - u) * d                       # − ∫ₓᶜ m·d
        for cp in pedacos(0, d, a, c, ma, mb):
            if cp.dist > x or (not depois and cp.dist >= x):
                dM += cp.P * cp.direcao
    return dM


def corrigir(msap, mapa: dict, est: dict, cols: dict, res) -> None:
    """Soma às colunas T, M2, M3 (kN·m) de esforcos_colunas a diferença entre o momento distribuído e os pedaços
    (ver o cabeçalho). Flambagem: nada; passos não lineares: × fator de carga."""
    md = mapa.get("momento_dist")
    tipo = str(getattr(res, "tipo", ""))
    if not md or tipo.startswith("flamb"):
        return
    fat = float(getattr(res, "fator_carga", None) or 1.0) if "inel" in tipo else 1.0
    fr, xs, lado = est["frame"], est["x"], est["lado"]
    for i, f in enumerate(fr):
        regs = md.get(f)
        if not regs:
            continue
        e1, e2, e3 = (np.asarray(v, float) for v in msap.eixos_sap(f))
        dM = fat * _correcao(regs, float(xs[i]), not bool(lado[i])) / 1e6
        cols["T"][i] -= float(dM @ e1)
        cols["M2"][i] += float(dM @ e2)
        cols["M3"][i] -= float(dM @ e3)


def para_s2k(m, p, F, linha) -> tuple[list, set]:
    """(linhas FRAME LOADS - DISTRIBUTED com Type=Moment dos registros válidos do padrão p, ids das cargas
    concentrados que não vão como tais). F = nome da barra; linha = exportar_sap._linha."""
    out, fora = [], set()
    for r in getattr(p, "momentos_dist", ()):
        if r.barra not in m.barras or not valido(p, r):
            continue
        b = m.barras[r.barra]
        L = float(np.linalg.norm(np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)))
        for k, (dirn, v) in enumerate(zip(("X", "Y", "Z"), r.direcao)):
            if abs(v) > 1e-12:
                out.append(linha(Frame=F(r.barra), LoadPat=p.nome, CoordSys="GLOBAL", Type="Moment", Dir=dirn,
                                 DistType="AbsDist", RelDistA=r.a / L, RelDistB=r.c / L, AbsDistA=r.a, AbsDistB=r.c,
                                 MOverLA=r.ma * float(v), MOverLB=r.mb * float(v)))
        fora |= {id(g) for g in r.gerados}
    return out, fora
