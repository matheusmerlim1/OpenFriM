"""Referência (aba 7) da EN 12811-1:2003 (com a errata do CEN; UNE-EN 12811-1:2005): explicação PRÓPRIA (sem texto
da norma) do que o programa usa no andaime de tubo e abraçadeira — escopo, coeficientes parciais, abraçadeiras
(Anexo C, expressões (10) e (11) com a errata), tubos (equação (9)), flechas (6.3) e como se junta à AISC 360 da
memória em SMath. Os números vêm de nucleo.normas.en12811 e nucleo.abracadeiras."""
from __future__ import annotations

from nucleo import abracadeiras as AB
from nucleo import feixe_conjunto as FC
from nucleo.normas import en12811 as EN


def _br(v, casas=2) -> str:
    return f"{float(v):.{casas}f}".replace(".", ",")


def _escopo(doc) -> None:
    doc.titulo("Quando se aplica")
    doc.par("Andaimes de trabalho e de acesso montados com tubos soltos de Ø 48,3 mm e abraçadeiras (tubo e "
            "braçadeira), e andaimes de componentes pré-fabricados no que a EN 12810 não cobre. A norma fixa as "
            "classes de carga, as cargas de vento e de proteção lateral, os coeficientes parciais e as verificações "
            "de tubos, ligações e flechas. Não trata de escoramentos (EN 12812) nem de cálculo de fundações.")
    doc.tabela("Tubos soltos Ø 48,3 mm — mínimos nominais", ["Item", "Material", "fy mínimo (MPa)", "Parede mínima (mm)"],
               [[i, mat, _br(fy, 0), _br(t, 1)] for i, mat, fy, t in EN.TUBO_MIN])


def _coeficientes(doc) -> None:
    doc.titulo("Coeficientes parciais (10.3.2)")
    doc.tabela("γF — ações (10.3.2.1)", ["Situação", "γF"], [[k, _br(v, 1)] for k, v in EN.GAMA_F.items()])
    doc.tabela("γM — resistência (10.3.2.2)", ["Situação", "γM"], [[k, _br(v, 1)] for k, v in EN.GAMA_M.items()])
    doc.par("O programa roda as combinações CARACTERÍSTICAS (sem fatores) e multiplica os esforços por γF; a "
            "resistência característica é dividida por γM.")
    doc.eq("E.d = gamma.F*E.k")
    doc.eq("R.d = R.k/gamma.M")


def _abracadeiras(doc) -> None:
    doc.titulo("Abraçadeiras (10.3.3.5 e Anexo C)")
    doc.par("Cada esforço de cálculo na abraçadeira (escorregamento Fs, arrancamento Fp, momento cruciforme MB, "
            "momento de rotação MT) não pode passar da resistência de cálculo Rk/γM da Tabela C.1. Com esforços "
            "combinados, vale também a interação da ortogonal (10) ou da luva (11).")
    lin = []
    for t, nome in (("RA", "Ortogonal (RA)"), ("SW", "Giratória (SW)"), ("SF", "Luva de atrito (SF)"),
                    ("PA", "Paralela (PA)")):
        for cl in ("A", "B", "AA", "BB"):
            rk = AB.TABELA_C1[t].get(cl)
            if rk:
                lin.append([nome, cl] + [_br(rk[k], 2) if k in rk else "–" for k in ("Fs", "Fp", "MB", "MT")])
    doc.tabela("Valores característicos usados (kN, kN·m)", ["Tipo", "Classe", "Fs,k", "Fp,k", "MB,k", "MT,k"], lin)
    doc.par("Ortogonal (RA), expressão (10):", negrito=True)
    doc.eq("(F.s1 + F.s2)/(2*F.sd) + F.p/F.pd + M.B/(2*M.Bd) <= 1", "  (10), com a errata do CEN")
    doc.par("Luva (SF), expressão (11):", negrito=True)
    doc.eq("F.s/(2*F.sd) + M.B/M.Bd <= 1", "  (11)")
    doc.par(f"Errata do CEN (aviso nacional da BS EN; já incorporada na UNE-EN 12811-1:2005): o divisor do momento na "
            f"(10) é {_br(AB.DIV_MB_10, 1)}·MB,d (o texto de 2003 trazia 2,4) e a luva de atrito classe B tem "
            f"MB,k = {_br(AB.TABELA_C1['SF']['B']['MB'], 1)} kN·m (2003 trazia 2,4). O programa usa os valores "
            "corrigidos.", italico=True)
    doc.par("Hipótese do programa (padrão): abraçadeiras que escorregam e giram — o 10.2.3.4.1 aceita tomar a "
            "ligação como articulada no lugar da rigidez real, a favor da segurança. Então a abraçadeira não passa "
            "momento: MB e MT são nulos e não se verificam, nem a expressão (10). A verificação é a do "
            "escorregamento, Fs,d ≤ Fs,k/γM (Tabela C.1, pelo tipo e pela classe): na ortogonal, ao longo de cada um "
            "dos dois tubos; na giratória e na paralela, a maior das duas. Classe A e cunha não podem ser tomadas "
            "como transmitindo momento de rotação (10.2.3.4.2).")
    doc.par("Arrancamento Fp: o 10.2.3.4.1 mantém Fs e Fp na abraçadeira que gira; o programa mostra Fp e Fp/Fp,d "
            "como informação (tabela e memória), sem governar a razão, e avisa se Fp passar de Fp,d.")
    doc.par("No modelo, a barra curta da abraçadeira (do eixo de um tubo ao do outro) gira livre em torno de cada "
            "tubo e quase não tem torção: não torce nenhum tubo nem passa momento cruciforme. Sobra só o braço da "
            "própria força entre os eixos, que vai para a flexão do tubo — é o mesmo braço do ensaio de "
            "escorregamento (EN 74), já coberto por Fs,k. Tubo preso por uma abraçadeira só (sem apoio) não fica "
            "de pé com ela girando: essa abraçadeira fica rígida no modelo, com aviso, e é verificada também a "
            "momento (MB, MT e (10)) — como no caminho de abraçadeira rígida, que não é o padrão.", italico=True)


def _tubos(doc, proj=None) -> None:
    doc.titulo("Tubos — interação de seção (10.3.3.2, equação (9))")
    doc.par("Com os esforços de cálculo de cada estação do tubo, o momento resultante não pode passar do momento "
            "plástico reduzido pela força normal. A equação só vale com o cortante até um terço do plástico; acima "
            "disso o programa avisa.")
    doc.eq("M.plNd = M.pld*cos(pi/2*N/N.pld)", "  (9)")
    doc.eq("M <= M.plNd")
    doc.eq("V <= V.pld/3")
    doc.par("Resistências características do tubo (como na B.4 da norma; o teto de 1,25 para αpl, que a norma dá para "
            "o fuste das bases reguláveis, é adotado também nos tubos, a favor da segurança):", negrito=True)
    doc.eq("W.el = pi*(D^4 - d.i^4)/(32*D)", "  (B.2)")
    doc.eq("W.pl = (D^3 - d.i^3)/6", "  (B.3)")
    doc.eq("N.plk = A*f.y", "  (B.10)")
    doc.eq("M.plk = min(1.25, W.pl/W.el)*W.el*f.y", "  (B.11)")
    doc.eq("V.plk = 2*A*f.y/(pi*sqrt(3))", "  (B.12)")
    doc.eq("N.pld = N.plk/gamma.M")
    doc.par("Razão do programa: M/Mpl,N,d (com |N| ≥ Npl,d: |N|/Npl,d + M/Mpl,d, sempre acima de 1); o cortante entra "
            "como V/Vpl,d. Feixe de n tubos sem ação conjunta: esforços ÷ n.", italico=True)
    doc.par("Feixe em ação conjunta (hipótese de projeto do programa, padrão): " + FC.HIPOTESE + " Na equação (9) "
            "entra o tubo mais solicitado do feixe (N/n mais a parcela da flexão do conjunto, A0·M·d/I).", italico=True)
    doc.par("A equação (9) é só de SEÇÃO: a flambagem dos tubos continua pela AISC 360 E3 (com a interação H1-1), como "
            "na memória em SMath; a EN 12811-1 manda considerar as deformações (10.3.1: 2ª ordem ou amplificação).",
            negrito=True)
    _exemplo(doc, proj)


def _exemplo(doc, proj) -> None:
    m = getattr(proj, "sap", None)
    tubos = sorted({s for s in (m.secoes if m is not None else {}) if str(m.secoes[s].get("Shape", "")) == "Pipe"})
    if not tubos:
        p = EN.plasticas(48.3, 3.2, 235.0)
        nome, fy = "Ø 48,3 × 3,2 (exemplo, fy = 235 MPa)", 235.0
        lin = [[nome] + _linha(p)]
    else:
        lin = []
        for s in tubos[:6]:
            sec = m.secoes[s]
            fy = float(m.materiais.get(sec.get("Material"), {}).get("Fy", 235.0) or 235.0)
            try:
                lin.append([f"{s} (fy = {_br(fy, 0)} MPa)"] + _linha(EN.plasticas(float(sec.get("t3", 0)),
                                                                                   float(sec.get("tw", 0)), fy)))
            except ValueError:
                continue
    if lin:
        doc.tabela("Resistências de cálculo dos tubos" + (" do modelo" if tubos else ""),
                   ["Tubo", "A (mm²)", "Wel (mm³)", "Wpl (mm³)", "αpl", "Npl,d (kN)", "Mpl,d (kN·m)", "Vpl,d (kN)"], lin)


def _linha(p: dict) -> list[str]:
    g = EN.GAMA_M_ELU
    return [_br(p["A"], 1), _br(p["Wel"], 0), _br(p["Wpl"], 0), _br(p["alfa"], 3), _br(p["Npl_k"] / g / 1e3, 2),
            _br(p["Mpl_k"] / g / 1e6, 3), _br(p["Vpl_k"] / g / 1e3, 2)]


def _flechas(doc) -> None:
    doc.titulo("Flechas (6.3, ELS com γF = γM = 1,0) e proteção lateral (10.3.3.4)")
    doc.tabela("Limites", ["Item", "O que", "Limite"], [list(f) for f in EN.FLECHAS])


def _com_aisc(doc) -> None:
    doc.titulo("Como o programa junta EN 12811-1 e AISC 360 (memória em SMath)")
    for t in ("Análise do pórtico espacial com as combinações características do modelo (tubos contínuos e "
              "abraçadeiras que giram, que só passam força).",
              "Tubos: AISC 360 ASD — compressão com flambagem E3 (K = 1, comprimento entre abraçadeiras), flexão F8 e "
              "interação H1-1 (Ω = 1,67) — e, em paralelo, a equação (9) da EN 12811-1 com esforços × γF e γM = 1,1.",
              "Abraçadeiras: EN 12811-1 Anexo C, esforços × γF = 1,5 e Rk/γM com γM = 1,1 — escorregamento (Fp "
              "informativo); a expressão (10) corrigida só na abraçadeira rígida.",
              "Quadro-resumo da memória: as linhas da AISC, as da equação (9) e as das abraçadeiras; o andaime atende "
              "só se todas ficam com FU ≤ 1."):
        doc.item(t)


def conteudo(doc, proj=None) -> None:
    """Escreve a referência completa em doc (DocHtml de nucleo.referencia)."""
    doc.par(f"{EN.TITULO} — norma de avaliação do andaime de tubo e abraçadeira, junto com a AISC 360.", negrito=True)
    _escopo(doc)
    _coeficientes(doc)
    _abracadeiras(doc)
    _tubos(doc, proj)
    _flechas(doc)
    _com_aisc(doc)
