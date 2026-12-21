"""Referência (aba 7): tópico "Içamento — DNV-ST-N001 + AISC 360-16 (completo)" — os critérios do pacote de
içamento (nucleo/icamento_criterios.py) com os valores escolhidos no modelo aberto e as fórmulas usadas, item a item."""
from __future__ import annotations

FORMULAS = [
    ("Cargas no olhal (DNV-ST-N001 P.2.6, 16.9.3.1)", [
        ("F.SD = F.est*DAF*SKL", "16.3.4.1"),
        ("F.d = F.SD*cos(nu)*gamma.c*gamma.f", "P.2.6 — γc = 1,30, γf = 1,30"),
        ("F.dl = F.SD*max(sin(nu), 0.03)*gamma.c*gamma.f", "P.2.6 e 16.9.3.1"),
        ("M.e = F.dl*h", "P.2.6"),
        ("delta = 4*tan(nu)*h/t + 1", "P.2.9.1")]),
    ("Olhal (DNV-ST-N001 Anexo P; γm = 1,15 — 5.9.8.4)", [
        ("sigma.y/gamma.m >= 0.18*sqrt(F.d*(1/D.pin - 1/D.H)*E*beta/t)", "P.2.7.2 (Dpin/DH < 0,96)"),
        ("sigma.y/gamma.m >= 0.036*sqrt(F.d*E*beta/(D.H*t))", "P.2.7.3 (Dpin/DH ≥ 0,96)"),
        ("beta' = beta*(delta - 0.3)", "P.2.7.1 (δ > 1,3)"),
        ("sigma.y/gamma.m >= 1.7*F.d/((2*R.pad - D.H)*t)", "P.2.8.1"),
        ("R.pad = (R.pl*t.pl + 2*R.ch*t.ch)/t", "P.2.5.1"),
        ("sigma.y/gamma.m >= F.d*t.ch/(1.5*t*D.ch*a)*delta", "P.2.9.1"),
        ("P.r/P.c + 8/9*(M.rx/M.cx + M.ry/M.cy) <= 1", "base: AISC 360-16 H1-1 (P.2.10.2)")]),
    ("Barras (AISC 360-16 LRFD)", [
        ("B.1 = C.m/(1 - alpha*P.r/P.e1) >= 1", "Ap. 8, A-8-3 (α = 1,0)"),
        ("P.e1 = pi^2*EI'/(L.c1)^2", "A-8-5, EI* = 0,8·τb·EI"),
        ("C.m = 0.6 - 0.4*M.1/M.2", "A-8-4 (1,0 com carga transversal)"),
        ("UF = max(H1-1; V.r/(phi.v*V.n))", "capítulos E, F, G e H")]),
    ("Soldas (AISC 360-16 J2; AWS D1.1)", [
        ("phi*R.n = 0.75*0.60*F.EXX*A.we", "J2.4, Tab. J2.5 (filete)"),
        ("A.we = w/sqrt(2)*L.w", "garganta efetiva do filete"),
        ("w >= w.min", "AWS D1.1:2020 Tab. 7.7")]),
    ("Lingas e manilhas (DNV-ST-N001 16.4, 16.5)", [
        ("F.SD <= MBL/gamma.sf", "16.4.2.1"),
        ("gamma.sf = max(gamma.h*gamma.c*gamma.r*gamma.w*gamma.m, 2.3*gamma.r*gamma.w)", "16.4.3.1"),
        ("gamma.b = 1/(1 - 0.5/sqrt(D/d))", "16.4.8.1"),
        ("F.est*SKL < WLL", "16.5.2.5"),
        ("F.SD <= min(WLL*DAF, MBL/3)", "16.5.2.6")]),
]


def conteudo(doc, proj=None) -> None:
    """Escreve o tópico no DocHtml (os valores são os do modelo aberto, ou os padrões)."""
    from . import icamento_criterios as C
    m = getattr(proj, "sap", None)
    op = C.opcoes(m) if m is not None else C.completar(None)
    doc.par(f"Pacote {C.PACOTE}: cada verificação roda sozinha ou em conjunto (Análise › Içamento). Parâmetros "
            "adotados:", negrito=True)
    doc.tabela("Códigos e critérios adotados", ["Item", "Critério"], C.criterios_tabela(op))
    doc.tabela("Verificações do pacote", ["Chave", "Verificação"], [[k, v] for k, v in C.VERIFICACOES.items()])
    for titulo, eqs in FORMULAS:
        doc.titulo(titulo, 2)
        for e, item in eqs:
            doc.eq(e, f"  ({item})")
    doc.titulo("Dados de cada olhal", 2)
    doc.tabela("Campos por olhal (padrões)", ["Campo", "Unidade", "Padrão"],
               [[r, u or "–", str(p).replace(".", ",")] for _, r, u, p in C.CAMPOS_OLHAL])
    doc.par("Premissas: chapa do olhal vertical e no plano da linga; furo centrado sobre a base; momentos das barras "
            "da análise de 1ª ordem amplificados por B1 (B2 = 1,0: a peça pendurada não tem pórtico deslocável); "
            "penetração total com a resistência do metal-base; corrosão descontada só das faces escolhidas.",
            italico=True)
