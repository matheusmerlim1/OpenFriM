"""Seção de FIBRAS do OpenSees para a análise inelástica (nucleo/opensees.tcl, "inel2") — separada de opensees.py
(limite de 400 linhas por arquivo, 18/dez)."""
from __future__ import annotations

import numpy as np


def _num(v: float) -> str:
    return repr(float(v))


def _fibras(sid: int, mat: int, s_sap: dict, GJ: float, n: int = 8) -> list[str]:
    """Seção de fibras pelas dimensões do SAP (y = alma/altura = eixo 2 do SAP = y' do MASTAN2; z = mesas)."""
    forma = s_sap.get("Shape")
    L = [f"section Fiber {sid} -GJ {_num(GJ)} {{"]
    if forma == "I/Wide Flange":
        d, bf, tf, tw = s_sap["t3"], s_sap["t2"], s_sap["tf"], s_sap["tw"]
        h = d / 2 - tf
        L += [f"  patch rect {mat} 2 {n} {_num(h)} {_num(-bf / 2)} {_num(d / 2)} {_num(bf / 2)}",
              f"  patch rect {mat} 2 {n} {_num(-d / 2)} {_num(-bf / 2)} {_num(-h)} {_num(bf / 2)}",
              f"  patch rect {mat} {2 * n} 2 {_num(-h)} {_num(-tw / 2)} {_num(h)} {_num(tw / 2)}"]
    elif forma == "Channel":
        d, bf, tf, tw = s_sap["t3"], s_sap["t2"], s_sap["tf"], s_sap["tw"]
        h = d / 2 - tf
        # alma em z ∈ [0, tw], mesas de 0 a bf; centróide em z̄ → desloca para o centróide
        A_m, A_a = 2 * bf * tf, 2 * h * tw
        zb = (A_m * bf / 2 + A_a * tw / 2) / (A_m + A_a)
        L += [f"  patch rect {mat} 2 {n} {_num(h)} {_num(-zb)} {_num(d / 2)} {_num(bf - zb)}",
              f"  patch rect {mat} 2 {n} {_num(-d / 2)} {_num(-zb)} {_num(-h)} {_num(bf - zb)}",
              f"  patch rect {mat} {2 * n} 2 {_num(-h)} {_num(-zb)} {_num(h)} {_num(tw - zb)}"]
    elif forma == "Pipe":
        D, t = s_sap["t3"], s_sap["tw"]
        L += [f"  patch circ {mat} {4 * n} 2 0 0 {_num(D / 2 - t)} {_num(D / 2)} 0 360"]
    else:                                          # caixão, cantoneira, tê, perfis do SOLIDWORKS…: malha no contorno
        L += _fibras_contorno(mat, s_sap, 8 * n)
    L.append("}")
    return L


def _fibras_contorno(mat: int, s_sap: dict, n: int = 32) -> list[str]:
    """Fibras numa malha n × n (área de cada uma = área exata / nº de fibras) sobre o contorno real da seção (nucleo.perfil_3d.aneis), centradas no centroide."""
    from .perfil_3d import aneis
    from .perfis_sw import dentro
    rs = aneis(s_sap)
    tudo = np.vstack(rs)
    (zmin, ymin), (zmax, ymax) = tudo.min(axis=0), tudo.max(axis=0)
    dz, dy = (zmax - zmin) / n, (ymax - ymin) / n
    cel = [(zmin + (i + 0.5) * dz, ymin + (j + 0.5) * dy) for i in range(n) for j in range(n)]
    cel = [p for p in cel if sum(dentro(p, r) for r in rs) % 2]      # paridade: furos e vários externos (composto)
    if not cel:
        raise NotImplementedError(f"seção de fibras para '{s_sap.get('Shape')}'")
    zc, yc = np.mean(cel, axis=0)
    a = dz * dy
    if s_sap.get("Area"):                          # paredes finas: a malha erra a área por pouco — acerta pela exata
        a = float(s_sap["Area"]) / len(cel)
    return [f"  fiber {_num(y - yc)} {_num(z - zc)} {_num(a)} {mat}" for z, y in cel]
