"""Relatório da análise (09/dez: "botão relatório, com a opção de gerar um relatório em Word e SMath sobre a análise;
opção de gerar um PowerPoint com imagens da análise").

- Word (.docx): a memória de cálculo (memoria.gerar) + deslocamentos, esforços e tensões máximos por combinação e as
  imagens da análise.
- SMath Studio (.sm): para cada combinação, os máximos como variáveis com unidade e a verificação da barra mais
  solicitada refeita pelo SMath (σ = P/A + M3/S33 + M2/S22 ≤ fy) — dá para conferir e mudar valores lá dentro.
- PowerPoint (.pptx): capa, quadro-resumo, um slide por imagem (deformada, esforços, tensões…) e, com a
  verificação feita, o passo a passo da barra mais solicitada de cada seção.

`resumo_rodada` junta os números; as imagens vêm da interface (renderizadas fora da tela).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .memoria import _tabela, br
from .projeto import ANALISES, Projeto
from .projeto_rodadas import _props_tensao
from . import projeto_rodadas as PR

ESFORCOS = (("P", "kN"), ("V2", "kN"), ("V3", "kN"), ("T", "kN·m"), ("M2", "kN·m"), ("M3", "kN·m"))
FORMATOS = {"word": "Word (.docx)", "smath": "SMath Studio (.sm)", "pptx": "PowerPoint (.pptx)"}

# o que entra no relatório (10/dez: "se é completo ou só o deslocamento, por exemplo")
CONTEUDOS = {"modelo": "Modelo (materiais, seções, cargas)", "desloc": "Deslocamentos", "esforcos": "Esforços",
             "tensoes": "Tensões", "reacoes": "Reações", "verificacao": "Verificação pela norma",
             "diagnostico": "Diagnóstico", "imagens": "Imagens"}          # diagnóstico: o que falha e o que fazer
PRESETS = {"Completo": list(CONTEUDOS),
           "Só resultados (sem descrição do modelo)": [k for k in CONTEUDOS if k != "modelo"],
           "Só deslocamentos": ["desloc", "imagens"], "Só esforços": ["esforcos", "imagens"],
           "Só tensões": ["tensoes", "imagens"], "Só reações": ["reacoes"],
           "Só verificação pela norma": ["verificacao", "diagnostico", "imagens"]}
# imagens marcadas por padrão para cada conteúdo
VISTAS_CONTEUDO = {"desloc": ["Deformada"], "esforcos": ["Esforço M3", "Esforço P", "Esforço V2"],
                   "tensoes": ["Tensão normal", "Tensão de von Mises"], "verificacao": ["Razão (norma)"]}


def tem(conteudo, k: str) -> bool:
    """conteudo None = completo."""
    return conteudo is None or k in conteudo


def _fy(proj: Projeto, secao: str) -> float | None:
    s = proj.sap.secoes.get(secao) or {}
    fy = (proj.sap.materiais.get(s.get("Material")) or {}).get("Fy")
    return float(fy) if fy else None


def _maior_abs(linhas, k: str) -> dict:
    """max(linhas, key=lambda d: abs(d[k])) em numpy (r26; r28: também a tabela em colunas, nucleo/resumo_colunas)."""
    from .resumo_colunas import maior_abs
    return maior_abs(linhas, k)


def resumo_rodada(proj: Projeto, rod, passo: int = -1) -> dict:
    """Máximos de uma rodada: deslocamento (junta), esforços (barra/estação), tensões (barra) e a barra mais
    solicitada (maior tensão normal) com os esforços e as propriedades da seção para refazer a conta."""
    out = {"combo": rod.combo, "analise": ANALISES.get(rod.analise, rod.analise), "motor": rod.motor}
    if rod.passos[passo].desloc is None:
        return out
    dj = proj.deslocamentos_juntas(rod, passo)
    if dj:
        r = max(dj, key=lambda d: float(np.hypot(np.hypot(d["U1"], d["U2"]), d["U3"])))
        out["desloc"] = {"junta": r["Joint"], "U1": r["U1"], "U2": r["U2"], "U3": r["U3"],
                         "total": float(np.sqrt(r["U1"] ** 2 + r["U2"] ** 2 + r["U3"] ** 2))}
    from .projeto_rodadas import esforcos_so_leitura
    from .resumo_colunas import Colunas, linhas_da_barra
    esf = esforcos_so_leitura(proj, rod, passo, Colunas)   # só lê (r26), em colunas se não estava guardada (r28)
    out["esforcos"] = {}
    for k, un in ESFORCOS:
        if esf:
            r = _maior_abs(esf, k)
            out["esforcos"][k] = {"valor": r[k], "barra": r["Frame"], "estacao": r["Station"], "unidade": un}
    reac = proj.reacoes(rod, passo)
    out["reacoes"] = {k: float(sum(r[k] for r in reac)) for k in ("F1", "F2", "F3")} if reac else {}
    g = proj.geometria(rod.combo)
    out["tensoes"] = {}
    for tipo in ("normal", "von_mises"):
        t = proj.tensao_elementos(rod, tipo, passo)
        if len(t) and t.max() > 0:
            e = int(np.argmax(t))
            out["tensoes"][tipo] = {"valor": float(t[e]), "barra": int(g["barra"][e])}
    if not out["tensoes"] and esf:                            # casca-4: em CASCAS as barras viraram cascas (sem
        out["tensoes"] = _normal_por_esforcos(proj, esf)       # tensão por elemento) — pelos esforços integrados
    from .casca_ligacoes_res import tensoes as _ligacoes      # casca-5: von Mises nas ligações em casca
    lig = _ligacoes(proj, rod, passo)
    if lig:
        out["ligacoes"] = lig
    crit = out["tensoes"].get("normal")
    if crit:                                                  # barra mais solicitada: pior estação pela tensão normal
        f = crit["barra"]
        sec = proj.sap.barras[f]["secao"]
        A, S33, S22, *_ = _props_tensao(proj.sap.secoes[sec])
        linhas = linhas_da_barra(esf, f)

        def sig(r):
            return (abs(r["P"]) * 1e3 / A if A else 0) + (abs(r["M3"]) * 1e6 / S33 if S33 else 0) + \
                   (abs(r["M2"]) * 1e6 / S22 if S22 else 0)
        r = max(linhas, key=sig)
        out["critica"] = {"barra": f, "secao": sec, "estacao": r["Station"], "P": r["P"], "M2": r["M2"],
                          "M3": r["M3"], "A": A, "S33": S33, "S22": S22, "fy": _fy(proj, sec), "sigma": sig(r)}
    return out


def _normal_por_esforcos(proj: Projeto, esf) -> dict:
    """{"normal": {"valor", "barra"}} = maior |P|/A + |M3|/S33 + |M2|/S22 das linhas de esforços (MPa) — a mesma
    conta da barra crítica; usada quando a rodada não tem tensão por elemento de barra (modelo em cascas)."""
    from .resumo_colunas import Colunas
    linhas = (esf.linha(i) for i in range(len(esf))) if isinstance(esf, Colunas) else esf
    props, melhor = {}, (0.0, None)
    for r in linhas:
        f = r["Frame"]
        b = proj.sap.barras.get(f)
        if b is None:
            continue
        if b["secao"] not in props:
            props[b["secao"]] = _props_tensao(proj.sap.secoes[b["secao"]])[:3]
        A, S33, S22 = props[b["secao"]]
        s = (abs(r["P"]) * 1e3 / A if A else 0) + (abs(r["M3"]) * 1e6 / S33 if S33 else 0) + \
            (abs(r["M2"]) * 1e6 / S22 if S22 else 0)
        if s > melhor[0]:
            melhor = (float(s), f)
    return {"normal": {"valor": melhor[0], "barra": melhor[1]}} if melhor[1] is not None else {}


def resumos(proj: Projeto, combos: list[str] | None = None, analise: str | None = None) -> list[dict]:
    """Um resumo por rodada (na ordem das combinações pedidas; sem lista = todas as rodadas)."""
    rods = PR.em_ordem(proj)
    out = []
    for (c, a), rod in rods:
        if combos is not None and c not in combos:
            continue
        if analise is not None and a != analise:
            continue
        if a == "flamb":                                      # flambagem: sem esforços/tensões a resumir
            continue
        out.append(resumo_rodada(proj, rod))
    if combos is not None:
        ordem = {c: k for k, c in enumerate(combos)}
        out.sort(key=lambda r: ordem.get(r["combo"], 1e9))
    return out


# ---- Word -----------------------------------------------------------------------------------------------------
def gerar_word(proj: Projeto, saida, res: list[dict], imagens: list[tuple[str, str]] = (), aisc: dict | None = None,
               titulo: str = "Relatório da análise estrutural") -> Path:
    from . import memoria

    def extra(d):
        if not res:
            return
        d.add_heading("Resultados máximos por combinação", 1)
        lin = []
        for r in res:
            dz = r.get("desloc")
            lin.append([r["combo"], r["analise"], f"{br(dz['total'])} (junta {dz['junta']})" if dz else "–"]
                       + [f"{br(r['esforcos'][k]['valor'])} (b{r['esforcos'][k]['barra']})" if k in r.get("esforcos", {})
                          else "–" for k in ("P", "V2", "M3")])
        _tabela(d, ["Comb.", "Análise", "δmáx (mm)", "P (kN)", "V2 (kN)", "M3 (kN·m)"], lin,
                [1.6, 3.4, 3.0, 2.8, 2.8, 3.2])
        lin = []
        for r in res:
            t = r.get("tensoes", {})
            c = r.get("critica")
            lin.append([r["combo"]] + [f"{br(t[k]['valor'], 1)} (b{t[k]['barra']})" if k in t else "–"
                                       for k in ("normal", "von_mises")]
                       + ([br(c["fy"], 0) if c and c["fy"] else "–",
                           br(c["sigma"] / c["fy"], 3) if c and c["fy"] else "–"]))
        d.add_paragraph("Tensões (estimadas pelos esforços e pelas propriedades da seção, como o \"Frame stresses\" do "
                        "SAP2000): normal = |P|/A + |M3|/S33 + |M2|/S22; von Mises = √(σ² + 3τ²).")
        _tabela(d, ["Comb.", "σ normal máx. (MPa)", "von Mises máx. (MPa)", "fy (MPa)", "σ/fy"], lin,
                [1.6, 4.0, 4.0, 2.4, 2.0])
        for r in res:
            if r.get("reacoes"):
                rr = r["reacoes"]
                d.add_paragraph(f"{r['combo']}: soma das reações F1 = {br(rr['F1'])} kN, F2 = {br(rr['F2'])} kN, "
                                f"F3 = {br(rr['F3'])} kN.")
        from .casca_ligacoes_res import word as _ligacoes_word
        _ligacoes_word(d, res, _tabela, br)                   # casca-5: quadro "Ligações (cascas)"
        _cintas_word(proj, d)
        _chumbadores_word(proj, d)

    return memoria.gerar(proj, saida, aisc, list(imagens), titulo=titulo, secoes_extra=extra)


def _cintas_word(proj: Projeto, d) -> None:
    """Quadro "Cintas" (links só à tração): tração máxima, comprimento, ângulo e a cinta recomendada (16/dez)."""
    from .cintas import resultados, texto_cinta
    from .cintas_tabela import FIXACOES, NOTA
    res = resultados(proj)
    if not res:
        return
    d.add_heading("Cintas (links que trabalham só à tração)", 1)
    lin = [[r["nome"], f"{FIXACOES[r['fixacao']][0]} (M = {br(r['M'], 1)})", br(r["L"] / 1e3, 2), br(r["angulo"], 0),
            f"{br(r['T'] / 1e3)} ({r['combo']})", ", ".join(r["frouxa"]) or "não", br(r["wll_req"] / 1e3),
            texto_cinta(r), "–" if r["especial"] else br(r["FU"], 2), f"{br(r['comercial'], 1)} m"] for r in res]
    _tabela(d, ["Link", "Fixação", "L (m)", "Âng. vert. (°)", "T k,máx (kN)", "Frouxa em", "WLL req (kN)", "Cinta",
                "FU", "Compr. comercial"], lin, [1.1, 3.0, 1.2, 1.3, 2.4, 1.8, 1.7, 2.4, 1.0, 1.6])
    d.add_paragraph("WLL req = T k,máx / M; cinta = menor capacidade de catálogo ≥ WLL req; FU = WLL req / WLL. " + NOTA)


def _chumbadores_word(proj: Projeto, d) -> None:
    """Quadro "Chumbadores" (apoios em concreto; genérico ACI 318-19 Cap. 17, produto EN 1992-4 + ETA): o
    especificado e a verificação que governa."""
    from .chumbadores import nota_relatorio, resultados, rotulo_governa
    res = resultados(proj) if getattr(proj.sap, "chumbadores", None) else []
    if not res:
        return
    d.add_heading("Chumbadores (base em concreto)", 1)
    lin = [[r["nome"], r["texto"], f"{r['combo']} (× {br(r['fator'], 1)})", br(r["Nua"] / 1e3), br(r["Vua"] / 1e3),
            br(r["razao"], 2), rotulo_governa(r), "; ".join(r["avisos"]) or "–"] for r in res]
    _tabela(d, ["Apoio", "Chumbador", "Combinação (fator)", "Nua (kN)", "Vua (kN)", "Razão", "Governa",
                "Observação"], lin, [1.1, 3.6, 2.2, 1.4, 1.4, 1.1, 2.6, 3.0])
    d.add_paragraph(nota_relatorio(res))


# ---- SMath ----------------------------------------------------------------------------------------------------
def _num(v: float, casas: int = 4) -> str:
    """Número para o SMath (ponto decimal, sem notação científica)."""
    s = f"{float(v):.{casas}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def identificacao(dados: dict | None) -> list[tuple[str, str]]:
    """Autor, verificador, aprovador e data de emissão (os que foram informados)."""
    d = dados or {}
    return [(t, str(d[k])) for k, t in (("elaborado", "Autor"), ("verificado", "Verificador"),
                                         ("aprovado", "Aprovador"), ("data", "Data de emissão")) if d.get(k)]


def gerar_smath(proj: Projeto, saida, res: list[dict], titulo: str = "Relatório da análise estrutural",
                aisc: dict | None = None, analises: list[dict] | None = None, passo: str = "pior",
                dados: dict | None = None) -> Path:
    """aisc = verificação pela norma: acrescenta o passo a passo da barra mais solicitada de cada seção com as contas
    vivas (o SMath refaz; nucleo/smath_passo). analises = imagens de cada resultado em 4 ângulos (interface:
    imagens_pptx): uma seção com as fotos de cada análise e a escala de cores."""
    from .smath import Relatorio
    dados = dados or {}
    conteudo = dados.get("conteudo")
    titulo = dados.get("titulo") or titulo
    r = Relatorio(titulo, autor=dados.get("elaborado") or "OpenFriM")
    ident = identificacao(dados)
    if ident:
        r.texto("; ".join(f"{a}: {b}" for a, b in ident) + ".", alinhamento="left")
    r.texto(f"Modelo: {proj.resumo()}.")
    r.texto("Valores máximos de cada combinação analisada. A barra mais solicitada é verificada aqui mesmo pelo "
            "SMath (tensão normal na fibra extrema, com os esforços da estação mais solicitada) — os valores podem "
            "ser alterados para conferência.")
    for k, x in enumerate(res, 1):
        r.titulo(f"{k}. Combinação {x['combo']} — {x['analise']}", nivel=1)
        dz = x.get("desloc") if tem(conteudo, "desloc") else None
        if dz:
            r.atribuir("δ.max", f"{_num(dz['total'], 3)}'mm", f"Deslocamento máximo (junta {dz['junta']})")
        esf = x.get("esforcos", {}) if tem(conteudo, "esforcos") else {}
        if esf:
            with r.area("Esforços máximos (valor absoluto, barra)", recolhida=False):
                for nome, un in ESFORCOS:
                    if nome in esf:
                        e = esf[nome]
                        u = "'kN" if un == "kN" else "'kN*'m"
                        r.atribuir(f"{nome}.max", f"{_num(abs(e['valor']), 3)}{u}",
                                   f"barra {e['barra']}, estação {br(e['estacao'], 0)} mm")
        c = x.get("critica") if tem(conteudo, "tensoes") else None
        if not c:
            continue
        r.titulo(f"Barra mais solicitada: {c['barra']} ({c['secao']}), estação {br(c['estacao'], 0)} mm", nivel=2)
        r.atribuir("A", f"{_num(c['A'], 2)}'mm^2", "Área da seção")
        if c["S33"]:
            r.atribuir("S.33", f"{_num(c['S33'], 1)}'mm^3", "Módulo elástico (eixo 3)")
        if c["S22"]:
            r.atribuir("S.22", f"{_num(c['S22'], 1)}'mm^3", "Módulo elástico (eixo 2)")
        r.atribuir("N", f"{_num(abs(c['P']), 3)}'kN", "Força normal |P|")
        r.atribuir("M.3", f"{_num(abs(c['M3']), 4)}'kN*'m", "Momento |M3|")
        r.atribuir("M.2", f"{_num(abs(c['M2']), 4)}'kN*'m", "Momento |M2|")
        termos = ["N/A"] + (["M.3/S.33"] if c["S33"] else []) + (["M.2/S.22"] if c["S22"] else [])
        r.calcular("σ", " + ".join(termos), unidade="MPa", descricao="Tensão normal máxima", casas=2)
        if c["fy"]:
            r.atribuir("f.y", f"{_num(c['fy'], 1)}'MPa", "Tensão de escoamento do material")
            r.calcular("u", "σ/f.y", descricao="Utilização σ/fy", casas=3)
            r.verificar("σ <= f.y", "1 = atende (σ ≤ fy), 0 = não atende")
    if aisc and tem(conteudo, "diagnostico"):         # o que falha e o que fazer (como no Word, 18/dez)
        from .diagnostico_texto import secao_smath
        secao_smath(r, "Diagnóstico", _diagnostico(proj, aisc, dados))
    if analises and tem(conteudo, "imagens"):
        from .estado_arquivo import existe
        from .pptx_analises import legenda_da_analise
        r.titulo("Imagens das análises", nivel=1)
        for a in analises:
            vistas = [(arq, nome) for nome, arq in a.get("vistas", []) if arq and existe(arq)]
            if not vistas:
                continue
            r.titulo(a["titulo"], nivel=2)
            if a.get("cab"):
                r.texto(a["cab"], alinhamento="left")
            leg = legenda_da_analise(a)
            r.imagens(vistas[:4], colunas=2, lateral=(leg, 130) if leg else None)   # escala de cores à direita
    if tem(conteudo, "verificacao"):
        from .relatorio_normas import smath as _por_norma      # por norma e só barras acima da razão (21/dez)
        _por_norma(r, proj, aisc, dados, passo)
    return r.salvar(saida)


def _diagnostico(proj: Projeto, aisc: dict, dados: dict) -> dict:
    """Diagnóstico (nucleo.diagnostico) com as abraçadeiras já analisadas (dados["abrac_res"]) e o limite de flecha."""
    from .diagnostico import diagnosticar
    return diagnosticar(proj, aisc, dados.get("abrac_res"), "1a", float(dados.get("limite_flecha", 360.0) or 360.0))


# ---- PowerPoint -----------------------------------------------------------------------------------------------
def gerar_pptx(proj: Projeto, saida, res: list[dict], imagens: list[tuple[str, str]],
               titulo: str = "Análise estrutural", aisc: dict | None = None,
               analises: list[dict] | None = None, passo: str = "pior", dados: dict | None = None) -> Path:
    """aisc = verificação pela norma (Projeto.verificar_aisc): acrescenta o passo a passo da barra mais solicitada de
    cada seção (ficha como a do SAP2000, flambagem e interação) depois das imagens. analises = [{"titulo", "cab",
    "vistas": [(ângulo, png)], "legenda"}]: um slide por resultado com as imagens de vários ângulos e título, texto e
    escala de cores como peças editáveis (nucleo/pptx_analises)."""
    from pptx import Presentation
    from pptx.util import Emu, Inches, Pt
    saida = Path(saida)
    from .pptx_rapido import acelerar
    ap = acelerar(Presentation())                     # imagens sem busca quadrática no pacote (r34)
    ap.slide_width, ap.slide_height = Inches(13.333), Inches(7.5)          # 16:9
    s = ap.slides.add_slide(ap.slide_layouts[0])
    dados = dados or {}
    conteudo = dados.get("conteudo")
    s.shapes.title.text = dados.get("titulo") or titulo
    s.placeholders[1].text = "\n".join([f"{a}: {b}" for a, b in identificacao(dados)]
                                       + [f"{proj.arquivo.name} — gerado pelo OpenFriM"])
    if res:
        s = ap.slides.add_slide(ap.slide_layouts[5])
        s.shapes.title.text = "Resultados máximos"
        cols = [("Comb.", None), ("Análise", None), ("δmáx (mm)", "desloc"), ("M3 máx (kN·m)", "esforcos"),
                ("σ normal (MPa)", "tensoes"), ("von Mises (MPa)", "tensoes"), ("σ/fy", "tensoes")]
        usar = [j for j, (_, k) in enumerate(cols) if k is None or tem(conteudo, k)]
        cab = [cols[j][0] for j in usar]
        tb = s.shapes.add_table(len(res) + 1, len(cab), Inches(0.5), Inches(1.5), Inches(12.3),
                                Inches(0.4) * (len(res) + 1)).table
        for j, t in enumerate(cab):
            tb.cell(0, j).text = t
        for i, x in enumerate(res, 1):
            t, c = x.get("tensoes", {}), x.get("critica")
            vals = [x["combo"], x["analise"], br(x["desloc"]["total"]) if x.get("desloc") else "–",
                    br(abs(x["esforcos"]["M3"]["valor"])) if "M3" in x.get("esforcos", {}) else "–",
                    br(t["normal"]["valor"], 1) if "normal" in t else "–",
                    br(t["von_mises"]["valor"], 1) if "von_mises" in t else "–",
                    br(c["sigma"] / c["fy"], 3) if c and c.get("fy") else "–"]
            vals = [vals[j] for j in usar]
            for j, v in enumerate(vals):
                tb.cell(i, j).text = str(v)
        for row in tb.rows:
            for cel in row.cells:
                for p in cel.text_frame.paragraphs:
                    p.font.size = Pt(12)
    if analises and tem(conteudo, "imagens"):
        from .pptx_analises import slide_analise
        for a in analises:
            slide_analise(ap, a["titulo"], a.get("cab", ""), a["vistas"], a.get("legenda"))
    for arq, leg in imagens:
        s = ap.slides.add_slide(ap.slide_layouts[5])
        s.shapes.title.text = leg
        s.shapes.title.text_frame.paragraphs[0].font.size = Pt(24)
        from PIL import Image
        with Image.open(arq) as im:
            w, h = im.size
        larg_max, alt_max = Inches(12.3), Inches(5.6)
        esc = min(larg_max / w, alt_max / h)
        lw, lh = int(w * esc), int(h * esc)
        s.shapes.add_picture(str(arq), Emu(int((ap.slide_width - lw) / 2)), Inches(1.6), Emu(lw), Emu(lh))
    if aisc and tem(conteudo, "verificacao"):
        from .relatorio_normas import pptx as _por_norma
        _por_norma(ap, proj, aisc, dados, passo)
    if aisc and tem(conteudo, "diagnostico"):         # o que falha e o que fazer (como no Word, 18/dez)
        from .diagnostico_texto import secao_pptx
        secao_pptx(ap, "Diagnóstico", _diagnostico(proj, aisc, dados))
    saida.parent.mkdir(parents=True, exist_ok=True)
    from nucleo.idioma.documentos import traduzir_pptx
    traduzir_pptx(ap)                                  # outro idioma (nucleo/idioma); português: nada
    from .pptx_salvar import salvar
    salvar(ap, str(saida))                             # r39: fotos sem o zlib de novo (as partes iguais)
    return saida
