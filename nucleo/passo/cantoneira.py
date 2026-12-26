"""Passo a passo da cantoneira simples (Shape "Angle") pela AISC 360-16/-22 e DNV-OS-C101 — os números da
verificação (nucleo/normas/aisc_cantoneira, guardados em detalhes): compressão E3/E4 no eixo principal fraco e
flexão F10 nos eixos principais w (maior) e z (menor).

25/dez: a cantoneira caía nas contas do perfil I (passo/aisc.py) — Cw = 0 dava r_ts = 0 e divisão por zero; a
memória de toda treliça de cantoneiras saía com "(detalhe não disponível: float division by zero)"."""
from __future__ import annotations

from nucleo.passo.base import _eq, _fator_aisc, _n, _op_fator, _txt_valor

ROTULO_F10 = {"F10-1": "escoamento, Mn = 1,5·My", "F10-2": "flambagem lateral, Mcr ≥ My",
              "F10-3": "flambagem lateral, Mcr < My", "F10-6": "flambagem local da aba não compacta",
              "F10-7": "flambagem local da aba esbelta"}
# o S do My que entra no Mn (erros-21: na 360-16 de abas iguais o texto mostrava S até a ponta externa da aba)
NOTA_S = {"extrema": "  (S até a fibra extrema no eixo principal)",
          "meia": "  (S até a ponta da aba na meia espessura, como o SAP2000)",
          "geometrico": "  (S do eixo geométrico, como o SAP2000)"}


def flambagem_cantoneira(doc, sec, E, Fy, L, d: dict, norma="AISC 360-16", metodo="ASD") -> dict:
    fator, txt_f, _, gm = _fator_aisc(norma, metodo)
    out = {}
    c = d.get("compressao") or {}
    doc.par("1. Compressão — flambagem no eixo principal fraco z (E3) e flexo-torção (E4), como o SAP2000.",
            negrito=True)
    if c:
        _eq(doc, f"L.c/r.z = {_n(c['KL/r'], 1)}", f"  ({c.get('modo', 'E3')})")
        _eq(doc, f"F.e = pi^2*E/(L.c/r)^2 = {_n(c['Fe'], 1)}'MPa")
        if Fy / c["Fe"] <= 2.25:
            _eq(doc, f"F.cr = 0.658^(F.y/F.e)*F.y = 0.658^({_n(Fy, 1)}/{_n(c['Fe'], 1)})*{_n(Fy, 1)} = "
                     f"{_n(c['Fcr'], 1)}'MPa", "  (E3-2)")
        else:
            _eq(doc, f"F.cr = 0.877*F.e = {_n(c['Fcr'], 1)}'MPa", "  (E3-3)")
        Pn = c["Fcr"] * c["Ae"]
        _eq(doc, f"P.n = F.cr*A.e = {_n(c['Fcr'], 1)}*{_n(c['Ae'], 1)}/1000 = {_n(Pn / 1e3, 2)}'kN",
            "  (E3-1 / E7-1)")
        out["Pc_c"] = fator("c") * Pn
        _eq(doc, f"P.c = P.n{_op_fator(metodo, gm, 'c')} = {_n(out['Pc_c'] / 1e3, 2)}'kN",
            f"  (Pn {txt_f}{_txt_valor(metodo, gm, 'c')})")
    out["Pc_t"] = fator("t") * Fy * sec.A
    doc.par("Tração (D2-1, escoamento da seção bruta):")
    _eq(doc, f"P.ct = F.y*A.g{_op_fator(metodo, gm, 't')} = {_n(Fy, 1)}*{_n(sec.A, 1)}{_op_fator(metodo, gm, 't')}"
             f"/1000 = {_n(out['Pc_t'] / 1e3, 2)}'kN")
    for k, (chave, nome, simb) in enumerate((("flexao_x", "maior w", "w"), ("flexao_y", "menor z", "z")), 2):
        f = d.get(chave)
        if not f:
            continue
        doc.par(f"{k}. Flexão no eixo principal {nome} (F10).", negrito=True)
        _eq(doc, f"M.y = F.y*S.{simb} = {_n(Fy, 1)}*{_n(f['S'], 0)}/10^6 = {_n(f['My'] / 1e6, 2)}'kN*'m",
            NOTA_S.get(f.get("S_ref"), NOTA_S["extrema"]))
        if f.get("Mcr"):
            _eq(doc, f"M.cr = {_n(f['Mcr'] / 1e6, 2)}'kN*'m", "  (momento crítico elástico, como o SAP2000)")
        Mc = d.get("Mcx" if chave == "flexao_x" else "Mcy")
        if Mc:
            Mn = Mc / fator("b")
            _eq(doc, f"M.n = {_n(Mn / 1e6, 2)}'kN*'m", f"  ({f['eq']}: {ROTULO_F10.get(f['eq'], '')})")
            _eq(doc, f"M.c{simb} = M.n{_op_fator(metodo, gm, 'b')} = {_n(Mc / 1e6, 2)}'kN*'m",
                f"  (Mn {txt_f}{_txt_valor(metodo, gm, 'b')})")
            out["Mcx" if chave == "flexao_x" else "Mcy"] = Mc
    return out
