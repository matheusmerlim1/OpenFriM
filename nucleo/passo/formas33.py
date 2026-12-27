"""Passo a passo resumido do T (Tee), da barra retangular maciça (Rectangular) e da dupla U (Double Channel) pela
AISC 360-16/22 — erros-33: as formas passaram a ser verificadas como o SAP2000 26 (nucleo/normas/aisc_tee e
aisc360_16); sem este módulo caíam nas contas do perfil I (passo/aisc.py) com a mesa e o r_ts errados.

Mostra as resistências que a verificação usa (as mesmas funções da norma), com a equação que governa cada uma."""
from __future__ import annotations

from nucleo.normas import aisc360_16 as A
from nucleo.passo.base import _eq, _fator_aisc, _n, _op_fator, _txt_valor

FORMAS = ("Tee", "Rectangular", "Double Channel")
TITULO = {"Tee": "perfil T (E3/E4/E7, F9, F6)", "Rectangular": "barra retangular maciça (E3, F11)",
          "Double Channel": "dupla U costas com costas (E3/E4/E7, F2/F3, F6)"}


def _capacidades(sec, E, Fy, L, Cb, edicao: int) -> list:
    """[(rótulo, chave, Pn ou Mn, equação)] pelas funções da verificação."""
    G = A.G_AISC
    if sec.forma == "Tee":
        from nucleo.normas import aisc_tee as T
        Pn, dc = T.compressao(sec, E, G, Fy, L)
        (Mt, dt), (Mc, dcx) = (T.flexao_x(sec, E, Fy, sec.kz * L, k) for k in (False, True))
        Mny, dy = T.flexao_y(sec, E, Fy, edicao, sec.kz * L, G)
        return [("P.n", "Pc_c", Pn, dc["modo"]), ("M.nx (alma tracionada)", "Mcx", Mt, dt["eq"]),
                ("M.nx (alma comprimida)", "Mcx_neg", Mc, dcx["eq"]), ("M.ny", "Mcy", Mny, dy["eq"])]
    Pn, dc = A.compressao(sec, E, G, Fy, L)
    Mnx, dx = A.flexao_forte(sec, E, G, Fy, sec.kz * L, Cb)
    Mny, dy = A.flexao_fraca(sec, E, Fy, edicao)
    return [("P.n", "Pc_c", Pn, dc["modo"]), ("M.nx", "Mcx", Mnx, dx["eq"]), ("M.ny", "Mcy", Mny, dy["eq"])]


def flambagem_formas(doc, sec, E, Fy, L, Cb, norma="AISC 360-16", metodo="ASD") -> dict:
    fator, txt_f, _, gm = _fator_aisc(norma, metodo)
    edicao = 22 if norma.endswith("22") else 16
    doc.par(f"Resistências do {TITULO[sec.forma]}, como o SAP2000 26. K = 1; Lc = comprimento destravado.",
            negrito=True)
    _eq(doc, f"L = {_n(L, 0)}'mm; C.b = {_n(Cb, 3)}")
    out = {"Pc_t": fator("t") * Fy * sec.A}
    _eq(doc, f"P.ct = F.y*A.g{_op_fator(metodo, gm, 't')} = {_n(Fy, 1)}*{_n(sec.A, 1)}{_op_fator(metodo, gm, 't')}"
             f"/1000 = {_n(out['Pc_t'] / 1e3, 2)}'kN", "  (D2-1)")
    for rot, chave, Rn, eq in _capacidades(sec, E, Fy, L, Cb, edicao):
        k = "c" if chave == "Pc_c" else "b"
        out[chave] = fator(k) * Rn
        un, esc = ("kN", 1e3) if k == "c" else ("kN*'m", 1e6)
        _eq(doc, f"{rot} = {_n(Rn / esc, 2)}'{un}; {rot.split()[0].replace('.n', '.c')} = {rot.split()[0]}"
                 f"{_op_fator(metodo, gm, k)} = {_n(out[chave] / esc, 2)}'{un}",
            f"  ({eq}; {txt_f}{_txt_valor(metodo, gm, k)})")
    return out
