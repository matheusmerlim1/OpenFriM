"""Passo a passo do perfil composto (seção General com as partes) pela NBR 8800 ou NBR 14762 — as mesmas contas de
nucleo.normas.composto, escritas com os números (20/dez)."""
from __future__ import annotations

from nucleo.normas import composto as C
from nucleo.passo.base import _eq, _n


def flambagem_composto(doc, sec, E, nu, fy, L, Cb, ga1=1.10) -> dict:
    G = E / (2 * (1 + nu))
    cd = sec.composto
    frio = bool(cd.get("formado_frio"))
    norma = C.N14762 if frio else C.N8800
    Nc, dc = C.compressao(sec, E, G, fy, L, frio, ga1)
    out = {"Pc_c": Nc}
    doc.par(f"1. Compressão — perfil composto ({norma}); Ne pela flexo-torção com Cw = 0.", negrito=True)
    _eq(doc, f"J = {_n(sec.J, 0)}'mm^4", "  (seção fechada: Bredt)" if cd.get("fechada") else "  (soma das partes)")
    _eq(doc, f"x.0 = {_n(dc['x0'], 2)}'mm; y.0 = {_n(dc['y0'], 2)}'mm", "  (centro de cisalhamento − centroide)")
    _eq(doc, f"N.e3 = pi^2*E*I.33/L.3^2 = pi^2*{_n(E, 0)}*{_n(sec.Ix, 0)}/{_n(dc['L3'], 0)}^2 = "
             f"{_n(dc['Ne1'] / 1e3, 1)}'kN" if not dc.get("eixos_girados") else f"N.e1 = {_n(dc['Ne1'] / 1e3, 1)}'kN")
    _eq(doc, f"N.e2 = pi^2*E*I.22/L.2^2 = pi^2*{_n(E, 0)}*{_n(sec.Iy, 0)}/{_n(dc['L2'], 0)}^2 = "
             f"{_n(dc['Ne2'] / 1e3, 1)}'kN" if not dc.get("eixos_girados") else f"N.e2 = {_n(dc['Ne2'] / 1e3, 1)}'kN")
    _eq(doc, f"r.0 = sqrt((I.33 + I.22)/A + x.0^2 + y.0^2) = {_n(dc['r0'], 2)}'mm")
    _eq(doc, f"N.ez = G*J/r.0^2 = {_n(G, 0)}*{_n(sec.J, 0)}/{_n(dc['r0'], 2)}^2 = {_n(dc['Nez'] / 1e3, 1)}'kN")
    _eq(doc, f"N.e = {_n(dc['Ne'] / 1e3, 1)}'kN", f"  (menor raiz da equação de flexo-torção → {dc['modo']})")
    if frio:
        _eq(doc, f"lambda.0 = sqrt(A*f.y/N.e) = {_n(dc['lambda0'], 3)}; chi = {_n(dc['chi'], 4)}", "  (9.7.2)")
        _eq(doc, f"A.ef = {_n(dc['Aef'], 1)}'mm^2", "  (9.2.2, largura efetiva com σ = χ·fy)")
        _eq(doc, f"N.cRd = chi*A.ef*f.y/gamma = {_n(dc['chi'], 4)}*{_n(dc['Aef'], 1)}*{_n(fy, 1)}/(1.2*1000) = "
                 f"{_n(Nc / 1e3, 2)}'kN", "  (9.7.2, γ = 1,20)")
        out["Pc_t"] = sec.A * fy / C.GAMA_14762["t"]
    else:
        _eq(doc, f"Q = {_n(dc['Q'], 3)}", f"  (Anexo F: {dc['Q_det'].replace('.', ',')})")
        _eq(doc, f"lambda.0 = sqrt(Q*A.g*f.y/N.e) = {_n(dc['lambda0'], 3)}; chi = {_n(dc['chi'], 4)}", "  (5.3.3)")
        _eq(doc, f"N.cRd = chi*Q*A.g*f.y/gamma.a1 = {_n(dc['chi'], 4)}*{_n(dc['Q'], 3)}*{_n(sec.A, 1)}*{_n(fy, 1)}/"
                 f"({_n(ga1, 2)}*1000) = {_n(Nc / 1e3, 2)}'kN", "  (5.3.2)")
        out["Pc_t"] = sec.A * fy / ga1
    for k, (eixo, nome) in enumerate((("3", "x"), ("2", "y"))):
        M, d = C.flexao(sec, E, G, fy, L, Cb, eixo, frio, ga1)
        doc.par(f"{k + 2}. Momento fletor em torno do eixo {eixo} (M{eixo}{eixo}).", negrito=True)
        if d.get("Me"):
            _eq(doc, f"M.e = {_n(d['Me'] / 1e6, 2)}'kN*'m", "  (FLT, Cw = 0" + (", seção fechada)" if
                                                                               cd.get("fechada") else ")"))
        if frio:
            _eq(doc, f"M.{nome}Rd = chi.FLT*W.ef*f.y/gamma = {_n(d['chi_FLT'], 3)}*{_n(d['Wef'], 0)}*{_n(fy, 1)}/"
                     f"(1.1*10^6) = {_n(M / 1e6, 3)}'kN*'m", f"  ({d['eq']}, γ = 1,10)")
        else:
            _eq(doc, f"Z*f.y = {_n(d['Z'] * fy / 1e6, 3)}'kN*'m; 1.5*W*f.y = {_n(1.5 * d['W'] * fy / 1e6, 3)}'kN*'m")
            _eq(doc, f"M.{nome}Rd = {_n(M * ga1 / 1e6, 3)}/{_n(ga1, 2)} = {_n(M / 1e6, 3)}'kN*'m", f"  ({d['eq']})")
        out["Mcx" if eixo == "3" else "Mcy"] = M
    return out
