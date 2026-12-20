"""Verificação de barras pela ABNT NBR 8800:2008 (estados-limites últimos), perfis I/H laminados, U laminados e tubos
circulares. Unidades N e mm; esforços na convenção do SAP2000 (P > 0 tração).

Itens usados (texto da norma no acervo do Projeto Uva):
- 4.8.2 / Tabela 3: γa1 = 1,10 (combinações normais, especiais ou de construção) ou 1,00 (excepcionais).
- 5.2.2: Nt,Rd = Ag·fy/γa1 (escoamento da seção bruta; ruptura da seção líquida depende das ligações — não verificada).
- 5.3.2 / 5.3.3: Nc,Rd = χ·Q·Ag·fy/γa1; χ = 0,658^(λ0²) (λ0 ≤ 1,5) ou 0,877/λ0²; λ0 = √(Q·Ag·fy/Ne).
- Anexo E: Ne = menor de Nex, Ney, Nez (I/H) ou Ney e Nexz (U, simetria em x); K = 1, L = comprimento da barra.
- Anexo F: Q = Qs·Qa — mesas laminadas Grupo 4 (F.2 b), almas Grupo 2 (F.3, σ = χ·fy com Q = 1), tubo F.4.
- 5.4.2.2: MRd ≤ 1,50·W·fy/γa1.  5.4.2.3: Cb = 12,5·Mmax/(2,5·Mmax + 3MA + 4MB + 3MC) ≤ 3,0 (Rm = 1).
- Anexo G, Tabela G.1 (notas 1, 5, 6, 8): FLT, FLM, FLA no eixo de maior inércia; FLM (e FLA da U, simplificada com
  Wef = W) no eixo de menor inércia; G.2.7 para tubo circular. σr = 0,3·fy.
- 5.5.1.2: NSd/NRd ≥ 0,2 → NSd/NRd + 8/9·(Mx/MxRd + My/MyRd) ≤ 1,0; senão NSd/(2NRd) + (Mx/MxRd + My/MyRd) ≤ 1,0.
Tubo circular: momentos M2 e M3 somados vetorialmente (como no SAP2000) antes da interação.
Os esforços de entrada têm de vir de combinações ÚLTIMAS (majoradas pela NBR 8681).
Perfil composto (seção General com as partes, 20/dez): nucleo.normas.composto (NBR 8800 ou NBR 14762).
"""
from __future__ import annotations

import math

import numpy as np

from .aisc360_16 import Resultado, Secao, cb, eixo_fraco

GAMA_A1 = {"Normais (γa1 = 1,10)": 1.10, "Excepcionais (γa1 = 1,00)": 1.00}


def _chi(l0):
    return 0.658 ** (l0**2) if l0 <= 1.5 else 0.877 / l0**2


def _ne(sec: Secao, E, G, L):
    """Anexo E com K = 1; comprimentos destravados por eixo (kx, ky, kz da Secao, como o SAP2000)."""
    Nex = math.pi**2 * E * sec.Ix / (sec.kx * L)**2
    Ney = math.pi**2 * E * sec.Iy / (sec.ky * L)**2
    L = sec.kz * L
    if sec.forma == "Pipe":
        return min(Nex, Ney), "flexão"
    x0 = sec.xo if sec.forma == "Channel" else 0.0
    r02 = (sec.Ix + sec.Iy) / sec.A + x0**2
    Nez = (math.pi**2 * E * sec.Cw / L**2 + G * sec.J) / r02
    if sec.forma == "Channel":                       # E.1.2: simetria em x (eixo de maior inércia da U)
        h = 1 - x0**2 / r02
        Nexz = (Nex + Nez) / (2 * h) * (1 - math.sqrt(1 - 4 * Nex * Nez * h / (Nex + Nez) ** 2))
        cand = {"flexão em y": Ney, "flexo-torção": Nexz}
    else:
        cand = {"flexão em x": Nex, "flexão em y": Ney, "torção": Nez}
    k = min(cand, key=cand.get)
    return cand[k], k


def fator_q(sec: Secao, E, fy, chi_q1):
    """Anexo F."""
    if sec.forma == "Pipe":
        dt = sec.d / sec.tw
        if dt <= 0.11 * E / fy:
            return 1.0, "F.4 a)"
        return 0.038 * E / (fy * dt) + 2 / 3, "F.4 b)"
    bt = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)    # Tabela F.1 nota (b da mesa)
    r = math.sqrt(E / fy)
    if bt <= 0.56 * r:
        Qs = 1.0
    elif bt <= 1.03 * r:
        Qs = 1.415 - 0.74 * bt / r
    else:
        Qs = 0.69 * E / (fy * bt**2)
    h = sec.d - 2 * sec.tf
    ht = h / sec.tw
    Qa = 1.0
    if ht > 1.49 * r:                                # F.3: alma AA esbelta, σ = χ·fy (Q = 1)
        s = math.sqrt(E / (chi_q1 * fy))
        bef = min(1.92 * sec.tw * s * (1 - 0.34 / ht * s), h)
        Qa = (sec.A - (h - bef) * sec.tw) / sec.A
    return Qs * Qa, f"Qs = {Qs:.3f}, Qa = {Qa:.3f}"


def compressao(sec: Secao, E, G, fy, L, ga1):
    Ne, modo = _ne(sec, E, G, L)
    chi1 = _chi(math.sqrt(sec.A * fy / Ne))
    Q, q_txt = fator_q(sec, E, fy, chi1)
    l0 = math.sqrt(Q * sec.A * fy / Ne)
    chi = _chi(l0)
    return chi * Q * sec.A * fy / ga1, {"Ne": Ne, "modo": modo, "lambda0": l0, "chi": chi, "Q": Q, "Q_det": q_txt}


def _faixa(lam, lp, lr, Mpl, Mr, Mcr_fn, Cb=1.0):
    if lam <= lp:
        return Mpl
    if lam <= lr:
        return min(Cb * (Mpl - (Mpl - Mr) * (lam - lp) / (lr - lp)), Mpl)
    return min(Mcr_fn(lam), Mpl)


def flexao_x(sec: Secao, E, G, fy, Lb, Cb, ga1):
    """Momento resistente de cálculo no eixo de maior inércia (Anexo G) — já dividido por γa1."""
    W = sec.Sx
    lim = 1.5 * W * fy
    if sec.forma == "Pipe":
        dt = sec.d / sec.tw
        Mpl = sec.Zx * fy
        if dt <= 0.07 * E / fy:
            M, eq = Mpl, "G.2.7 b)"
        elif dt <= 0.31 * E / fy:
            M, eq = (0.021 * E / dt + fy) * W, "G.2.7 c)"
        else:
            M, eq = 0.33 * E / dt * W, "G.2.7 d)"
        return min(M, lim) / ga1, {"eq": eq}
    sr = 0.3 * fy                                    # nota 5
    Mpl = sec.Zx * fy
    Mr = (fy - sr) * W
    ry = sec.ry
    # FLT (nota 1)
    b1 = (fy - sr) * W / (E * sec.J)
    lp = 1.76 * math.sqrt(E / fy)
    lr = 1.38 * math.sqrt(sec.Iy * sec.J) / (ry * sec.J * b1) * math.sqrt(1 + math.sqrt(1 + 27 * sec.Cw * b1**2 / sec.Iy))
    lam = Lb / ry

    def mcr_flt(_):
        return Cb * math.pi**2 * E * sec.Iy / Lb**2 * math.sqrt(sec.Cw / sec.Iy * (1 + 0.039 * sec.J * Lb**2 / sec.Cw))
    M_flt = _faixa(lam, lp, lr, Mpl, Mr, mcr_flt, Cb)
    # FLM (notas 6 e 8, laminados)
    bt = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
    M_flm = _faixa(bt, 0.38 * math.sqrt(E / fy), 0.83 * math.sqrt(E / (fy - sr)), Mpl, Mr,
                   lambda l_: 0.69 * E * W / l_**2)
    # FLA
    ht = (sec.d - 2 * sec.tf) / sec.tw
    lr_a = 5.70 * math.sqrt(E / fy)
    M_fla = _faixa(ht, 3.76 * math.sqrt(E / fy), lr_a, Mpl, fy * W, lambda l_: fy * W)
    cand = {"G.2.1 FLT": M_flt, "G.2.2 FLM": M_flm, "G.2.2 FLA": M_fla, "5.4.2.2 (1,5·W·fy)": lim}
    k = min(cand, key=cand.get)
    det = {"eq": k, "Cb": Cb, "lambda_FLT": lam, "lp_FLT": lp, "lr_FLT": lr, "Mpl": Mpl}
    if ht > lr_a:
        det["aviso"] = "alma esbelta (Anexo H) — não coberto; usado Mr = fy·W"
    return cand[k] / ga1, det


def flexao_y(sec: Secao, E, fy, ga1):
    W = sec.Sy
    if sec.forma == "Pipe":
        return flexao_x(eixo_fraco(sec), E, 0, fy, 0, 1, ga1)
    sr = 0.3 * fy
    Mpl = min(sec.Zy * fy, 1.5 * W * fy)
    bt = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
    M = _faixa(bt, 0.38 * math.sqrt(E / fy), 0.83 * math.sqrt(E / (fy - sr)), Mpl, (fy - sr) * W,
               lambda l_: 0.69 * E * W / l_**2)
    eq = "G.2.2 FLM (eixo menor)"
    if sec.forma == "Channel":                       # nota 3: FLA da alma da U (Wef ≈ W — simplificação)
        ht = (sec.d - 2 * sec.tf) / sec.tw
        Ma = _faixa(ht, 1.12 * math.sqrt(E / fy), 1.40 * math.sqrt(E / fy), Mpl, fy * W, lambda l_: fy * W)
        if Ma < M:
            M, eq = Ma, "G.2.2 FLA (alma da U)"
    return M / ga1, {"eq": eq}


def verificar_barra(sec: Secao, E: float, nu: float, Fy: float, L: float, estacoes: dict[str, list[dict]],
                    metodo: str = "Normais (γa1 = 1,10)", **_) -> Resultado:
    ga1 = GAMA_A1.get(metodo, 1.10)
    if sec.composto is not None:                     # perfil composto (20/dez): NBR 8800 ou NBR 14762 (formado a frio)
        from .composto import verificar_barra as vb
        return vb(sec, E, nu, Fy, L, estacoes, metodo, ga1)
    G = E / (2 * (1 + nu))
    Nc, dc = compressao(sec, E, G, Fy, L, ga1)
    Nt = sec.A * Fy / ga1
    Mry, dy = flexao_y(sec, E, Fy, ga1)
    melhor = Resultado()
    for combo, pts in estacoes.items():
        Cb = cb([(p["x"], p["M3"]) for p in pts], L)
        Mrx, dx = flexao_x(sec, E, G, Fy, sec.kz * L, Cb, ga1)
        for p in pts:
            P = p["P"]
            N, NR = (-P, Nc) if P < 0 else (P, Nt)
            if sec.forma == "Pipe" and not sec.conjunto:
                Mx, My = math.hypot(p["M2"], p["M3"]), 0.0
            else:
                Mx, My = abs(p["M3"]), abs(p["M2"])
            a = N / NR
            m = Mx / Mrx + (My / Mry if Mry else 0.0)
            r, eq = (a + 8 / 9 * m, "5.5.1.2 a)") if a >= 0.2 else (a / 2 + m, "5.5.1.2 b)")
            if r > melhor.razao:
                melhor = Resultado(r, eq, p["x"], combo, {
                    "Pr": P, "Pc": NR * (-1 if P < 0 else 1), "Mrx": Mx, "Mcx": Mrx, "Mry": My, "Mcy": Mry, "Cb": Cb,
                    "gama_a1": ga1, "compressao": dc, "flexao_x": dx, "flexao_y": dy})
    return melhor


def preparar_lote(sec: Secao, E, nu, Fy, L, metodo: str = "Normais (γa1 = 1,10)", **_):
    """Constantes da barra para nucleo.normas.lote: (tubo, Nc,Rd, Nt,Rd, Mx,Rd, My,Rd) — as contas de
    verificar_barra; Mx,Rd de I e U depende do Cb de cada combinação. None = sem lote."""
    if sec.composto is not None:
        from .composto import preparar_lote as pl
        return pl(sec, E, nu, Fy, L, GAMA_A1.get(metodo, 1.10))
    if sec.forma not in ("I/Wide Flange", "Channel", "Pipe"):
        return None
    G = E / (2 * (1 + nu))
    ga1 = GAMA_A1.get(metodo, 1.10)
    Nc, Nt = compressao(sec, E, G, Fy, L, ga1)[0], sec.A * Fy / ga1
    Mry = flexao_y(sec, E, Fy, ga1)[0]
    if not (Nc and Nt):
        return None
    tubo = 1.0 if sec.forma == "Pipe" and not sec.conjunto else 0.0

    def linha(Mrx):
        return (tubo, Nc, Nt, Mrx, Mry) if Mrx else None
    if sec.forma == "Pipe":                          # G.2.7: não depende do Cb
        lin = linha(flexao_x(sec, E, G, Fy, sec.kz * L, 1.0, ga1)[0])
        return None if lin is None else (lin, None)
    return None, lambda combo, xs, m3s: linha(flexao_x(sec, E, G, Fy, sec.kz * L, cb(list(zip(xs, m3s)), L), ga1)[0])


def razoes_lote(C, P, Mh, M2, M3):
    """5.5.1.2 de cada estação, como no laço de verificar_barra (mesmas operações, mesma ordem)."""
    tubo, Nc, Nt, Mrx, Mry = C
    t = tubo != 0
    Mx, My = np.where(t, Mh, np.abs(M3)), np.where(t, 0.0, np.abs(M2))
    neg = P < 0
    a = np.where(neg, -P, P) / np.where(neg, Nc, Nt)
    m = Mx / Mrx + np.where(Mry != 0, My / Mry, 0.0)
    return np.where(a >= 0.2, a + 8 / 9 * m, a / 2 + m)
