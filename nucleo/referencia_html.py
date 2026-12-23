"""HTML da Referência (aba 7): equações no formato da memória (SMath: F.y, sqrt, pi, 'MPa) em HTML com
subscrito/sobrescrito (eq_html) e o documento HTML com títulos, parágrafos, itens, equações e tabelas (DocHtml) — saiu
de nucleo/referencia.py, que tinha 393 linhas (rodada 9 de organização); nucleo.referencia reexporta os nomes."""
from __future__ import annotations

import html
import re


# ---- equações no formato da memória (SMath: F.y, sqrt, pi, 'MPa) → HTML -----------------------------------------
_GREGO = {"alpha": "α", "beta": "β", "gamma": "γ", "lambda": "λ", "chi": "χ", "pi": "π", "phi": "φ", "Omega": "Ω",
          "psi": "ψ", "delta": "δ", "sigma": "σ", "tau": "τ", "nu": "ν"}


def eq_html(expr: str) -> str:
    """'F.cr = 0.658^(F.y/F.e)*F.y' → F<sub>cr</sub> = 0,658<sup>(F<sub>y</sub>/F<sub>e</sub>)</sup>·F<sub>y</sub>."""
    s = html.escape(expr)
    s = s.replace("&#x27;kN*&#x27;m", " kN·m").replace("&#x27;", " ")
    s = s.replace("sqrt(", "√(").replace("&lt;=", "≤").replace("&gt;=", "≥")
    for k, g in _GREGO.items():
        s = re.sub(rf"\b{k}\b", g, s)
    s = re.sub(r"(?<![\w.])([^\W\d_]+)\.([A-Za-z0-9]+)", r"\1<sub>\2</sub>", s)   # F.y → Fy
    s = re.sub(r"\^\(([^()]*(?:\([^()]*\)[^()]*)*)\)", r"<sup>(\1)</sup>", s)                 # ^(...) → expoente
    s = re.sub(r"\^([\w.]+)", r"<sup>\1</sup>", s)
    s = s.replace("*", "·")
    s = re.sub(r"(?<=\d)\.(?=\d)", ",", s)                                                     # 0.658 → 0,658
    return s


class DocHtml:
    """Mesma interface de memoria_mc._Doc (par, eq, item, titulo, tabela) gravando HTML."""

    def __init__(self):
        self.partes: list[str] = []

    def titulo(self, texto, nivel=1):
        self.partes.append(f"<h{nivel + 1}>{html.escape(texto)}</h{nivel + 1}>")

    def par(self, texto="", negrito=False, italico=False):
        t = html.escape(texto)
        if negrito:
            t = f"<b>{t}</b>"
        if italico:
            t = f"<i>{t}</i>"
        self.partes.append(f"<p>{t}</p>")

    def item(self, texto):
        self.partes.append(f"<ul><li>{html.escape(texto)}</li></ul>")

    def eq(self, expr, sufixo=""):
        self.partes.append(f'<p class="eq">{eq_html(expr)}<span class="item">{html.escape(sufixo)}</span></p>')

    def tabela(self, titulo, cab, linhas, larg=None, fonte=8):
        h = [f"<p><b>{html.escape(titulo)}</b></p><table><tr>"]
        h += [f"<th>{html.escape(str(c))}</th>" for c in cab]
        h.append("</tr>")
        for lin in linhas:
            h.append("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in lin) + "</tr>")
        h.append("</table>")
        self.partes.append("".join(h))

    def html(self, titulo: str) -> str:
        return (f"<html><head><style>{CSS}</style></head><body><h1>{html.escape(titulo)}</h1>"
                + "\n".join(self.partes) + "</body></html>")


CSS = ("body{font-family:Segoe UI,Arial;font-size:10pt} h1{font-size:15pt} h2{font-size:12.5pt;margin-top:14px} "
       "h3{font-size:11pt} p.eq{font-family:Cambria Math,Times New Roman,serif;font-size:11pt;margin-left:18px} "
       "span.item{color:#607d8b;font-family:Segoe UI,Arial;font-size:9pt} table{border-collapse:collapse} "
       "th,td{border:1px solid #90a4ae;padding:2px 6px} th{background:#eceff1}")
