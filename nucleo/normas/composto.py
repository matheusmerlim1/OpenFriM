"""Verificação de perfil COMPOSTO (seção "General" com as partes, nucleo.perfil_composto — 20/dez) pela
ABNT NBR 8800:2008 ou, se as partes são formadas a frio (opção do perfil), pela ABNT NBR 14762:2010.
Unidades N e mm; esforços na convenção do SAP2000 (P > 0 tração); M3 = momento em torno do eixo local 3 (I33 = ∫y²),
M2 = em torno do eixo 2 (I22 = ∫x²) — cada eixo com a sua resistência, sem supor qual é o de maior inércia.

Compressão
- Ne: flexão nos dois eixos e flexo-torção (cúbica de E.1.3 / 9.7.2.1 com o centro de cisalhamento x0, y0 e Cw = 0,
  a favor da segurança) — nucleo.normas.composto_elastico.ne. Comprimentos: L3 = kx·L, L2 = ky·L, Lz = kz·L (fatores
  do comprimento destravado quando o programa os dá; senão K = 1 e L = comprimento da barra).
- NBR 8800: Nc,Rd = χ·Q·A·fy/γa1 (5.3.2, χ por 5.3.3); Q pelo Anexo F com as paredes de cada parte (Tabela F.1).
- NBR 14762: Nc,Rd = χ·Aef·fy/γ, γ = 1,20 (9.7.2); Aef pela largura efetiva (9.2.2, σ = χ·fy).
Flexão (cada eixo)
- NBR 8800: no plano MRd = Z·fy/γa1 ≤ 1,5·W·fy/γa1 (5.4.2.2); parede acima da Tabela F.1 → Q·W·fy/γa1 (Q com
  σ = fy, a favor da segurança) e aviso. FLT só no eixo de maior inércia: seção fechada pela Tabela G.1 (caixão:
  λ = Lb/r, λp = 0,13·E·√(J·A)/Mpl, λr = 2,00·E·√(J·A)/Mr, Mr = 0,7·fy·W, Mcr = 2,00·Cb·E·√(J·A)/λ); seção aberta
  (fora da Tabela G.1) pela curva da NBR 14762 9.8.2.2 com Mcr de Cw = 0 e o coeficiente de Wagner, sem
  plastificação (W·fy) — a favor da segurança.
- NBR 14762: MRd = χFLT·Wef·fy/γ, γ = 1,10 (9.8.2); χFLT = 1 (λ0 ≤ 0,6), 1,11·(1 − 0,278·λ0²) (até 1,336) ou
  1/λ0², λ0 = √(W·fy/Me); seção fechada Me = Cb·√(Ney·G·J). Wef = W·Aef/A se alguma parede tem λp > 0,673.
Interação: NBR 8800 5.5.1.2 (a/b); NBR 14762 9.9: NSd/NRd + MxSd/MxRd + MySd/MyRd ≤ 1,0. Tração: A·fy/γ.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache

from . import composto_elastico as CE
from .aisc360_16 import Resultado, cb

N14762 = "NBR 14762:2010"
N8800 = "NBR 8800:2008"
GAMA_14762 = {"c": 1.20, "b": 1.10, "t": 1.10}


def verificavel(s: dict) -> bool:
    """Seção General que é perfil composto (tem as partes)."""
    return str(s.get("Shape", "")) == "General" and bool(s.get("Composto"))


@lru_cache(maxsize=64)
def _dados_de(txt: str) -> dict:
    from ..perfil_composto import secao
    s = json.loads(txt)
    return secao("x", "A36", s["Composto"], opcoes=s.get("opcoes"))["CompostoDados"]


def dados(s: dict) -> dict | None:
    """CompostoDados da seção (perfil composto de antes de 20/dez: recalculado pelas partes)."""
    if not verificavel(s):
        return None
    d = s.get("CompostoDados")
    if isinstance(d, dict) and "paredes" in d:
        return d
    try:
        return _dados_de(json.dumps({"Composto": s["Composto"], "opcoes": d}, sort_keys=True))
    except (ValueError, KeyError, TypeError):
        return None


def _k(sec):
    return tuple(float(getattr(sec, k, 1.0) or 1.0) for k in ("kx", "ky", "kz"))


def centro(cd: dict) -> tuple[float, float, str | None]:
    """(x0, y0, aviso): o do usuário, o calculado (seção fechada) ou 0 com aviso."""
    if cd.get("x0") is not None or cd.get("y0") is not None:
        return float(cd.get("x0") or 0.0), float(cd.get("y0") or 0.0), None
    if cd.get("x0_calc") is not None:
        return float(cd["x0_calc"]), float(cd["y0_calc"]), None
    return 0.0, 0.0, ("centro de cisalhamento não calculado (seção aberta): x0 = y0 = 0 na flexo-torção — informe "
                      "x0, y0 no perfil composto")


def _chi(l0):
    return 0.658 ** (l0 ** 2) if l0 <= 1.5 else 0.877 / l0 ** 2


def _chi_flt(l0):
    if l0 <= 0.6:
        return 1.0
    return 1.11 * (1 - 0.278 * l0 ** 2) if l0 < 1.336 else 1 / l0 ** 2


def compressao(sec, E, G, fy, L, frio: bool, ga1: float = 1.10) -> tuple[float, dict]:
    cd = sec.composto
    kx, ky, kz = _k(sec)
    x0, y0, av = centro(cd)
    Ne, modo, dne = CE.ne(sec, E, G, kx * L, ky * L, kz * L, x0, y0)
    l0 = math.sqrt(sec.A * fy / Ne)
    det = {"Ne": Ne, "modo": modo, **dne, "L3": kx * L, "L2": ky * L, "Lz": kz * L}
    if av:
        det["aviso"] = av
    if frio:
        chi = _chi(l0)
        Aef = CE.area_efetiva_14762(cd["paredes"], sec.A, E, chi * fy)
        g = GAMA_14762["c"]
        det.update(lambda0=l0, chi=chi, Q=Aef / sec.A, Q_det=f"Aef = {Aef:.1f} mm² (9.2.2)", Aef=Aef, gama=g)
        return chi * Aef * fy / g, det
    Q, q_txt = CE.fator_q_8800(cd["paredes"], sec.A, E, fy)
    l0 = math.sqrt(Q * sec.A * fy / Ne)
    chi = _chi(l0)
    det.update(lambda0=l0, chi=chi, Q=Q, Q_det=q_txt, gama=ga1)
    return chi * Q * sec.A * fy / ga1, det


def _faixa(lam, lp, lr, Mpl, Mr, Mcr_fn, Cb):
    if lam <= lp:
        return Mpl
    if lam <= lr:
        return min(Cb * (Mpl - (Mpl - Mr) * (lam - lp) / (lr - lp)), Mpl)
    return min(Mcr_fn(lam), Mpl)


def flexao(sec, E, G, fy, L, Cb, eixo: str, frio: bool, ga1: float = 1.10) -> tuple[float, dict]:
    """MRd no eixo "3" (M3) ou "2" (M2), já dividido por γ."""
    cd = sec.composto
    Ia, Ib = (sec.Ix, sec.Iy) if eixo == "3" else (sec.Iy, sec.Ix)
    Z, W = (sec.Zx, sec.Sx) if eixo == "3" else (sec.Zy, sec.Sy)
    Lb = _k(sec)[2] * L
    fechada = bool(cd.get("fechada"))
    flt = Ia > Ib * 1.0001                                    # FLT só na flexão em torno do eixo de maior inércia
    det = {"Cb": Cb, "Lb": Lb, "W": W, "Z": Z, "FLT": flt}
    if flt:
        x0, y0, _ = centro(cd)
        v0 = y0 if eixo == "3" else x0
        beta = 0.0 if fechada else cd.get(f"wagner{eixo}", 0.0) / Ia - 2 * v0
        Me = CE.mcr(E, G, Ib, sec.J, Lb, Cb, fechada, beta)
        det.update(Me=Me, beta=beta)
    if frio:
        g = GAMA_14762["b"]
        Aef = CE.area_efetiva_14762(cd["paredes"], sec.A, E, fy)
        Wef = W * Aef / sec.A
        chi = 1.0
        if flt:
            det["lambda0_FLT"] = l0 = math.sqrt(Wef * fy / det["Me"])
            chi = _chi_flt(l0)
        det.update(eq="9.8.2.2 FLT" if chi < 1 else "9.8.2.1", chi_FLT=chi, Wef=Wef, gama=g)
        return chi * Wef * fy / g, det
    Mpl, lim = Z * fy, 1.5 * W * fy
    cand = {"5.4.2.2 (Z·fy)": Mpl, "5.4.2.2 (1,5·W·fy)": lim}
    if CE.esbeltas_8800(cd["paredes"], E, fy):
        cand["Anexo F (Q·W·fy, paredes esbeltas)"] = CE.fator_q_8800(cd["paredes"], sec.A, E, fy)[0] * W * fy
    if flt and fechada:
        rb = math.sqrt(Ib / sec.A)
        lam, ja = Lb / rb, math.sqrt(sec.J * sec.A)
        Mr = 0.7 * fy * W
        lp, lr = 0.13 * E * ja / Mpl, 2.00 * E * ja / Mr
        cand["G.2.1 FLT (caixão)"] = _faixa(lam, lp, lr, Mpl, Mr, lambda l_: 2.00 * Cb * E * ja / l_, Cb)
        det.update(lambda_FLT=lam, lp_FLT=lp, lr_FLT=lr, Mpl=Mpl)
    elif flt:
        det["lambda0_FLT"] = l0 = math.sqrt(W * fy / det["Me"])
        cand["FLT (seção aberta, curva 9.8.2.2 da NBR 14762)"] = _chi_flt(l0) * W * fy if l0 > 0.6 else Mpl
    k = min(cand, key=cand.get)
    det.update(eq=k, Mpl=Mpl, gama=ga1)
    return cand[k] / ga1, det


def _avisos(cd: dict, E, fy, frio) -> list[str]:
    av = []
    esb = CE.esbeltas_8800(cd["paredes"], E, fy)
    if esb:
        av.append("paredes acima do limite b/t (Tabela F.1): " + ", ".join(
            f"parte {p['parte'] + 1} {p['nome']} b/t = {p['b'] / p['t']:.1f}" for p in esb[:4])
            + " — flambagem local pela redução (Q / largura efetiva)")
    if cd.get("celulas") and not cd.get("fechada"):
        av.append("célula fechada sem a opção de solda contínua: J aberto (a favor da segurança)")
    return av


def verificar_barra(sec, E: float, nu: float, Fy: float, L: float, estacoes: dict, metodo: str = "",
                    ga1: float = 1.10, **_) -> Resultado:
    """Como nbr8800.verificar_barra, para o perfil composto (sec.composto = CompostoDados)."""
    G = E / (2 * (1 + nu))
    frio = bool(sec.composto.get("formado_frio"))
    norma = N14762 if frio else N8800
    Nc, dc = compressao(sec, E, G, Fy, L, frio, ga1)
    Nt = sec.A * Fy / (GAMA_14762["t"] if frio else ga1)
    avisos = _avisos(sec.composto, E, Fy, frio) + ([dc["aviso"]] if dc.get("aviso") else [])
    melhor = Resultado()
    for combo, pts in estacoes.items():
        Cb3, Cb2 = cb([(p["x"], p["M3"]) for p in pts], L), cb([(p["x"], p["M2"]) for p in pts], L)
        M3r, d3 = flexao(sec, E, G, Fy, L, Cb3, "3", frio, ga1)
        M2r, d2 = flexao(sec, E, G, Fy, L, Cb2, "2", frio, ga1)
        for p in pts:
            P = p["P"]
            N, NR = (-P, Nc) if P < 0 else (P, Nt)
            a = N / NR
            m = abs(p["M3"]) / M3r + abs(p["M2"]) / M2r
            if frio:
                r, eq = a + m, "NBR 14762 9.9"
            else:
                r, eq = (a + 8 / 9 * m, "5.5.1.2 a)") if a >= 0.2 else (a / 2 + m, "5.5.1.2 b)")
            if r > melhor.razao:
                melhor = Resultado(r, eq, p["x"], combo, {
                    "Pr": P, "Pc": NR * (-1 if P < 0 else 1), "Mrx": abs(p["M3"]), "Mcx": M3r, "Mry": abs(p["M2"]),
                    "Mcy": M2r, "Cb": Cb3, "gama_a1": ga1, "compressao": dc, "flexao_x": d3, "flexao_y": d2,
                    "norma_composto": norma, "avisos": avisos})
    return melhor


def preparar_lote(sec, E, nu, Fy, L, ga1: float = 1.10):
    """Lote da NBR 8800 (mesma interação 5.5.1.2 de nbr8800.razoes_lote): linha (0, Nc,Rd, Nt,Rd, M3Rd, M2Rd) por
    combinação (Cb de M3). None (norma inteira): NBR 14762 (soma linear) ou FLT em M2 (Cb de M2)."""
    if sec.composto.get("formado_frio") or sec.Iy > sec.Ix * 1.0001:
        return None
    G = E / (2 * (1 + nu))
    Nc, Nt = compressao(sec, E, G, Fy, L, False, ga1)[0], sec.A * Fy / ga1
    M2r = flexao(sec, E, G, Fy, L, 1.0, "2", False, ga1)[0]
    if not (Nc and Nt and M2r):
        return None

    def linha(combo, xs, m3s):
        M3r = flexao(sec, E, G, Fy, L, cb(list(zip(xs, m3s)), L), "3", False, ga1)[0]
        return (0.0, Nc, Nt, M3r, M2r) if M3r else None
    return None, linha
