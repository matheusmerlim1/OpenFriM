"""Referência (aba 7): o que cada norma usada no programa diz e como o programa faz as contas — fatores de carga e
combinações, resistências e interação, o fator 0 a 1 da escala de cores — com o passo a passo da barra mais solicitada
do modelo aberto (as mesmas contas da memória de cálculo, memoria_mc.detalhe_barra, aqui em HTML).

Os valores (γ, ψ0, Ω, φ, γm) vêm dos módulos das normas (nucleo/normas), que citam o item de cada um — nada é
repetido aqui à mão."""
from __future__ import annotations

import html
import re

from .normas import NORMAS, combinacoes as C
from .normas import aisc360_16, dnv_c101, nbr8800

TOPICOS_GERAIS = ("Como o programa calcula", "Combinações e fatores de carga")
COMPLEMENTARES = ("EN 12811-1:2003",          # normas de avaliação do andaime, ao lado da norma das barras
                  "Içamento — DNV-ST-N001 + AISC 360-16 (completo)")   # = icamento_criterios.TOPICO


def topicos() -> list[str]:
    return list(TOPICOS_GERAIS) + list(NORMAS) + list(COMPLEMENTARES)


def _br(v, casas=2) -> str:
    s = f"{float(v):.{casas}f}".replace(".", ",")
    return s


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


# ---- conteúdo ---------------------------------------------------------------------------------------------------
def _padroes_exemplo():
    class P:
        def __init__(self, tipo, pp=0.0):
            self.tipo, self.peso_proprio = tipo, pp
    return {"PP": P("Dead", 1.0), "SOBRECARGA": P("Live"), "VENTO": P("Wind")}


def _combos_texto(ger) -> list[list[str]]:
    return [[c.nome, " + ".join(f"{_br(f)}·{p}" for p, f in c.casos), c.descricao,
             "sim" if c.mais_um_terco else ""] for c in ger.combos]


def _fatores_norma(doc: DocHtml, norma: str, padroes: dict | None):
    """Fatores de carga (γ, ψ0) da norma, a regra de combinação e as combinações geradas para os padrões do modelo
    (ou de um exemplo PP + SOBRECARGA + VENTO), com a conta de cada fator."""
    doc.titulo("Fatores de carga e combinações")
    if norma.startswith("NBR"):
        doc.par("Combinações últimas normais (4.7.7.2.1): cada ação variável é a principal uma vez; as demais entram "
                "reduzidas por ψ0.")
        doc.eq("F.d = Σ(gamma.g*F.G) + gamma.q1*F.Q1 + Σ(gamma.qj*psi.0j*F.Qj)")
        doc.tabela("Tabela 1 e Tabela 2 da NBR 8800 (como o programa usa)", ["Ação (tipo do padrão)", "γ", "ψ0"], [
            ["Peso próprio de estrutura metálica (Dead)", _br(C.NBR_GAMA_G["dead"]), "–"],
            ["Peso próprio de elementos construtivos / equipamentos (Super Dead e outros G)",
             _br(C.NBR_GAMA_G["super dead"]), "–"],
            ["Permanente favorável (combinações com vento)", _br(C.NBR_GAMA_G_FAVORAVEL), "–"],
            ["Vento (Wind)", _br(C.NBR_Q["wind"][0]), _br(C.NBR_Q["wind"][1], 1)],
            ["Temperatura", _br(C.NBR_Q["temperature"][0]), _br(C.NBR_Q["temperature"][1], 1)],
            ["Uso e ocupação e demais variáveis", _br(C.NBR_Q_USO), "0,5 / 0,7 / 0,8 (aba Norma)"]])
        doc.par("Conta do fator de uma variável secundária (exemplo: vento com sobrecarga principal):")
        y, psi = C.NBR_Q["wind"]
        doc.eq(f"gamma.q*psi.0 = {y}*{psi} = {round(y * psi, 4)}")
        doc.par("Resistência: γa1 = 1,10 (normais) ou 1,00 (excepcionais) — 4.8.2, Tabela 3.")
    elif norma.startswith("DNV"):
        doc.par("Estado-limite último (Sec.2 1.3.3.2, Tabela 1): duas combinações; a) predomina carga funcional, "
                "b) predomina carga ambiental. Nota 2: em a) também com G e Q = 1,0 se der efeito maior.")
        doc.tabela("Tabela 1 (fatores γf)", ["Combinação", "G", "Q", "E (ambiental)", "D (deformação)"], [
            ["ULS a)", _br(C.DNV_A["G"]), _br(C.DNV_A["Q"]), _br(C.DNV_A["E"]), _br(C.DNV_A["T"])],
            ["ULS b)", _br(C.DNV_B["G"]), _br(C.DNV_B["Q"]), _br(C.DNV_B["E"]), _br(C.DNV_B["T"])]])
        doc.eq("F.d = gamma.fG*G + gamma.fQ*Q + gamma.fE*E + gamma.fD*D")
        doc.par("Resistência de cálculo (Sec.2 1.3.3.3, Tabela 2): resistência nominal da AISC 360 ÷ γm.")
        doc.tabela("Tabela 2 (γm)", ["Estado-limite", "γm"], [[k, _br(v)] for k, v in dnv_c101.GAMA_M.items()])
        doc.eq("R.d = R.k/gamma.M")
    elif norma in ("AISC ASD 1989", "API RP 2A-WSD"):
        doc.par("Tensões admissíveis: as cargas entram SEM fator (1,0). Com carga ambiental de projeto as tensões "
                "admissíveis sobem 1/3 (AISC ASD A5.2; API 6.1.2).")
        doc.eq("F.adm' = 4/3*F.adm")
        if norma == "API RP 2A-WSD":
            doc.par("API 5.2.2, Tabela 5.1: ambiental com a sobrecarga máxima (condições 1 e 3) e com a mínima "
                    "(2 e 4).")
    else:
        doc.par("AISC 360 B2: as combinações são as do código de obras aplicável ou da ASCE/SEI 7 (fora do acervo) — "
                "o programa não gera; monte-as na aba Combinações. A resistência disponível usa Ω (ASD) ou φ (LRFD):")
        doc.tabela("Fatores de resistência (capítulos D, E, F, G)", ["Estado-limite", "Ω (ASD)", "φ (LRFD)"], [
            [n, _br(aisc360_16.OMEGA[k]), _br(aisc360_16.PHI[k])] for k, n in
            (("t", "Tração (D2)"), ("c", "Compressão (E1)"), ("b", "Flexão (F1)"), ("v", "Cortante (G1)"),
             ("v_laminado_I", "Cortante, alma de perfil I laminado (G2.1a)"))])
        doc.eq("R.a = R.n/Omega")
        doc.eq("R.u = phi*R.n")
    exemplo = not padroes
    pads = padroes or _padroes_exemplo()
    from .normas import gerar_combinacoes, NORMAS as N
    try:
        ger = gerar_combinacoes(norma, pads, **{k: next(iter(o.values())) for k, o in N[norma]["parametros"].items()})
    except Exception as e:  # noqa: BLE001 — referência: nunca quebra
        doc.par(f"(não foi possível gerar as combinações: {e})", italico=True)
        return
    if ger.combos:
        doc.tabela("Combinações geradas " + ("para o exemplo PP (Dead) + SOBRECARGA (Live) + VENTO (Wind)" if exemplo
                                             else "com os padrões do modelo"),
                   ["Nome", "Fatores × padrões", "Descrição", "+1/3"], _combos_texto(ger))
    for a in ger.avisos:
        doc.par("Aviso: " + a, italico=True)


def _equacoes(doc: DocHtml, norma: str):
    from .memoria_mc import EQ_GERAIS
    doc.titulo("Resistência e interação — as equações que o programa usa")
    doc.par(NORMAS[norma]["nota"])
    for nome, expr in EQ_GERAIS.get(norma, []):
        if nome:
            doc.par(nome, negrito=True)
        doc.eq(expr)
    if norma.startswith("NBR"):
        doc.tabela("γa1 (4.8.2, Tabela 3)", ["Combinação", "γa1"], [[k, _br(v)] for k, v in nbr8800.GAMA_A1.items()])


def _combos_do_modelo(doc: DocHtml, m):
    """As combinações do modelo expandidas em padrão × fator (soma linear, como o SAP2000)."""
    from .conversor_sap import expandir
    linhas = []
    for c in m.combos:
        try:
            linhas.append([c, " + ".join(f"{_br(f)}·{p}" for p, f in expandir(m, c) if f)])
        except Exception:  # noqa: BLE001 — combinação não linear (envoltória…)
            linhas.append([c, "(não linear: envoltória / máximo)"])
    if linhas:
        doc.titulo("Combinações do modelo — cargas aplicadas")
        doc.par("Cada combinação é a soma dos padrões multiplicados pelo fator (superposição linear). Os esforços da "
                "combinação são os dos padrões × fator, somados:")
        doc.eq("S.comb = Σ(f.i*S.i)")
        doc.tabela("Combinações (padrão × fator)", ["Combinação", "Fatores × padrões"], linhas)


def _passo_a_passo(doc: DocHtml, proj, norma: str, aisc: dict | None):
    from . import passo_a_passo as PP
    from .normas import NORMAS as N
    res = {f: r for f, r in (aisc or {}).items() if r.get("norma") == norma}
    if res:
        f = max(res, key=lambda k: res[k]["razao"])
        doc.titulo(f"Passo a passo no modelo aberto — barra {f}, a mais solicitada")
        try:
            PP.barra_completa(doc, proj, f, res[f])
        except Exception as e:  # noqa: BLE001
            doc.par(f"(passo a passo indisponível para a barra {f}: {e})", italico=True)
        return
    m = proj.sap
    from .conversor_sap import FORMAS_VERIFICADAS
    cand = [f for f, b in m.barras.items() if str(m.secoes.get(b["secao"], {}).get("Shape", "")) in FORMAS_VERIFICADAS]
    if not cand:
        doc.par("Nenhuma barra com seção verificável (I, U ou tubo) no modelo.", italico=True)
        return
    import math
    f = max(cand, key=lambda k: math.dist(m.juntas[m.barras[k]["i"]], m.juntas[m.barras[k]["j"]]))
    doc.titulo(f"Flambagem passo a passo — exemplo com a barra {f} do modelo (a mais longa)")
    doc.par("Ainda sem verificação por esta norma: as resistências abaixo não dependem dos esforços, só da seção, do "
            "material e do comprimento (Cb = 1,0). Verifique (F6) para ver a barra mais solicitada com a interação.",
            italico=True)
    try:
        PP.flambagem(doc, proj, f, None, norma, N[norma]["metodos"][0], Cb=1.0)
    except Exception as e:  # noqa: BLE001
        doc.par(f"(passo a passo indisponível para a barra {f}: {e})", italico=True)


# quando cada norma se aplica (escopo, do resumo próprio de cada uma no Projeto Uva) e o que o programa cobre
APLICACAO = {
    "AISC 360-16": ("Edifícios e estruturas de aço em geral (EUA e onde o contrato pedir AISC), projeto por LRFD "
                    "(resistência de cálculo φRn) ou ASD (resistência admissível Rn/Ω). As combinações vêm do código "
                    "de obras local ou da ASCE/SEI 7."),
    "AISC 360-22": ("Edição atual da AISC 360: mesmo campo de aplicação da 360-16 (estruturas de aço de edifícios, "
                    "LRFD ou ASD). Para I, U e tubo as equações usadas aqui não mudaram."),
    "NBR 8800:2008": ("Estruturas de aço (perfis laminados e soldados) e mistas aço-concreto de EDIFÍCIOS no Brasil, "
                      "por estados-limites: ações majoradas (NBR 8681), resistências minoradas por γa1. Perfis "
                      "formados a frio seguem a NBR 14762 (também no programa)."),
    "NBR 14762:2010": ("Perfis de aço FORMADOS A FRIO (chapa dobrada: U, cantoneira, compostos) por estados-limites: "
                       "γ = 1,20 na compressão e 1,10 na flexão, largura efetiva e interação linear. Tubos e perfis "
                       "laminados ficam pela NBR 8800."),
    "NBR 8800 + NBR 14762": ("Verifica cada perfil formado a frio pelas duas normas e adota a mais desfavorável "
                             "(as duas razões aparecem no detalhe)."),
    "AISC ASD 1989": ("Especificação AISC de 1989 por tensões admissíveis — usada em projetos antigos, revisões de "
                      "estruturas existentes e quando a API RP 2A manda (AISC 335-89). Cargas sem majoração."),
    "API RP 2A-WSD": ("Plataformas FIXAS offshore de aço (jaquetas e torres), por tensões admissíveis. Membros "
                      "tubulares pela seção 6 da própria API; os demais perfis pela AISC 335-89. Tensões podem subir "
                      "1/3 com carga ambiental de projeto."),
    "DNV-OS-C101 (LRFD)": ("Estruturas de aço de UNIDADES OFFSHORE (cascos, conveses, módulos, acessos) pelo método "
                           "dos estados-limites. Cargas majoradas pela Tabela 1 (ULS a e b); a verificação de membros "
                           "pode seguir o AISC (Sec.4 1.3), com a resistência dividida por γm."),
}
COBERTURA = ("O programa verifica barras I, U e tubo circular à força axial (tração e compressão com flambagem), à "
             "flexão nos dois eixos (com flambagem lateral e local) e à interação. Como o padrão do SAP2000 sem "
             "sobrescritas: K = 1 e comprimento destravado = comprimento da barra entre nós. Não verifica cortante, "
             "ligações, ruptura da seção líquida, fadiga nem barras de outras formas.")

# fórmulas de flambagem de cada norma (o caminho das contas, sem números)
FLAMBAGEM = {
    "AISC 360": [
        ("Esbeltez (E2): K = 1, Lc = L", "L.c/r <= 200"),
        ("Flambagem por flexão (E3-4)", "F.e = pi^2*E/(L.c/r)^2"),
        ("Torção, perfil I duplamente simétrico (E4-2)", "F.e = (pi^2*E*C.w/L.cz^2 + G*J)/(I.x + I.y)"),
        ("Flexo-torção, U (E4-3)", "F.e = (F.ex + F.ez)/(2*H)*(1 - sqrt(1 - 4*F.ex*F.ez*H/(F.ex + F.ez)^2))"),
        ("Inelástica, Fy/Fe ≤ 2,25 (E3-2)", "F.cr = 0.658^(F.y/F.e)*F.y"),
        ("Elástica, Fy/Fe > 2,25 (E3-3)", "F.cr = 0.877*F.e"),
        ("Alma esbelta (E7)", "A.e = A - (h - b.e)*t.w"),
        ("Resistência (E3-1)", "P.n = F.cr*A.e"),
        ("Flambagem lateral com torção: Lp (F2-5)", "L.p = 1.76*r.y*sqrt(E/F.y)"),
        ("Lr (F2-6)", "L.r = 1.95*r.ts*E/(0.7*F.y)*sqrt(J*c/(S.x*h.0) + sqrt((J*c/(S.x*h.0))^2 + 6.76*(0.7*F.y/E)^2))"),
        ("Lp < Lb ≤ Lr (F2-2)", "M.n = C.b*(M.p - (M.p - 0.7*F.y*S.x)*(L.b - L.p)/(L.r - L.p)) <= M.p"),
        ("Lb > Lr (F2-3, F2-4)", "M.n = C.b*pi^2*E/(L.b/r.ts)^2*sqrt(1 + 0.078*J*c/(S.x*h.0)*(L.b/r.ts)^2)*S.x <= M.p"),
        ("Flambagem local da mesa, não compacta (F3-1)",
         "M.n = M.p - (M.p - 0.7*F.y*S.x)*(lambda - lambda.pf)/(lambda.rf - lambda.pf)"),
    ],
    "NBR 8800:2008": [
        ("Força de flambagem elástica (Anexo E), K = 1", "N.ex = pi^2*E*I.x/(K.x*L.x)^2"),
        ("", "N.ey = pi^2*E*I.y/(K.y*L.y)^2"),
        ("", "N.ez = (pi^2*E*C.w/(K.z*L.z)^2 + G*J)/r.0^2"),
        ("Fator de redução por flambagem local (Anexo F)", "Q = Q.s*Q.a"),
        ("Índice de esbeltez reduzido (5.3.3.2)", "lambda.0 = sqrt(Q*A.g*f.y/N.e)"),
        ("λ0 ≤ 1,5", "chi = 0.658^(lambda.0^2)"),
        ("λ0 > 1,5", "chi = 0.877/lambda.0^2"),
        ("Resistência (5.3.2)", "N.cRd = chi*Q*A.g*f.y/gamma.a1"),
        ("FLT (Anexo G): λ = Lb/ry, λp = 1,76√(E/fy)", "lambda.r = 1.38*sqrt(I.y*J)/(r.y*J*beta.1)*sqrt(1 + sqrt(1 + 27*C.w*beta.1^2/I.y))"),
        ("", "beta.1 = (f.y - sigma.r)*W/(E*J)"),
        ("λp < λ ≤ λr", "M.Rk = C.b*(M.pl - (M.pl - M.r)*(lambda - lambda.p)/(lambda.r - lambda.p)) <= M.pl"),
        ("λ > λr", "M.cr = C.b*pi^2*E*I.y/L.b^2*sqrt(C.w/I.y*(1 + 0.039*J*L.b^2/C.w))"),
        ("Momento resistente de cálculo", "M.Rd = M.Rk/gamma.a1 <= 1.5*W*f.y/gamma.a1"),
    ],
    "AISC ASD 1989": [
        ("Coluna (E2), K = 1", "C.c = sqrt(2*pi^2*E/F.y)"),
        ("KL/r < Cc (E2-1)", "F.a = (1 - (K*L/r)^2/(2*C.c^2))*F.y/(5/3 + 3/8*(K*L/r)/C.c - (K*L/r)^3/(8*C.c^3))"),
        ("KL/r ≥ Cc (E2-2)", "F.a = 12*pi^2*E/(23*(K*L/r)^2)"),
        ("Euler com coeficiente de segurança (H1)", "F.e' = 12*pi^2*E/(23*(K*L.b/r.b)^2)"),
        ("Viga travada até Lc (F1-2)", "L.c = min(76*b.f/sqrt(F.y), 20000/((d/A.f)*F.y))"),
        ("Lb > Lc (F1-6)", "F.b = (2/3 - F.y*(l/r.T)^2/(1530000*C.b))*F.y"),
        ("(F1-7)", "F.b = 170000*C.b/(l/r.T)^2"),
        ("(F1-8)", "F.b = 12000*C.b/(l*d/A.f)"),
    ],
}
FLAMBAGEM["AISC 360-16"] = FLAMBAGEM["AISC 360-22"] = FLAMBAGEM["DNV-OS-C101 (LRFD)"] = FLAMBAGEM["AISC 360"]
FLAMBAGEM["API RP 2A-WSD"] = FLAMBAGEM["AISC ASD 1989"] + [
    ("Tubo, flambagem local, D/t > 60 (6.2.2)", "F.xe = 2*C*E*t/D"),
    ("", "F.xc = F.y*(1.64 - 0.23*(D/t)^(1/4))"),
    ("Flexão de tubo (6.2.3), D/t ≤ 10 340/Fy", "F.b = 0.75*F.y"),
]


def _aplicacao(doc: DocHtml, norma: str):
    doc.titulo("Quando se aplica")
    doc.par(APLICACAO[norma])
    doc.par(COBERTURA, italico=True)


def _flambagem_formulas(doc: DocHtml, norma: str):
    doc.titulo("Flambagem — as fórmulas, na ordem das contas")
    for nome, expr in FLAMBAGEM.get(norma, []):
        if nome:
            doc.par(nome, negrito=True)
        doc.eq(expr)


def _como_calcula(doc: DocHtml):
    doc.titulo("Análise")
    doc.par("Pórtico espacial por elementos finitos (barras com 6 graus de liberdade por nó; áreas como casca Q4). "
            "1ª ordem: um sistema linear por combinação; 2ª ordem (P-Δ) e inelástica pelo OpenSees.")
    doc.eq("K*u = F")
    doc.par("Esforços de cada barra a partir dos deslocamentos dos nós, nas estações ao longo dela.")
    doc.titulo("Tensões")
    doc.eq("sigma = P/A ± M.3/S.33 ± M.2/S.22")
    doc.eq("sigma.vm = sqrt(sigma^2 + 3*tau^2)")
    doc.titulo("Fator 0 a 1 da escala de cores (como a razão do SAP2000)")
    doc.par("Em Propriedades do gráfico → Faixa → Fator 0 a 1: cada barra é dividida pelo seu próprio limite. "
            "Marcas 0; 0,5; 0,7; 0,9; 1,0; acima de 1 aparece em magenta.")
    doc.eq("f = |sigma|/f.y")
    doc.par("Tensões: fy do material da barra.", italico=True)
    doc.eq("f = |P|/(f.y*A)")
    doc.eq("f = |V|/(0.6*f.y*A.v)")
    doc.eq("f = |M|/(f.y*Z)")
    doc.par("Esforços: esforço de escoamento do perfil (sem Z, usa S).", italico=True)
    doc.eq("f = |delta|/(L/n)")
    doc.par("Deslocamento: flecha admissível L/n (n e L em Propriedades do gráfico; L = 0 → a barra mais longa).",
            italico=True)
    doc.par("Razão (norma): a razão da verificação (F6), já de 0 a 1 — é a que vale para o projeto; o fator 0 a 1 "
            "das tensões e esforços é só a comparação com o escoamento, sem flambagem nem coeficientes.", negrito=True)


def html_topico(topico: str, proj=None, aisc: dict | None = None) -> str:
    doc = DocHtml()
    m = getattr(proj, "sap", None)
    if topico == "Como o programa calcula":
        _como_calcula(doc)
        return doc.html(topico)
    if topico == "Combinações e fatores de carga":
        doc.par("Fatores de carga de cada norma e como o programa gera as combinações a partir do tipo de cada "
                "padrão (Dead, Live, Wind… — aba Cargas). G permanente, Q variável, E ambiental, T temperatura.")
        for n in NORMAS:
            doc.partes.append(f"<h2>{html.escape(n)}</h2>")
            _fatores_norma(doc, n, getattr(m, "padroes", None) or None)
        if m is not None:
            _combos_do_modelo(doc, m)
        return doc.html(topico)
    if topico == COMPLEMENTARES[1]:
        from .referencia_icamento import conteudo
        conteudo(doc, proj)
        return doc.html(topico)
    if topico in COMPLEMENTARES:
        from .referencia_en12811 import conteudo
        conteudo(doc, proj)
        return doc.html(topico)
    e = NORMAS[topico]
    doc.par(f"{e['titulo']} — métodos: {', '.join(e['metodos'])}.", negrito=True)
    _aplicacao(doc, topico)
    _fatores_norma(doc, topico, getattr(m, "padroes", None) or None)
    _equacoes(doc, topico)
    _flambagem_formulas(doc, topico)
    if m is not None:
        _combos_do_modelo(doc, m)
        _passo_a_passo(doc, proj, topico, aisc)
    return doc.html(topico)


def html_barra(proj, f: int, r: dict) -> str:
    """Passo a passo da verificação de UMA barra (aba de análise): ficha como a do SAP2000, flambagem e interação."""
    from . import passo_a_passo as PP
    doc = DocHtml()
    norma = r.get("norma", "")
    if norma in APLICACAO:
        doc.par(APLICACAO[norma], italico=True)
    try:
        PP.barra_completa(doc, proj, f, r)
    except Exception as e:  # noqa: BLE001 — nunca derruba a janela
        doc.par(f"(passo a passo indisponível: {e})", italico=True)
    return doc.html(f"Barra {f} — {r.get('secao', '')} — {norma} ({r.get('metodo', '')}): razão "
                    f"{_br(r['razao'], 3)}")
