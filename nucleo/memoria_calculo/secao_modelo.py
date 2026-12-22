"""Partes da memória que descrevem o modelo (saíram de gerar.py, 21/dez, para cada uma poder sair do relatório):
materiais, seções (tabela e propriedades desenvolvidas), condições de contorno, modelo estrutural e carregamentos."""
from __future__ import annotations

from nucleo.memoria import br
from nucleo.projeto_rodadas import _props_tensao
from nucleo.memoria_calculo.blocos import resumo_links
from nucleo.memoria_calculo.calculos import nome_apoio, resultantes_padrao
from nucleo.memoria_calculo.constantes import GDL, G_ACEL
from nucleo.memoria_calculo import opcoes as OP, secao_memoria as SM


def escrever(doc, num, m, mats: list[str], usadas: list[str], figuras: dict, on, dados: dict | None = None):
    """on(chave) → a parte entra (opcoes.SECOES); dados = opções do relatório (detalhe das seções)."""
    if on("materiais"):
        # 4 MATERIAIS
        doc.titulo(num.sec("MATERIAIS"))
        lin = []
        for nm in mats:
            x = m.materiais[nm]
            G = x["E"] / (2 * (1 + x.get("nu", 0.3)))
            lin.append([nm, br(x["E"], 0), br(G, 0), br(x.get("nu", 0.3), 2),
                        br(x.get("Fy"), 0) if x.get("Fy") else "–",
                        br(x.get("Fu"), 0) if x.get("Fu") else "–", br(x.get("gama", 0) * 1e9 / G_ACEL, 0)])
        doc.tabela("Propriedades dos materiais", ["Material", "E (MPa)", "G (MPa)", "ν", "fy (MPa)", "fu (MPa)",
                                                  "ρ (kg/m³)"], lin)

    if on("secoes") or on("secoes_props"):
        # 5 SEÇÕES
        doc.titulo(num.sec("SEÇÕES"))
    if on("secoes"):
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
        from nucleo.lingas import tabela_memoria       # lingas: dados do elemento, não perfil (22/dez)
        tl = tabela_memoria(m)
        if tl:
            doc.par("Lingas (elemento só de tração: comprimida, fica frouxa e sem esforço; pontas sem momento):")
            doc.tabela(*tl)
    if on("secoes") or on("secoes_props"):
        doc.figura(figuras.get("secoes"), "Modelo — seções (cores) e perfis em 3D")
        if on("secoes_props"):                     # detalhado (contas) ou resumido (figura e valores) — 21/dez
            if OP.valor(dados, "detalhe_secoes") == "resumido":
                SM.resumido(doc, num, m, usadas)
            else:
                SM.escrever(doc, num, m, usadas)


    if on("contorno"):
        # 6 CONDIÇÕES DE CONTORNO
        doc.titulo(num.sec("CONDIÇÕES DE CONTORNO"))
        at = getattr(m, "atrito", {})
        lin = [[j, f"({br(m.juntas[j][0], 0)}; {br(m.juntas[j][1], 0)}; {br(m.juntas[j][2], 0)})",
                nome_apoio(r, at.get(j))]
               + ["Fixo" if x else "Livre" for x in r] for j, r in sorted(m.restricoes.items()) if any(r)]
        doc.par("Apoios do modelo (Fixo = deslocamento/giro impedido):")
        doc.tabela("Apoios", ["Nó", "Coordenadas (mm)", "Tipo"] + list(GDL), lin, fonte=7)
        if m.links:                                   # resumo por grupo (20/dez), não um link por linha
            doc.tabela("Ligações por link", ["Ligação", "Quantidade", "Conecta", "Restrição"], resumo_links(m))
        rot = [(f, b) for f, b in sorted(m.barras.items()) if b.get("rel_i") or b.get("rel_j")]
        if rot:
            doc.tabela("Barras com liberações (rótulas)", ["Barra", "Ponta I", "Ponta J"],
                       [[f, " ".join(b.get("rel_i") or ()) or "—", " ".join(b.get("rel_j") or ()) or "—"]
                        for f, b in rot])
        doc.figura(figuras.get("apoios"), "Condições de contorno")

    if on("modelo_estrutural"):
        # 7 MODELO
        doc.titulo(num.sec("MODELO ESTRUTURAL"))
        doc.par(f"{len(m.juntas)} nós, {len(m.barras)} barras ({len(usadas)} seções), {len(m.restricoes)} apoios, "
                f"{len(m.links)} links. A numeração dos nós e barras está no Apêndice A.")
        for k, leg in (("iso", "Modelo 3D — vista isométrica"), ("planta", "Vista em planta (XY)"),
                       ("elevacao", "Elevação (XZ)")):
            doc.figura(figuras.get(k), leg)
        if figuras.get("icamento") and OP.verif(dados, "icamento"):     # esboço "Içamento" (painel, 18/dez)
            from nucleo.icamento_geo import tabela as _tab_icamento
            doc.figura(figuras["icamento"], "Içamento — lingas (ângulo com a horizontal e a vertical, comprimento), "
                                            "gancho e vertical do CG")
            t = _tab_icamento(m)
            if t:
                doc.tabela(t[0], t[1], [[o, br(a, 1), br(v, 1), br(L, 3)] for o, a, v, L in t[2]])

    if on("cargas"):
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
        doc.par("A aplicação de cada carregamento (figura, forças nos nós e cargas nas barras) está no apêndice "
                "APLICAÇÃO DOS CARREGAMENTOS.")
