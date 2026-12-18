"""Gera a memória de cálculo (.docx) completa a partir do projeto analisado."""
from __future__ import annotations
import datetime as _dt
from pathlib import Path
import numpy as np
from nucleo.memoria import br
from nucleo.projeto import ANALISES, Projeto
from nucleo.projeto_rodadas import _props_tensao
from nucleo.relatorio_analise import tem as _tem
from nucleo.memoria_calculo.constantes import EQ_GERAIS, GDL, G_ACEL, PADRAO_DADOS
from nucleo.memoria_calculo.documento import _Doc, _Numero, _n, imagens_analise
from nucleo.memoria_calculo.calculos import comprimento, flechas, nome_apoio, resultantes_padrao


def gerar(proj: Projeto, saida, res: list[dict], figuras: dict | None = None, aisc: dict | None = None,
          dados: dict | None = None, analise: str | None = None, analises: list[dict] | None = None) -> Path:
    """res = relatorio_analise.resumos(...); figuras = {chave: arquivo.png} (ver interface: imagens_memoria);
    aisc = resultado de Projeto.verificar_aisc (opcional); dados = capa e parâmetros (PADRAO_DADOS);
    analises = imagens de cada resultado em 4 ângulos (interface: imagens_pptx) — Apêndice B com as fotos de cada
    análise, a linha do resultado e a escala de cores."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt
    from nucleo.conversor_sap import expandir
    from nucleo.normas import NORMAS, metodo_do_modelo, norma_do_modelo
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
        at = getattr(m, "atrito", {})
        lin = [[j, f"({br(m.juntas[j][0], 0)}; {br(m.juntas[j][1], 0)}; {br(m.juntas[j][2], 0)})", nome_apoio(r, at.get(j))]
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
        if figuras.get("icamento"):                       # esboço "Içamento" (painel do içamento, 18/dez)
            from nucleo.icamento_geo import tabela as _tab_icamento
            doc.figura(figuras["icamento"], "Içamento — lingas (ângulo com a horizontal e a vertical, comprimento), "
                                            "gancho e vertical do CG")
            t = _tab_icamento(m)
            if t:
                doc.tabela(t[0], t[1], [[o, br(a, 1), br(v, 1), br(L, 3)] for o, a, v, L in t[2]])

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
        from nucleo.passo_a_passo import barras_do_passo, titulo_barra
        todos = dados.get("passo") == "todos"
        doc.titulo(num.sub("Verificação desenvolvida de cada elemento" if todos else
                           "Verificação desenvolvida da barra mais solicitada de cada seção (pior caso)"), 2)
        for f, r_ in barras_do_passo(aisc, "todos" if todos else "pior"):
            doc.titulo(titulo_barra(f, r_), 3)
            try:                                      # ficha como a do SAP + flambagem + interação, passo a passo
                from nucleo.passo_a_passo import barra_completa
                barra_completa(doc, proj, f, r_)
            except Exception as e:  # noqa: BLE001 — detalhe é complemento; a tabela já tem o resultado
                doc.par(f"(detalhe não disponível: {e})", italico=True)

    if aisc and _tem(conteudo, "diagnostico"):            # o que falha e o que fazer (nucleo.diagnostico, 18/dez)
        from nucleo import diagnostico as DG, diagnostico_texto as DT
        DT.secao_word(doc, num.sec("DIAGNÓSTICO"), DG.diagnosticar(proj, aisc, dados.get("abrac_res"),
                                                                    analise or "1a", lim))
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
