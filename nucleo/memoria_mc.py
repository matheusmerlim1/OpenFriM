"""Memória de cálculo completa (.docx), no formato das memórias de cálculo da equipe (MC/FDOC: capa, listas, sumário,
introdução, referências, metodologia, materiais, seções, condições de contorno, modelo, carregamentos, combinações,
resultados, verificação pela norma com as fórmulas desenvolvidas, deformações, reações, conclusão e apêndices).

As fórmulas saem como equações do Word (nucleo/equacao_word), com os valores substituídos — como as folhas de
verificação do SAP2000 e as memórias feitas à mão. As figuras vêm prontas da interface (`figuras`), cada uma com a
sua legenda numerada (campo SEQ do Word: a Lista de figuras se monta sozinha ao abrir).
"""
from __future__ import annotations

import datetime as _dt
import math
from pathlib import Path

import numpy as np

from .equacao_word import bloco, eq
from .memoria import br
from .projeto import ANALISES, Projeto, _props_tensao
from .relatorio_analise import tem as _tem

GDL = ("U1", "U2", "U3", "R1", "R2", "R3")
APOIOS = {(True,) * 6: "Engaste", (True, True, True, False, False, False): "Rótula (fixo)",
          (True, True, True, True, False, False): "Garfo", (False, False, True, False, False, False): "Rolete Z"}
G_ACEL = 9.80665


# ---- dados que o relatório usa ----------------------------------------------------------------------------------
def nome_apoio(r) -> str:
    r = tuple(bool(x) for x in r)
    return APOIOS.get(r) or "Restrito em " + " ".join(g for g, x in zip(GDL, r) if x)


def comprimento(m, f) -> float:
    b = m.barras[f]
    return float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))


def resultantes_padrao(m, p) -> np.ndarray:
    """(Fx, Fy, Fz) total do padrão em kN (peso próprio, forças nos nós, distribuídas, pontuais e de área)."""
    pad = m.padroes[p]
    F = np.zeros(3)
    if pad.peso_proprio:
        for f, b in m.barras.items():
            s = m.secoes[b["secao"]]
            g = m.materiais.get(s.get("Material"), {}).get("gama", 0.0)
            F[2] -= pad.peso_proprio * float(s.get("Area", 0.0)) * comprimento(m, f) * g
    for _, v in pad.nos:
        F += np.asarray(v[:3], float)
    for c in pad.barras:
        for a, b, qa, qb in c.trechos:
            F += np.asarray(c.direcao, float) * (b - a) * (qa + qb) / 2
    for c in pad.pontos:
        F += np.asarray(c.direcao, float) * float(c.P)
    for c in getattr(pad, "areas", []):                      # cargas de área: q (N/mm²) × área (mm²)
        if c.area in m.areas:
            from .areas import area_poligono
            A = area_poligono(np.array([m.juntas[j] for j in m.areas[c.area]["nos"]]))
            F += np.asarray(c.direcao, float) * float(c.q) * A
    return F / 1e3


def flechas(proj: Projeto, rod, passo: int = -1) -> dict:
    """Flecha relativa de cada barra: maior deslocamento perpendicular ao eixo, descontada a reta entre as pontas
    (Δ = δ − interpolação de δi e δj, como a 'deformação diferencial' das memórias). {barra: (Δ mm, L mm, x mm)}."""
    g = proj.geometria(rod.combo)
    D = proj.deslocamentos_sap(rod, passo)[:, :3]
    P = np.asarray(g["pontos"], float)
    m = proj.sap
    out = {}
    for f, b in m.barras.items():
        els = [e for e in range(len(g["barra"])) if int(g["barra"][e]) == f]
        if not els:
            continue
        nos = sorted({int(n) for e in els for n in g["elementos"][e]})
        pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
        L = float(np.linalg.norm(pj - pi))
        if L < 1e-6:
            continue
        u = (pj - pi) / L
        ini = min(nos, key=lambda n: np.linalg.norm(P[n] - P[nos[0]]))
        t_de = {n: float(np.clip((P[n] - P[ini]) @ u / L, 0, 1)) for n in nos}
        ni = min(nos, key=lambda n: t_de[n])
        nj = max(nos, key=lambda n: t_de[n])
        melhor = (0.0, L, 0.0)
        for n in nos:
            t = t_de[n]
            rel = D[n] - ((1 - t) * D[ni] + t * D[nj])
            rel = rel - (rel @ u) * u                          # só a parte perpendicular ao eixo
            d = float(np.linalg.norm(rel))
            if d > melhor[0]:
                melhor = (d, L, t * L)
        out[f] = melhor
    return out


# ---- formatação do Word --------------------------------------------------------------------------------------------
class _Doc:
    def __init__(self, titulo_doc: str, numero: str):
        import docx
        from docx.shared import Cm, Pt
        self.d = docx.Document()
        st = self.d.styles["Normal"]
        st.font.name = "Arial"
        st.font.size = Pt(10)
        st.paragraph_format.space_after = Pt(4)
        for s in self.d.sections:
            s.left_margin, s.right_margin = Cm(2.5), Cm(2.0)
            s.top_margin, s.bottom_margin = Cm(2.0), Cm(2.0)
        self.n_fig = self.n_tab = 0
        self.titulo_doc, self.numero = titulo_doc, numero
        self._campos_ao_abrir()

    def _campos_ao_abrir(self):
        """Word atualiza sumário, listas e Folha X de Y ao abrir (pergunta uma vez)."""
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        st = self.d.settings.element
        el = OxmlElement("w:updateFields")
        el.set(qn("w:val"), "true")
        st.append(el)

    def campo(self, paragrafo, codigo: str, texto: str = ""):
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        r = paragrafo.add_run()
        for tipo, val in (("begin", None), ("instr", codigo), ("separate", None), ("texto", texto), ("end", None)):
            if tipo == "instr":
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = f" {val} "
                r._r.append(el)
            elif tipo == "texto":
                t = OxmlElement("w:t")
                t.text = val or "(atualize: F9)"
                r._r.append(t)
            else:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), tipo)
                r._r.append(el)
        return r

    def cabecalho(self):
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        sec = self.d.sections[0]
        h = sec.header.paragraphs[0]
        h.text = f"MEMÓRIA DE CÁLCULO   {self.numero}"
        h.runs[0].bold = True
        h2 = sec.header.add_paragraph(self.titulo_doc)
        h2.runs[0].font.size = h.runs[0].font.size
        f = sec.footer.paragraphs[0]
        f.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        f.add_run("Folha ")
        self.campo(f, "PAGE", "1")
        f.add_run(" de ")
        self.campo(f, "NUMPAGES", "1")

    def titulo(self, texto, nivel=1):
        return self.d.add_heading(texto, nivel)

    def par(self, texto="", negrito=False, italico=False):
        p = self.d.add_paragraph()
        if texto:
            r = p.add_run(texto)
            r.bold, r.italic = negrito, italico
        return p

    def item(self, texto):
        return self.d.add_paragraph(texto, style="List Bullet")

    def eq(self, expr, sufixo=""):
        return bloco(self.d, expr, sufixo)

    def legenda(self, tipo: str, texto: str):
        """'Figura n – texto' / 'Tabela n – texto' com campo SEQ (para as listas automáticas)."""
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        p = self.d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if tipo == "Figura":
            self.n_fig += 1
            n = self.n_fig
        else:
            self.n_tab += 1
            n = self.n_tab
        r = p.add_run(f"{tipo} ")
        r.bold = True
        self.campo(p, f"SEQ {tipo} \\* ARABIC", str(n)).bold = True
        p.add_run(f" – {texto}")
        try:
            p.style = self.d.styles["Caption"]
        except KeyError:
            pass
        return n

    def figura(self, arq, texto, largura_cm=15.5):
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.shared import Cm
        if not arq or not Path(arq).exists():
            return None
        p = self.d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(arq), width=Cm(largura_cm))
        return self.legenda("Figura", texto)

    def tabela(self, titulo, cab, linhas, larg=None, fonte=8):
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from docx.shared import Cm, Pt
        self.legenda("Tabela", titulo)
        t = self.d.add_table(rows=1 + len(linhas), cols=len(cab))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, lin in enumerate([cab] + linhas):
            for j, v in enumerate(lin):
                c = t.cell(i, j)
                if larg:
                    c.width = Cm(larg[j])
                r = c.paragraphs[0].add_run(str(v))
                r.font.size = Pt(fonte)
                r.bold = i == 0
        self.d.add_paragraph()
        return t

    def quebra(self):
        from docx.enum.text import WD_BREAK
        self.d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ---- fórmulas desenvolvidas de cada norma -----------------------------------------------------------------------
def _n(v, casas=3):
    """Número para a equação (ponto decimal; o conversor troca por vírgula)."""
    if v is None or not math.isfinite(v):
        return "0"
    if v and abs(v) < 10 ** (3 - casas):              # valor pequeno: pelo menos 4 algarismos significativos
        casas = min(8, 3 - math.floor(math.log10(abs(v))))
    s = f"{v:.{casas}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


EQ_GERAIS = {
    "AISC ASD 1989": [
        ("Tração (D1)", "F.t = 0.60*F.y"),
        ("Compressão (E2), K = 1", "C.c = sqrt(2*pi^2*E/F.y)"),
        ("KL/r < Cc (E2-1)", "F.a = (1 - (K*L/r)^2/(2*C.c^2))*F.y/(5/3 + 3/8*(K*L/r)/C.c - (K*L/r)^3/(8*C.c^3))"),
        ("KL/r ≥ Cc (E2-2)", "F.a = 12*pi^2*E/(23*(K*L/r)^2)"),
        ("Flexão, perfil compacto e Lb ≤ Lc (F1-1)", "F.bx = 0.66*F.y"),
        ("Lb > Lc (F1-6/F1-7/F1-8)", "F.bx = 12000*C.b/(L.b*d/A.f) <= 0.60*F.y"),
        ("Eixo de menor inércia (F2-1)", "F.by = 0.75*F.y"),
        ("Tensões atuantes", "f.a = P/A"),
        ("", "f.bx = M.3/S.x"),
        ("", "f.by = M.2/S.y"),
        ("Euler com coeficiente de segurança", "F.e' = 12*pi^2*E/(23*(K*L.b/r.b)^2)"),
        ("Interação (H1-1), fa/Fa > 0,15",
         "f.a/F.a + C.m*f.bx/((1 - f.a/F.ex')*F.bx) + C.m*f.by/((1 - f.a/F.ey')*F.by) <= 1"),
        ("Interação (H1-2)", "f.a/(0.60*F.y) + f.bx/F.bx + f.by/F.by <= 1"),
        ("Interação (H1-3), fa/Fa ≤ 0,15", "f.a/F.a + f.bx/F.bx + f.by/F.by <= 1"),
        ("Tração + flexão (H2-1)", "f.a/F.t + f.bx/F.bx + f.by/F.by <= 1"),
    ],
    "AISC 360": [
        ("Compressão (E3), K = 1", "F.e = pi^2*E/(L.c/r)^2"),
        ("F_y/F_e ≤ 2,25 (E3-2)", "F.cr = 0.658^(F.y/F.e)*F.y"),
        ("F_y/F_e > 2,25 (E3-3)", "F.cr = 0.877*F.e"),
        ("", "P.n = F.cr*A.e"),
        ("Tração (D2-1)", "P.n = F.y*A.g"),
        ("Flexão — escoamento (F2-1)", "M.p = F.y*Z.x"),
        ("Comprimentos limites", "L.p = 1.76*r.y*sqrt(E/F.y)"),
        ("", "L.r = 1.95*r.ts*E/(0.7*F.y)*sqrt(J*c/(S.x*h.0) + sqrt((J*c/(S.x*h.0))^2 + 6.76*(0.7*F.y/E)^2))"),
        ("FLT, Lp < Lb ≤ Lr (F2-2)", "M.n = C.b*(M.p - (M.p - 0.7*F.y*S.x)*(L.b - L.p)/(L.r - L.p)) <= M.p"),
        ("Cb (F1-1)", "C.b = 12.5*M.max/(2.5*M.max + 3*M.A + 4*M.B + 3*M.C)"),
        ("Interação (H1-1a), Pr/Pc ≥ 0,2", "P.r/P.c + 8/9*(M.rx/M.cx + M.ry/M.cy) <= 1"),
        ("Interação (H1-1b), Pr/Pc < 0,2", "P.r/(2*P.c) + (M.rx/M.cx + M.ry/M.cy) <= 1"),
    ],
    "NBR 8800:2008": [
        ("Tração (5.2.2)", "N.tRd = A.g*f.y/gamma.a1"),
        ("Compressão (5.3.2)", "N.cRd = chi*Q*A.g*f.y/gamma.a1"),
        ("Índice de esbeltez reduzido (5.3.3.2)", "lambda.0 = sqrt(Q*A.g*f.y/N.e)"),
        ("λ0 ≤ 1,5", "chi = 0.658^(lambda.0^2)"),
        ("λ0 > 1,5", "chi = 0.877/lambda.0^2"),
        ("Flambagem elástica (Anexo E)", "N.ex = pi^2*E*I.x/(K.x*L.x)^2"),
        ("Momento resistente (Anexo G)", "M.Rd = M.pl/gamma.a1 = Z*f.y/gamma.a1 <= 1.5*W*f.y/gamma.a1"),
        ("Interação (5.5.1.2 a), NSd/NRd ≥ 0,2", "N.Sd/N.Rd + 8/9*(M.xSd/M.xRd + M.ySd/M.yRd) <= 1"),
        ("Interação (5.5.1.2 b), NSd/NRd < 0,2", "N.Sd/(2*N.Rd) + (M.xSd/M.xRd + M.ySd/M.yRd) <= 1"),
    ],
}
EQ_GERAIS["API RP 2A-WSD"] = EQ_GERAIS["AISC ASD 1989"] + [
    ("Tubos (6.3.2.1, eq. 6.20)", "f.a/F.a + C.m*sqrt(f.bx^2 + f.by^2)/((1 - f.a/F.e')*F.b) <= 1")]
EQ_GERAIS["AISC 360-16"] = EQ_GERAIS["AISC 360-22"] = EQ_GERAIS["AISC 360"]
EQ_GERAIS["DNV-OS-C101 (LRFD)"] = EQ_GERAIS["AISC 360"] + [
    ("Resistência de cálculo (Sec.2 1.3.3.3)", "R.d = R.k/gamma.M")]


def _secao_norma(s):
    from .normas.aisc360_16 import Secao
    return Secao.do_sap(s)


def detalhe_barra(doc: _Doc, proj: Projeto, f: int, r: dict):
    """Verificação desenvolvida da barra (a mais solicitada de cada seção), com os valores substituídos."""
    m = proj.sap
    b = m.barras[f]
    s = m.secoes[b["secao"]]
    mat = m.materiais[s["Material"]]
    E, Fy, nu = mat["E"], mat["Fy"], mat.get("nu", 0.3)
    sec = _secao_norma(s)
    L = r["L"]
    d = r["detalhes"]
    norma = r.get("norma", "")
    doc.par(f"Barra {f} — {b['secao']} ({s['Material']}), L = {br(L, 0)} mm; combinação {r['combo']}, estação "
            f"{br(r['estacao'], 0)} mm; equação determinante {r['eq']}.", negrito=True)
    doc.eq(f"E = {_n(E, 0)}'MPa")
    doc.eq(f"F.y = {_n(Fy, 1)}'MPa")
    doc.eq(f"A = {_n(sec.A, 1)}'mm^2")
    doc.eq(f"S.x = {_n(sec.Sx, 0)}'mm^3")
    doc.eq(f"S.y = {_n(sec.Sy, 0)}'mm^3")
    doc.eq(f"r.x = sqrt(I.x/A) = sqrt({_n(sec.Ix, 0)}/{_n(sec.A, 1)}) = {_n(sec.rx, 2)}'mm")
    doc.eq(f"r.y = sqrt(I.y/A) = sqrt({_n(sec.Iy, 0)}/{_n(sec.A, 1)}) = {_n(sec.ry, 2)}'mm")
    if norma in ("AISC ASD 1989", "API RP 2A-WSD"):
        _detalhe_asd(doc, sec, E, Fy, L, r, d)
    elif norma == "NBR 8800:2008":
        _detalhe_nbr(doc, sec, E, Fy, nu, L, r, d)
    else:
        _detalhe_aisc360(doc, sec, E, Fy, L, r, d, norma)
    ok = r["razao"] <= 1.0
    doc.par(f"Razão {br(r['razao'], 3)} {'≤' if ok else '>'} 1,00 → {'ATENDE' if ok else 'NÃO ATENDE'}.",
            negrito=True)


def _detalhe_asd(doc, sec, E, Fy, L, r, d):
    k = 4 / 3 if d.get("acrescimo_1_3") else 1.0
    rmin = min(sec.rx, sec.ry)
    klr = L / rmin
    Cc = math.sqrt(2 * math.pi ** 2 * E / Fy)
    doc.par("Compressão — AISC ASD E2 (K = 1):")
    doc.eq(f"K*L/r = {_n(L, 0)}/{_n(rmin, 2)} = {_n(klr, 1)}")
    doc.eq(f"C.c = sqrt(2*pi^2*E/F.y) = sqrt(2*pi^2*{_n(E, 0)}/{_n(Fy, 1)}) = {_n(Cc, 1)}")
    Fa = d["Fa"] / k
    if d.get("eq_Fa") == "E2-1":
        doc.eq(f"F.a = (1 - {_n(klr, 1)}^2/(2*{_n(Cc, 1)}^2))*{_n(Fy, 1)}/(5/3 + 3/8*{_n(klr, 1)}/{_n(Cc, 1)} - "
               f"{_n(klr, 1)}^3/(8*{_n(Cc, 1)}^3)) = {_n(Fa, 1)}'MPa", "  (E2-1)")
    else:
        doc.eq(f"F.a = 12*pi^2*{_n(E, 0)}/(23*{_n(klr, 1)}^2) = {_n(Fa, 1)}'MPa", "  (E2-2)")
    doc.par(f"Flexão — Fbx pela {d.get('eq_Fbx', '')} (Cb = {br(d.get('Cb', 1), 2)}), Fby pela {d.get('eq_Fby', '')}:")
    doc.eq(f"F.bx = {_n(d['Fbx'] / k, 1)}'MPa")
    doc.eq(f"F.by = {_n(d['Fby'] / k, 1)}'MPa")
    if k > 1:
        doc.par("Combinação com carga ambiental: tensões admissíveis × 4/3 (A5.2 / API 6.1.2):")
        doc.eq(f"F.a = 4/3*{_n(Fa, 1)} = {_n(d['Fa'], 1)}'MPa")
        doc.eq(f"F.bx = 4/3*{_n(d['Fbx'] / k, 1)} = {_n(d['Fbx'], 1)}'MPa")
        doc.eq(f"F.by = 4/3*{_n(d['Fby'] / k, 1)} = {_n(d['Fby'], 1)}'MPa")
    fa, fbx, fby = abs(d["fa"]), d["fbx"], d["fby"]
    doc.par("Tensões atuantes:")
    doc.eq(f"f.a = P/A = {_n(fa * sec.A / 1e3, 2)}*1000/{_n(sec.A, 1)} = {_n(fa, 2)}'MPa",
           "  (compressão)" if d["fa"] < 0 else "  (tração)")
    doc.eq(f"f.bx = M.3/S.x = {_n(fbx * sec.Sx / 1e6, 3)}*10^6/{_n(sec.Sx, 0)} = {_n(fbx, 2)}'MPa")
    doc.eq(f"f.by = M.2/S.y = {_n(fby * sec.Sy / 1e6, 3)}*10^6/{_n(sec.Sy, 0)} = {_n(fby, 2)}'MPa")
    Fa_, Fbx_, Fby_, cm = d["Fa"], d["Fbx"], d["Fby"], d.get("Cm", 0.85)
    eqn = r["eq"]
    kk = "*4/3" if k > 1 else ""          # o símbolo vem antes: o SMath refaz a razão com os valores da folha
    if eqn == "H1-1":
        Fex = 12 * math.pi ** 2 * E / (23 * (L / sec.rx) ** 2) * k
        Fey = 12 * math.pi ** 2 * E / (23 * (L / sec.ry) ** 2) * k
        doc.eq(f"F.ex' = 12*pi^2*E/(23*(L/r.x)^2){kk} = {_n(Fex, 1)}'MPa")
        doc.eq(f"F.ey' = 12*pi^2*E/(23*(L/r.y)^2){kk} = {_n(Fey, 1)}'MPa")
        doc.eq(f"C.m = {_n(cm, 2)}", "  (H1)")
        if fa >= min(Fex, Fey):
            doc.par(f"fa = {br(fa, 2)} MPa ≥ F'e = {br(min(Fex, Fey), 1)} MPa: a amplificação 1/(1 − fa/F'e) não existe "
                    "(barra instável) → razão = 9,99 (convenção do programa: NÃO atende).", negrito=True)
            return
        doc.eq(f"f.a/F.a + C.m*f.bx/((1 - f.a/F.ex')*F.bx) + C.m*f.by/((1 - f.a/F.ey')*F.by) = "
               f"{_n(fa, 2)}/{_n(Fa_, 1)} + {_n(cm, 2)}*{_n(fbx, 2)}/((1 - {_n(fa, 2)}/{_n(Fex, 1)})*{_n(Fbx_, 1)}) + "
               f"{_n(cm, 2)}*{_n(fby, 2)}/((1 - {_n(fa, 2)}/{_n(Fey, 1)})*{_n(Fby_, 1)}) = {_n(r['razao'], 3)}",
               "  (H1-1)")
    elif eqn == "H1-2":
        doc.eq(f"f.a/(0.60*F.y{kk}) + f.bx/F.bx + f.by/F.by = "
               f"{_n(fa, 2)}/(0.60*{_n(Fy * k, 1)}) + {_n(fbx, 2)}/{_n(Fbx_, 1)} + {_n(fby, 2)}/{_n(Fby_, 1)} = "
               f"{_n(r['razao'], 3)}", "  (H1-2)")
    elif eqn in ("H1-3", "6.22"):
        doc.eq(f"f.a/F.a + f.bx/F.bx + f.by/F.by = "
               f"{_n(fa, 2)}/{_n(Fa_, 1)} + {_n(fbx, 2)}/{_n(Fbx_, 1)} + {_n(fby, 2)}/{_n(Fby_, 1)} = "
               f"{_n(r['razao'], 3)}", f"  ({eqn}: fa/Fa ≤ 0,15)")
    else:
        doc.eq(f"f.a/(0.60*F.y{kk}) + f.bx/F.bx + f.by/F.by = "
               f"{_n(fa, 2)}/(0.60*{_n(Fy * k, 1)}) + {_n(fbx, 2)}/{_n(Fbx_, 1)} + {_n(fby, 2)}/{_n(Fby_, 1)} = "
               f"{_n(r['razao'], 3)}", f"  ({eqn})")


def _detalhe_aisc360(doc, sec, E, Fy, L, r, d, norma):
    dc, dx, dy = d.get("compressao", {}), d.get("flexao_x", {}), d.get("flexao_y", {})
    Pr, Pc = abs(d["Pr"]), abs(d["Pc"])
    dnv = norma.startswith("DNV")
    rmin = min(sec.rx, sec.ry)
    if d["Pr"] < 0 and dc:
        doc.par(f"Compressão — capítulo E (K = 1; modo {dc.get('modo', 'E3')}):")
        fe_flexao = math.pi ** 2 * E / (L / rmin) ** 2
        if abs(fe_flexao - dc["Fe"]) <= 1e-6 * dc["Fe"]:
            doc.eq(f"F.e = pi^2*E/(L/r)^2 = pi^2*{_n(E, 0)}/({_n(L, 0)}/{_n(rmin, 2)})^2 = {_n(dc['Fe'], 1)}'MPa")
        else:                       # modo de torção / flexo-torção: Fe não é a fórmula de flexão (ver flambagem)
            doc.eq(f"F.e = {_n(dc['Fe'], 1)}'MPa", f"  (modo {dc.get('modo', '')}: ver a flambagem acima)")
        if Fy / dc["Fe"] <= 2.25:
            doc.eq(f"F.cr = 0.658^(F.y/F.e)*F.y = 0.658^({_n(Fy, 1)}/{_n(dc['Fe'], 1)})*{_n(Fy, 1)} = "
                   f"{_n(dc['Fcr'], 1)}'MPa", "  (E3-2)")
        else:
            doc.eq(f"F.cr = 0.877*F.e = 0.877*{_n(dc['Fe'], 1)} = {_n(dc['Fcr'], 1)}'MPa", "  (E3-3)")
        doc.eq(f"P.n = F.cr*A.e = {_n(dc['Fcr'], 1)}*{_n(dc['Ae'], 1)}/1000 = {_n(dc['Fcr'] * dc['Ae'] / 1e3, 1)}'kN")
    else:
        doc.par("Tração — D2 (escoamento da seção bruta):")
        doc.eq(f"P.n = F.y*A.g = {_n(Fy, 1)}*{_n(sec.A, 1)}/1000 = {_n(Fy * sec.A / 1e3, 1)}'kN")
    fator = "γM" if dnv else ("Ω" if "ASD" in r.get("metodo", "ASD") else "φ")
    doc.eq(f"P.c = {_n(Pc / 1e3, 2)}'kN", f"  (resistência disponível, Pn com {fator})")
    if dx:
        doc.par(f"Flexão no eixo forte — capítulo F ({dx.get('eq', '')}):")
        if "Mp" in dx:
            doc.eq(f"M.p = F.y*Z.x = {_n(Fy, 1)}*{_n(sec.Zx, 0)}/10^6 = {_n(dx['Mp'] / 1e6, 2)}'kN*'m")
        if "Lp" in dx:
            doc.eq(f"L.p = 1.76*r.y*sqrt(E/F.y) = 1.76*{_n(sec.ry, 2)}*sqrt({_n(E, 0)}/{_n(Fy, 1)}) = {_n(dx['Lp'], 0)}'mm")
            doc.eq(f"L.r = {_n(dx['Lr'], 0)}'mm", "  (F2-6)")
            doc.eq(f"L.b = {_n(L, 0)}'mm")
            doc.eq(f"C.b = {_n(dx.get('Cb', d.get('Cb', 1)), 3)}", "  (F1-1)")
    doc.eq(f"M.cx = {_n(d['Mcx'] / 1e6, 2)}'kN*'m", "  (resistência disponível)")
    if d.get("Mcy"):
        doc.eq(f"M.cy = {_n(d['Mcy'] / 1e6, 2)}'kN*'m", f"  ({dy.get('eq', 'F6')})")
    doc.par("Solicitações e interação (capítulo H):")
    doc.eq(f"P.r = {_n(Pr / 1e3, 2)}'kN")
    doc.eq(f"M.rx = {_n(d['Mrx'] / 1e6, 3)}'kN*'m")
    doc.eq(f"M.ry = {_n(d['Mry'] / 1e6, 3)}'kN*'m")
    a = Pr / Pc if Pc else 0.0
    mx = abs(d["Mrx"]) / d["Mcx"] if d["Mcx"] else 0.0
    my = abs(d["Mry"]) / d["Mcy"] if d.get("Mcy") else 0.0
    if a >= 0.2:
        doc.eq(f"P.r/P.c + 8/9*(M.rx/M.cx + M.ry/M.cy) = {_n(a, 3)} + 8/9*({_n(mx, 3)} + {_n(my, 3)}) = "
               f"{_n(r['razao'], 3)}", "  (H1-1a)")
    else:
        doc.eq(f"P.r/(2*P.c) + (M.rx/M.cx + M.ry/M.cy) = {_n(a, 3)}/2 + {_n(mx, 3)} + {_n(my, 3)} = "
               f"{_n(r['razao'], 3)}", "  (H1-1b)")


def _detalhe_nbr(doc, sec, E, Fy, nu, L, r, d):
    dc, dx, dy = d.get("compressao", {}), d.get("flexao_x", {}), d.get("flexao_y", {})
    ga1 = d.get("gama_a1", 1.10)
    N, NR = abs(d["Pr"]), abs(d["Pc"])
    if d["Pr"] < 0 and dc:
        doc.par(f"Compressão — 5.3 (flambagem por {dc.get('modo', '')}; Anexo E com K = 1):")
        doc.eq(f"N.e = {_n(dc['Ne'] / 1e3, 1)}'kN")
        doc.eq(f"Q = {_n(dc['Q'], 3)}", f"  (Anexo F: {dc.get('Q_det', '')})")
        doc.eq(f"lambda.0 = sqrt(Q*A.g*f.y/N.e) = sqrt({_n(dc['Q'], 3)}*{_n(sec.A, 1)}*{_n(Fy, 1)}/{_n(dc['Ne'], 0)}) = "
               f"{_n(dc['lambda0'], 3)}")
        if dc["lambda0"] <= 1.5:
            doc.eq(f"chi = 0.658^(lambda.0^2) = 0.658^({_n(dc['lambda0'], 3)}^2) = {_n(dc['chi'], 3)}")
        else:
            doc.eq(f"chi = 0.877/lambda.0^2 = 0.877/{_n(dc['lambda0'], 3)}^2 = {_n(dc['chi'], 3)}")
        doc.eq(f"N.cRd = chi*Q*A.g*f.y/gamma.a1 = {_n(dc['chi'], 3)}*{_n(dc['Q'], 3)}*{_n(sec.A, 1)}*{_n(Fy, 1)}/"
               f"({_n(ga1, 2)}*1000) = {_n(NR / 1e3, 1)}'kN")
    else:
        doc.par("Tração — 5.2.2 (escoamento da seção bruta):")
        doc.eq(f"N.tRd = A.g*f.y/gamma.a1 = {_n(sec.A, 1)}*{_n(Fy, 1)}/({_n(ga1, 2)}*1000) = {_n(NR / 1e3, 1)}'kN")
    if dx:
        doc.par(f"Momento fletor resistente no eixo x — Anexo G (determinante: {dx.get('eq', '')}):")
        if "lambda_FLT" in dx:
            doc.eq(f"lambda = L.b/r.y = {_n(L, 0)}/{_n(sec.ry, 2)} = {_n(dx['lambda_FLT'], 1)}")
            doc.eq(f"lambda.p = 1.76*sqrt(E/f.y) = {_n(dx['lp_FLT'], 1)}")
            doc.eq(f"lambda.r = {_n(dx['lr_FLT'], 1)}")
            doc.eq(f"C.b = {_n(dx.get('Cb', 1), 3)}", "  (5.4.2.3)")
        if "Mpl" in dx:
            doc.eq(f"M.pl = Z.x*f.y = {_n(sec.Zx, 0)}*{_n(Fy, 1)}/10^6 = {_n(dx['Mpl'] / 1e6, 2)}'kN*'m")
    doc.eq(f"M.xRd = {_n(d['Mcx'] / 1e6, 2)}'kN*'m")
    if d.get("Mcy"):
        doc.eq(f"M.yRd = {_n(d['Mcy'] / 1e6, 2)}'kN*'m", f"  ({dy.get('eq', '')})")
    doc.par("Solicitações de cálculo e interação (5.5.1.2):")
    doc.eq(f"N.Sd = {_n(N / 1e3, 2)}'kN")
    doc.eq(f"M.xSd = {_n(d['Mrx'] / 1e6, 3)}'kN*'m")
    doc.eq(f"M.ySd = {_n(d['Mry'] / 1e6, 3)}'kN*'m")
    a = N / NR if NR else 0.0
    nr = "N.cRd" if d["Pr"] < 0 and dc else "N.tRd"
    mx = abs(d["Mrx"]) / d["Mcx"] if d["Mcx"] else 0.0
    my = abs(d["Mry"]) / d["Mcy"] if d.get("Mcy") else 0.0
    if a >= 0.2:
        doc.eq(f"N.Sd/{nr} + 8/9*(M.xSd/M.xRd + M.ySd/M.yRd) = {_n(a, 3)} + 8/9*({_n(mx, 3)} + {_n(my, 3)}) = "
               f"{_n(r['razao'], 3)}", "  (5.5.1.2 a)")
    else:
        doc.eq(f"N.Sd/(2*{nr}) + (M.xSd/M.xRd + M.ySd/M.yRd) = {_n(a, 3)}/2 + {_n(mx, 3)} + {_n(my, 3)} = "
               f"{_n(r['razao'], 3)}", "  (5.5.1.2 b)")


# ---- o documento ---------------------------------------------------------------------------------------------------
class _Numero:
    """Numeração das seções da memória: só conta as que entram (o conteúdo do relatório é escolhido)."""

    def __init__(self):
        self.n, self.k = 0, 0

    def sec(self, t: str) -> str:
        self.n, self.k = self.n + 1, 0
        return f"{self.n}. {t}"

    def sub(self, t: str) -> str:
        self.k += 1
        return f"{self.n}.{self.k}. {t}"


PADRAO_DADOS = {"numero": "MC-0000", "titulo": "Memória de cálculo estrutural", "cliente": "", "projeto": "",
                "elaborado": "", "verificado": "", "aprovado": "", "revisao": "0", "data": "",
                "introducao": "", "documentos": "", "limite_flecha": 360.0, "passo": "pior"}


def gerar(proj: Projeto, saida, res: list[dict], figuras: dict | None = None, aisc: dict | None = None,
          dados: dict | None = None, analise: str | None = None, analises: list[dict] | None = None) -> Path:
    """res = relatorio_analise.resumos(...); figuras = {chave: arquivo.png} (ver interface: imagens_memoria);
    aisc = resultado de Projeto.verificar_aisc (opcional); dados = capa e parâmetros (PADRAO_DADOS);
    analises = imagens de cada resultado em 4 ângulos (interface: imagens_pptx) — Apêndice B com as fotos de cada
    análise, a linha do resultado e a escala de cores."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt
    from .conversor_sap import expandir
    from .normas import NORMAS, metodo_do_modelo, norma_do_modelo
    dados = {**PADRAO_DADOS, **(dados or {})}
    figuras = figuras or {}
    fotos = analises or []          # "analises" é reusado abaixo (nomes das análises rodadas)
    m = proj.sap
    data = dados["data"] or _dt.date.today().strftime("%d/%m/%Y")
    conteudo = dados.get("conteudo")                 # None = completo; senão só as partes escolhidas (10/dez)
    num = _Numero()
    doc = _Doc(dados["titulo"], dados["numero"])
    d = doc.d
    combos = [x["combo"] for x in res]
    rods = {c: rod for (c, a), rod in proj.rodadas.items() if c in combos and (analise is None or a == analise)}
    norma = next(iter(aisc.values()))["norma"] if aisc else norma_do_modelo(m)
    metodo = next(iter(aisc.values()))["metodo"] if aisc else metodo_do_modelo(m)
    usadas = sorted({b["secao"] for b in m.barras.values()})
    mats = sorted({m.secoes[s]["Material"] for s in usadas})

    # ---- capa
    t = d.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr = t.add_run("MEMÓRIA DE CÁLCULO")
    rr.bold, rr.font.size = True, Pt(20)
    capa = [("Nº", dados["numero"]), ("Título", dados["titulo"]), ("Cliente", dados["cliente"] or "—"),
            ("Projeto", dados["projeto"] or "—"), ("Modelo", Path(str(proj.arquivo)).name),
            ("Revisão", dados["revisao"]), ("Data de emissão", data), ("Autor", dados["elaborado"] or "—"),
            ("Verificador", dados["verificado"] or "—"), ("Aprovador", dados["aprovado"] or "—")]
    tc = d.add_table(rows=len(capa), cols=2)
    tc.style = "Table Grid"
    for i, (k, v) in enumerate(capa):
        tc.cell(i, 0).text = k
        tc.cell(i, 1).text = str(v)
        tc.cell(i, 0).paragraphs[0].runs[0].bold = True
    d.add_paragraph()
    doc.par("Índice de revisões", negrito=True)
    tr = d.add_table(rows=2, cols=3)
    tr.style = "Table Grid"
    for j, (a, b) in enumerate((("Rev.", dados["revisao"]), ("Descrição", "Emissão original"), ("Data", data))):
        tr.cell(0, j).text, tr.cell(1, j).text = a, b
    doc.cabecalho()
    doc.quebra()
    # ---- listas e sumário (campos do Word)
    for tit, cod in (("SUMÁRIO", 'TOC \\o "1-3" \\h \\z \\u'), ("LISTA DE FIGURAS", 'TOC \\h \\z \\c "Figura"'),
                     ("LISTA DE TABELAS", 'TOC \\h \\z \\c "Tabela"')):
        doc.par(tit, negrito=True)
        doc.campo(d.add_paragraph(), cod, "(o Word monta esta lista ao abrir — se não aparecer, clique e tecle F9)")
    doc.quebra()

    # 1 INTRODUÇÃO
    doc.titulo(num.sec("INTRODUÇÃO"))
    doc.par(dados["introducao"] or
            f"Apresentar a análise e o dimensionamento da estrutura do modelo {Path(str(proj.arquivo)).name}: "
            f"{len(m.barras)} barras, {len(m.juntas)} nós e {len(m.restricoes)} apoios, com os carregamentos e as "
            f"combinações descritos a seguir, verificada pela {NORMAS.get(norma, {}).get('titulo', norma)}.")
    # 2 REFERÊNCIAS
    doc.titulo(num.sec("REFERÊNCIAS"))
    doc.titulo(num.sub("Documentos de projeto"), 2)
    docs_ = [x.strip() for x in str(dados["documentos"]).splitlines() if x.strip()]
    for k, x in enumerate(docs_ or ["Modelo estrutural " + Path(str(proj.arquivo)).name], 1):
        doc.par(f"[{k}] {x}")
    doc.titulo(num.sub("Regras, códigos e normas"), 2)
    refs = [NORMAS.get(norma, {}).get("titulo", norma)]
    if norma.startswith("NBR"):
        refs += ["ABNT NBR 8681 – Ações e segurança nas estruturas"]
    if norma == "API RP 2A-WSD":
        refs += ["AISC – Specification for Structural Steel Buildings, ASD (1989)"]
    refs += ["OpenSees – Open System for Earthquake Engineering Simulation (PEER, UC Berkeley)",
             "OpenFriM – interface de modelagem e análise (código aberto)"]
    for k, x in enumerate(refs, len(docs_ or [1]) + 1):
        doc.par(f"[{k}] {x}")

    # 3 METODOLOGIA
    doc.titulo(num.sec("METODOLOGIA"))
    analises = sorted({ANALISES.get(r.analise, r.analise) for r in rods.values()})
    motores = sorted({"OpenSees" if r.motor == "opensees" else "solver interno do OpenFriM" for r in rods.values()})
    doc.par(f"A estrutura foi modelada em três dimensões com elementos de barra (pórtico espacial, 6 graus de liberdade "
            f"por nó, deformação por cortante incluída — Timoshenko), com os perfis, materiais, apoios, liberações e "
            f"cargas descritos nos itens seguintes. Análise: {', '.join(analises) or '—'}; cálculo pelo "
            f"{' e '.join(motores) or '—'}. Unidades: N, mm (forças em kN, momentos em kN·m, tensões em MPa).")
    doc.par(f"As barras foram verificadas pela {NORMAS.get(norma, {}).get('titulo', norma)} ({metodo}), com "
            "comprimento destravado igual ao comprimento da barra (K = 1), como no Steel Frame Design do SAP2000. "
            f"Os deslocamentos foram limitados a L/{br(dados['limite_flecha'], 0)}, medidos em relação à reta entre "
            "as pontas de cada barra (deformação diferencial).")
    doc.par("Equações da norma usadas na verificação:", negrito=True)
    for desc, e in EQ_GERAIS.get(norma, EQ_GERAIS["AISC 360"]):
        if desc:
            doc.par(desc, italico=True)
        doc.eq(e)

    if _tem(conteudo, "modelo"):
        # 4 MATERIAIS
        doc.titulo(num.sec("MATERIAIS"))
        lin = []
        for nm in mats:
            x = m.materiais[nm]
            G = x["E"] / (2 * (1 + x.get("nu", 0.3)))
            lin.append([nm, br(x["E"], 0), br(G, 0), br(x.get("nu", 0.3), 2), br(x.get("Fy"), 0) if x.get("Fy") else "–",
                        br(x.get("Fu"), 0) if x.get("Fu") else "–", br(x.get("gama", 0) * 1e9 / G_ACEL, 0)])
        doc.tabela("Propriedades dos materiais", ["Material", "E (MPa)", "G (MPa)", "ν", "fy (MPa)", "fu (MPa)",
                                                  "ρ (kg/m³)"], lin)

        # 5 SEÇÕES
        doc.titulo(num.sec("SEÇÕES"))
        doc.par("Perfis usados no modelo e suas propriedades geométricas (eixo 3 = maior inércia):")
        lin = []
        for nm in usadas:
            s = m.secoes[nm]
            A, S33, S22, *_ = _props_tensao(s)
            g = m.materiais.get(s.get("Material"), {}).get("gama", 0.0)
            lin.append([nm, s.get("Material", ""), br(s.get("t3", 0), 1), br(s.get("t2", 0), 1), br(A, 0),
                        br(s.get("I33", 0) / 1e4, 0), br(s.get("I22", 0) / 1e4, 0), br(S33 / 1e3, 1), br(S22 / 1e3, 1),
                        br(s.get("Z33", 0) / 1e3, 1), br(s.get("TorsConst", 0) / 1e4, 2), br(A * g * 1e3 / G_ACEL, 1)])
        doc.tabela("Propriedades das seções", ["Seção", "Material", "d (mm)", "bf (mm)", "A (mm²)", "I33 (cm⁴)",
                                               "I22 (cm⁴)", "S33 (cm³)", "S22 (cm³)", "Z33 (cm³)", "J (cm⁴)", "kg/m"],
                   lin, fonte=7)
        doc.figura(figuras.get("secoes"), "Modelo — seções (cores) e perfis em 3D")

        # 6 CONDIÇÕES DE CONTORNO
        doc.titulo(num.sec("CONDIÇÕES DE CONTORNO"))
        lin = [[j, f"({br(m.juntas[j][0], 0)}; {br(m.juntas[j][1], 0)}; {br(m.juntas[j][2], 0)})", nome_apoio(r)]
               + ["Fixo" if x else "Livre" for x in r] for j, r in sorted(m.restricoes.items()) if any(r)]
        doc.par("Apoios do modelo (Fixo = deslocamento/giro impedido):")
        doc.tabela("Apoios", ["Nó", "Coordenadas (mm)", "Tipo"] + list(GDL), lin, fonte=7)
        if m.links:
            lin = []
            for k, lk in sorted(m.links.items()):
                gdl = m.props_link.get(lk.get("prop"), {}).get("gdl", [True] * 6)
                lin.append([k, lk["i"], lk["j"], lk.get("prop", ""), " ".join(g for g, x in zip(GDL, gdl) if x is not None)])
            doc.tabela("Links (nós presos sem barra)", ["Link", "Nó I", "Nó J", "Propriedade", "Graus ligados"], lin)
        rot = [(f, b) for f, b in sorted(m.barras.items()) if b.get("rel_i") or b.get("rel_j")]
        if rot:
            doc.tabela("Barras com liberações (rótulas)", ["Barra", "Ponta I", "Ponta J"],
                       [[f, " ".join(b.get("rel_i") or ()) or "—", " ".join(b.get("rel_j") or ()) or "—"] for f, b in rot])
        doc.figura(figuras.get("apoios"), "Condições de contorno")

        # 7 MODELO
        doc.titulo(num.sec("MODELO ESTRUTURAL"))
        doc.par(f"{len(m.juntas)} nós, {len(m.barras)} barras ({len(usadas)} seções), {len(m.restricoes)} apoios, "
                f"{len(m.links)} links. A numeração dos nós e barras está no Apêndice A.")
        for k, leg in (("iso", "Modelo 3D — vista isométrica"), ("planta", "Vista em planta (XY)"),
                       ("elevacao", "Elevação (XZ)")):
            doc.figura(figuras.get(k), leg)

        # 8 CARREGAMENTOS
        doc.titulo(num.sec("CARREGAMENTOS"))
        doc.titulo(num.sub("Carregamentos básicos"), 2)
        lin = []
        for p, pad in m.padroes.items():
            R = resultantes_padrao(m, p)
            lin.append([p, getattr(pad, "tipo", "") or ("Dead" if pad.peso_proprio else "—"),
                        br(pad.peso_proprio, 2) if pad.peso_proprio else "–", len(pad.nos), len(pad.barras),
                        len(pad.pontos), br(R[0], 2), br(R[1], 2), br(R[2], 2)])
        doc.tabela("Lista de carregamentos (resultantes em kN)", ["Padrão", "Tipo", "Peso próprio ×", "Nodais",
                                                                  "Distribuídas", "Pontuais", "ΣFx", "ΣFy", "ΣFz"], lin)
        for k, (p, pad) in enumerate(m.padroes.items(), 2):
            R = resultantes_padrao(m, p)
            if not (pad.peso_proprio or pad.nos or pad.barras or pad.pontos):
                continue
            doc.titulo(num.sub(p), 2)
            if pad.peso_proprio:
                doc.par(f"Peso próprio dos perfis × {br(pad.peso_proprio, 2)} (gerado pelo programa a partir da área e "
                        f"da massa específica): {br(-R[2], 2) if not (pad.nos or pad.barras) else 'incluído'} kN.")
            if pad.nos:
                doc.tabela(f"{p} — forças nos nós", ["Nó", "Fx (kN)", "Fy (kN)", "Fz (kN)", "Mx (kN·m)", "My (kN·m)",
                                                       "Mz (kN·m)"],
                           [[j] + [br(v / 1e3, 2) for v in F[:3]] + [br(v / 1e6, 2) for v in F[3:]] for j, F in pad.nos])
            if pad.barras:
                doc.tabela(f"{p} — cargas distribuídas", ["Barra", "Direção", "Trecho (mm)", "q (kN/m)"],
                           [[c.barra, "(" + "; ".join(br(v, 2) for v in c.direcao) + ")",
                             f"{br(a, 0)} a {br(b_, 0)}", br(qa, 2) if abs(qa - qb) < 1e-9 else f"{br(qa, 2)} a {br(qb, 2)}"]
                            for c in pad.barras for a, b_, qa, qb in c.trechos])
            doc.par(f"Resultante: ΣFx = {br(R[0], 2)} kN; ΣFy = {br(R[1], 2)} kN; ΣFz = {br(R[2], 2)} kN.")
            doc.figura(figuras.get(f"cargas:{p}"), f"Carregamento {p}")

    # 9 COMBINAÇÕES
    doc.titulo(num.sec("COMBINAÇÕES DE CARREGAMENTO"))
    pads = list(m.padroes)
    lin = []
    for c in combos:
        try:
            fat = dict(expandir(m, c))
        except Exception:  # noqa: BLE001
            fat = {}
        lin.append([c] + [br(fat[p], 2) if p in fat else "0" for p in pads])
    doc.par("Fatores de cada carregamento nas combinações analisadas:")
    doc.tabela("Combinações (fatores)", ["Combinação"] + pads, lin, fonte=7)

    # 10 RESULTADOS
    env, pior_t, lim = {}, None, float(dados["limite_flecha"])
    doc.titulo(num.sec("RESULTADOS"))
    if _tem(conteudo, "desloc"):
        doc.titulo(num.sub("Deslocamentos"), 2)
        lin = [[x["combo"], x["analise"], x["desloc"]["junta"], br(x["desloc"]["U1"]), br(x["desloc"]["U2"]),
                br(x["desloc"]["U3"]), br(x["desloc"]["total"])] for x in res if x.get("desloc")]
        doc.tabela("Deslocamento máximo de cada combinação (mm)", ["Comb.", "Análise", "Nó", "U1", "U2", "U3", "|U|"], lin)
        pior_d = max((x for x in res if x.get("desloc")), key=lambda x: x["desloc"]["total"], default=None)
        if pior_d:
            doc.figura(figuras.get(f"Deformada:{pior_d['combo']}"), f"Deformada — {pior_d['combo']} (maior deslocamento)")

        doc.titulo(num.sub("Verificação de deformação"), 2)
        lim = float(dados["limite_flecha"])
        env = {}
        for c, rod in rods.items():
            if rod.passos[-1].desloc is None:
                continue
            for f, (dlt, L, x) in flechas(proj, rod).items():
                if f not in env or dlt > env[f][0]:
                    env[f] = (dlt, L, x, c)
        if env:
            pior = sorted(env.items(), key=lambda kv: kv[1][0] / (kv[1][1] / lim), reverse=True)
            doc.par(f"Flecha relativa de cada barra na envoltória das combinações (deslocamento perpendicular ao eixo, "
                    f"descontada a reta entre as pontas), limitada a L/{br(lim, 0)}:")
            f0, (dlt, L, x, c) = pior[0]
            doc.eq(f"Delta.adm = L/{_n(lim, 0)} = {_n(L, 0)}/{_n(lim, 0)} = {_n(L / lim, 2)}'mm", f"  (barra {f0})")
            doc.eq(f"Delta = delta.x - ((1 - x/L)*delta.i + x/L*delta.j) = {_n(dlt, 2)}'mm",
                   f"  ({c}, x = {br(x, 0)} mm)")
            ok = dlt <= L / lim
            doc.eq(f"{_n(dlt, 2)}'mm {'<=' if ok else '>'} {_n(L / lim, 2)}'mm", "  → OK" if ok else "  → NÃO ATENDE")
            doc.tabela("Flechas relativas (as 15 maiores em relação ao limite)",
                       ["Barra", "Seção", "L (mm)", "Δ (mm)", f"L/{br(lim, 0)} (mm)", "Δ/Δadm", "Comb.", "Situação"],
                       [[f, m.barras[f]["secao"], br(L, 0), br(dl, 2), br(L / lim, 2), br(dl / (L / lim), 3), c,
                         "OK" if dl <= L / lim else "NÃO ATENDE"] for f, (dl, L, x, c) in pior[:15]])

    if _tem(conteudo, "esforcos"):
        doc.titulo(num.sub("Esforços"), 2)
        lin = []
        for x in res:
            e = x.get("esforcos", {})
            lin.append([x["combo"]] + [f"{br(abs(e[k]['valor']), 2)} (b{e[k]['barra']})" if k in e else "–"
                                       for k in ("P", "V2", "V3", "T", "M2", "M3")])
        doc.tabela("Esforços máximos (valor absoluto e barra) — kN e kN·m", ["Comb.", "P", "V2", "V3", "T", "M2", "M3"],
                   lin, fonte=7)
        pior_m = max((x for x in res if "M3" in x.get("esforcos", {})),
                     key=lambda x: abs(x["esforcos"]["M3"]["valor"]), default=None)
        if pior_m:
            for v in ("Esforço M3", "Esforço P", "Esforço V2"):
                doc.figura(figuras.get(f"{v}:{pior_m['combo']}"), f"{v} — {pior_m['combo']}")

    if _tem(conteudo, "tensoes"):
        doc.titulo(num.sub("Tensões"), 2)
        doc.par("Tensão normal na fibra mais solicitada e tensão equivalente de von Mises, estimadas pelos esforços e "
                "pelas propriedades da seção (como o \"Frame stresses\" do SAP2000):")
        doc.eq("sigma = P/A + M.3/S.33 + M.2/S.22", "  (valores absolutos)")
        doc.eq("sigma.vM = sqrt(sigma^2 + 3*tau^2)")
        doc.eq("tau = V/A.v + T*t/J", "  (V/Av = maior entre as direções 2 e 3)")
        lin = []
        for x in res:
            t_ = x.get("tensoes", {})
            c_ = x.get("critica")
            lin.append([x["combo"]] + [f"{br(t_[k]['valor'], 1)} (b{t_[k]['barra']})" if k in t_ else "–"
                                       for k in ("normal", "von_mises")]
                       + [br(c_["fy"], 0) if c_ and c_.get("fy") else "–",
                          br(c_["sigma"] / c_["fy"], 3) if c_ and c_.get("fy") else "–"])
        doc.tabela("Tensões máximas (MPa)", ["Comb.", "σ normal", "von Mises", "fy", "σ/fy"], lin)
        pior_t = max((x for x in res if "von_mises" in x.get("tensoes", {})),
                     key=lambda x: x["tensoes"]["von_mises"]["valor"], default=None)
        if pior_t:
            doc.figura(figuras.get(f"Tensão de von Mises:{pior_t['combo']}"), f"Tensão de von Mises — {pior_t['combo']}")
            c_ = pior_t.get("critica")
            if c_ and c_.get("fy"):
                doc.par(f"Barra mais solicitada: {c_['barra']} ({c_['secao']}), {pior_t['combo']}, estação "
                        f"{br(c_['estacao'], 0)} mm:")
                doc.eq(f"sigma = {_n(abs(c_['P']), 2)}*1000/{_n(c_['A'], 1)} + {_n(abs(c_['M3']), 3)}*10^6/{_n(c_['S33'], 0)}"
                       f" + {_n(abs(c_['M2']), 3)}*10^6/{_n(c_['S22'] or 1, 0)} = {_n(c_['sigma'], 1)}'MPa")
                ok = c_["sigma"] <= c_["fy"]
                doc.eq(f"sigma/f.y = {_n(c_['sigma'], 1)}/{_n(c_['fy'], 1)} = {_n(c_['sigma'] / c_['fy'], 3)}",
                       "  → abaixo do escoamento" if ok else "  → acima do escoamento")

    if _tem(conteudo, "reacoes"):
        doc.titulo(num.sub("Reações de apoio"), 2)
        lin = []
        for c, rod in rods.items():
            if rod.passos[-1].desloc is None:
                continue
            for r_ in proj.reacoes(rod):
                lin.append([r_["Joint"], c] + [br(r_[k], 2) for k in ("F1", "F2", "F3", "M1", "M2", "M3")])
        if lin:
            doc.tabela("Reações de apoio (kN, kN·m)", ["Nó", "Comb.", "F1", "F2", "F3", "M1", "M2", "M3"], lin, fonte=7)
            env_r = {}
            for c, rod in rods.items():
                if rod.passos[-1].desloc is None:
                    continue
                for r_ in proj.reacoes(rod):
                    e_ = env_r.setdefault(r_["Joint"], {k: [np.inf, -np.inf] for k in ("F1", "F2", "F3")})
                    for k in e_:
                        e_[k][0], e_[k][1] = min(e_[k][0], r_[k]), max(e_[k][1], r_[k])
            doc.tabela("Envoltória das reações (mín. / máx., kN)", ["Nó", "F1", "F2", "F3"],
                       [[j] + [f"{br(v[k][0], 2)} / {br(v[k][1], 2)}" for k in ("F1", "F2", "F3")]
                        for j, v in sorted(env_r.items())])

    if aisc and _tem(conteudo, "verificacao"):
        doc.titulo(num.sub(f"Verificação das barras — {NORMAS.get(norma, {}).get('titulo', norma)}"), 2)
        doc.par(f"Método {metodo}. Razão = maior valor da equação de interação entre as estações da barra e as "
                "combinações de verificação; a barra atende com razão ≤ 1,00.")
        doc.figura(figuras.get("razao"), "Razão de utilização das barras")
        lin = [[f, r_["secao"], br(r_["L"], 0), br(r_["razao"], 3), r_["eq"], r_["combo"], br(r_["estacao"], 0),
                "OK" if r_["razao"] <= 1 else "NÃO ATENDE"]
               for f, r_ in sorted(aisc.items(), key=lambda kv: -kv[1]["razao"])]
        doc.tabela("Razões de utilização por barra (ordem decrescente)", ["Barra", "Seção", "L (mm)", "Razão",
                                                                          "Equação", "Comb.", "Estação", "Situação"],
                   lin, fonte=7)
        from .passo_a_passo import barras_do_passo, titulo_barra
        todos = dados.get("passo") == "todos"
        doc.titulo(num.sub("Verificação desenvolvida de cada elemento" if todos else
                           "Verificação desenvolvida da barra mais solicitada de cada seção (pior caso)"), 2)
        for f, r_ in barras_do_passo(aisc, "todos" if todos else "pior"):
            doc.titulo(titulo_barra(f, r_), 3)
            try:                                      # ficha como a do SAP + flambagem + interação, passo a passo
                from .passo_a_passo import barra_completa
                barra_completa(doc, proj, f, r_)
            except Exception as e:  # noqa: BLE001 — detalhe é complemento; a tabela já tem o resultado
                doc.par(f"(detalhe não disponível: {e})", italico=True)

    # 11 CONCLUSÃO
    doc.titulo(num.sec("CONCLUSÃO"))
    if aisc and _tem(conteudo, "verificacao"):
        pior_a = max(aisc.items(), key=lambda kv: kv[1]["razao"])
        nao = [f for f, r_ in aisc.items() if r_["razao"] > 1]
        doc.par(f"Maior razão de utilização: {br(pior_a[1]['razao'], 3)} na barra {pior_a[0]} ({pior_a[1]['secao']}, "
                f"{pior_a[1]['combo']}). " + ("Todas as barras atendem à norma." if not nao else
                                              f"{len(nao)} barra(s) NÃO atendem: {', '.join(map(str, sorted(nao)[:20]))}."))
    if env:
        f0, (dlt, L, x, c) = max(env.items(), key=lambda kv: kv[1][0] / (kv[1][1] / lim))
        doc.par(f"Maior flecha relativa: {br(dlt, 2)} mm na barra {f0} (limite L/{br(lim, 0)} = {br(L / lim, 2)} mm) — "
                + ("atende." if dlt <= L / lim else "NÃO atende."))
    if pior_t and pior_t.get("critica", {}).get("fy"):
        c_ = pior_t["critica"]
        doc.par(f"Maior tensão normal estimada: {br(c_['sigma'], 1)} MPa ({br(c_['sigma'] / c_['fy'] * 100, 0)} % "
                f"de fy) na barra {c_['barra']}.")

    if not (env or pior_t or (aisc and _tem(conteudo, "verificacao"))):
        doc.par("Os resultados escolhidos para este relatório estão nas tabelas e figuras acima.")
    # APÊNDICES
    doc.quebra()
    if _tem(conteudo, "modelo"):
        doc.titulo("APÊNDICE A – IDENTIFICAÇÃO DOS ELEMENTOS")
        doc.figura(figuras.get("numeracao"), "Numeração dos nós e das barras")
        doc.tabela("Barras do modelo", ["Barra", "Nó I", "Nó J", "Seção", "L (mm)"],
                   [[f, b["i"], b["j"], b["secao"], br(comprimento(m, f), 0)] for f, b in sorted(m.barras.items())], fonte=7)
    if _tem(conteudo, "imagens"):
        doc.titulo("APÊNDICE B – RESULTADOS POR COMBINAÇÃO")
        for a in fotos:
            imagens_analise(doc, a)
        for c in ([] if fotos else combos):
            tem = [k for k in figuras if k.endswith(f":{c}")]
            if not tem:
                continue
            doc.titulo(c, 2)
            for k in sorted(tem):
                doc.figura(figuras[k], f"{k.split(':')[0]} — {c}", 14.0)
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(saida))
    return saida


def imagens_analise(doc: _Doc, a: dict):
    """Uma análise (combinação × resultado): título, linha do resultado, as 4 vistas em 2×2 com o nome de cada ângulo
    e a escala de cores ao lado (a mesma do PowerPoint)."""
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt
    from .pptx_analises import legenda_da_analise
    vistas = [(n, arq) for n, arq in a.get("vistas", []) if arq and Path(arq).exists()]
    if not vistas:
        return
    doc.titulo(a["titulo"], 2)
    if a.get("cab"):
        doc.par(a["cab"])
    for p in doc.d.paragraphs[-2:]:                 # título e texto ficam na página das imagens
        p.paragraph_format.keep_with_next = True
    leg = legenda_da_analise(a)
    linhas = (len(vistas[:4]) + 1) // 2
    t = doc.d.add_table(rows=linhas, cols=3 if leg else 2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for k, (nome, arq) in enumerate(vistas[:4]):
        c = t.cell(k // 2, k % 2)
        c.width = Cm(7.0)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(arq), width=Cm(6.8))
        q = c.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = q.add_run(nome)
        r.italic = True
        r.font.size = Pt(8)
    if leg:
        c = t.cell(0, 2)
        if linhas > 1:
            c = c.merge(t.cell(linhas - 1, 2))
        c.width = Cm(2.8)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(leg, width=Cm(2.6))
    _tabela_inteira(t)
    doc.legenda("Figura", f"{a['titulo']} — vistas superior, frontal, em perspectiva e isométrica")


def _tabela_inteira(t):
    """A tabela não se divide entre páginas (a escala de cores, célula mesclada, era cortada na quebra)."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr()
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))
    for c in t._cells:
        for p in c.paragraphs:
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.keep_together = True
