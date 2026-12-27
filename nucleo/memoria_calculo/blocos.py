"""Blocos da memória de cálculo (20/dez): folha de dados (autor = verificador = aprovador quando só o autor é
informado; registro profissional e ART; revisão só se informada), tabela de critérios de verificação, legenda das
variáveis de cada equação ("onde:"), resumo dos links por grupo, carregamento com figura e tabela lado a lado e a
tabela por perfil com as razões pelas normas e o critério de comprimento."""
from __future__ import annotations

from pathlib import Path

from nucleo.memoria import br
from nucleo.memoria_calculo import simbolos as _simbolos

ALTURA_FIG_CM = 7.5           # altura máxima da figura do carregamento (3 casos curtos por página)
onde = _simbolos.onde       # legenda "onde:" de cada equação (em simbolos: sem dependências)
MAX_LINHAS_LADO = 12          # forças nos nós: até isto, tabela ao lado da figura; mais, uma embaixo da outra


def pessoas(dados: dict) -> list[tuple[str, str]]:
    """[(papel, texto)] — verificador e aprovador = autor quando não informados; registro e ART junto do autor.
    Com engenheiro responsável informado (23/dez, capa ajustada pelo usuário): "Engenheiro Responsável" e o
    registro numa linha própria com o conselho como rótulo (ex.: CREA-XX), no lugar de autor/verificador/aprovador."""
    resp = str(dados.get("responsavel") or "").strip()
    if resp:
        reg, art = str(dados.get("registro") or "").strip(), str(dados.get("art") or "").strip()
        rot = str(dados.get("conselho") or "").strip() or "Registro profissional"
        return [("Engenheiro Responsável", resp), *([(rot, reg)] if reg else []), *([("ART nº", art)] if art else [])]
    autor =str(dados.get("elaborado") or "").strip()
    reg = [x for x in (str(dados.get("registro") or "").strip(), (f"ART nº {dados['art']}" if str(dados.get("art") or
                                                                                                  "").strip() else ""))
           if x]
    nome = autor + (f" ({'; '.join(reg)})" if reg and autor else "; ".join(reg) if reg else "")
    out = [("Autor", nome or "—")]
    for k, papel in (("verificado", "Verificador"), ("aprovado", "Aprovador")):
        v = str(dados.get(k) or "").strip()
        out.append((papel, v or nome or "—"))
    return out


def capa(doc, dados: dict, data: str, modelo: str):
    """Folha de dados e (se houver revisão informada) o índice de revisões."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt
    d = doc.d
    t = d.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr = t.add_run("MEMÓRIA DE CÁLCULO")
    rr.bold, rr.font.size = True, Pt(20)
    rev = str(dados.get("revisao") or "").strip()
    capa_ = [("Nº", dados["numero"]), ("Título", dados["titulo"]), ("Cliente", dados["cliente"] or "—"),
             ("Projeto", dados["projeto"] or "—"), ("Modelo", modelo), *([("Revisão", rev)] if rev else []),
             ("Data de emissão", data), *pessoas(dados)]
    tc = d.add_table(rows=len(capa_), cols=2)
    tc.style = "Table Grid"
    for i, (k, v) in enumerate(capa_):
        tc.cell(i, 0).text = k
        tc.cell(i, 1).text = str(v)
        tc.cell(i, 0).paragraphs[0].runs[0].bold = True
    d.add_paragraph()
    revs = dados.get("revisoes")
    if revs is None:
        revs = [(rev, "Emissão original", data)] if rev else []
    if revs:
        doc.par("Índice de revisões", negrito=True)
        tr = d.add_table(rows=1 + len(revs), cols=3)
        tr.style = "Table Grid"
        for j, a in enumerate(("Rev.", "Descrição", "Data")):
            tr.cell(0, j).text = a
        for i, linha in enumerate(revs, 1):
            for j, v in enumerate(linha):
                tr.cell(i, j).text = str(v)


def justificar(doc):
    """Texto corrido justificado (ABNT; ou o alinhamento escolhido no relatório): parágrafos sem alinhamento próprio
    e que não são título nem legenda."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH as W
    al = {"justificado": W.JUSTIFY, "esquerda": W.LEFT, "centro": W.CENTER, "direita": W.RIGHT}.get(
        getattr(doc, "alinhamento", "justificado"), W.JUSTIFY)
    nomes: dict = {}                                 # estilo → nome (o python-docx procura o estilo a cada p.style)
    for p in doc.d.paragraphs:
        if p.alignment is not None:
            continue
        sid = p._p.style
        if sid not in nomes:
            nomes[sid] = p.style.name
        if not nomes[sid].startswith(("Heading", "Caption", "Title", "TOC")) and p.text:
            p.alignment = al


def criterios(doc, linhas: list[tuple[str, str]]):
    doc.tabela("Critérios de análise e verificação", ["Critério", "Adotado"], [list(x) for x in linhas])


def resumo_links(m) -> list[list]:
    """Links agrupados por propriedade e pelas seções que ligam: [tipo, quantidade, conecta, graus]."""
    from nucleo.memoria_calculo.constantes import GDL
    sec_no: dict = {}
    for b in m.barras.values():
        for j in (b["i"], b["j"]):
            sec_no.setdefault(j, set()).add(b["secao"])
    grupos: dict = {}
    for lk in m.links.values():
        lado = sorted(" / ".join(sorted(sec_no.get(j, {"nó sem barra"}))) for j in (lk["i"], lk["j"]))
        chave = (lk.get("prop", ""), tuple(lado))
        grupos.setdefault(chave, []).append(lk)
    out = []
    for (prop, lado), lks in sorted(grupos.items(), key=lambda x: (-len(x[1]), x[0])):
        gdl = m.props_link.get(prop, {}).get("gdl", [True] * 6)
        tipo = "Link rígido" if all(x is True for x in gdl) else f"Link {prop}"
        out.append([tipo, len(lks), f"{lado[0]} ↔ {lado[1]}", "–".join(g for g, x in zip(GDL, gdl) if x is not None)
                    if any(x is not None for x in gdl) else "—"])
    return out


def lado_a_lado(doc, figura, legenda: str, titulo_tab: str, cab: list, linhas: list, rodape: str = ""):
    """Figura (≈ 58 %) à esquerda e a tabela de forças à direita, numa tabela de 2 colunas sem borda."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt
    from nucleo.memoria_calculo.documento import _tabela_inteira
    if not figura or not Path(figura).exists():
        doc.tabela(titulo_tab, cab, linhas)
        if rodape:
            doc.par(rodape)
        return
    t = doc.d.add_table(rows=1, cols=2)
    esq, dir_ = t.cell(0, 0), t.cell(0, 1)
    esq.width, dir_.width = Cm(9.5), Cm(7.0)
    p = esq.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    img = p.add_run().add_picture(str(figura), width=Cm(9.2))
    if img.height > Cm(ALTURA_FIG_CM):                        # 3 casos curtos por página A4
        img.width = int(img.width * Cm(ALTURA_FIG_CM) / img.height)
        img.height = Cm(ALTURA_FIG_CM)
    q = dir_.paragraphs[0]
    q.add_run(titulo_tab).bold = True
    tt = dir_.add_table(rows=1 + len(linhas), cols=len(cab))
    tt.style = "Table Grid"
    for j, c in enumerate(cab):
        tt.cell(0, j).text = str(c)
    for i, lin in enumerate(linhas, 1):
        for j, v in enumerate(lin):
            tt.cell(i, j).text = str(v)
    for c in tt._cells:
        for par in c.paragraphs:
            for r in par.runs:
                r.font.size = Pt(7)
    if rodape:
        dir_.add_paragraph(rodape)
    _tabela_inteira(t)
    doc.legenda("Figura", legenda)


def tabela_por_perfil(doc, aisc: dict):
    """Por perfil: maior razão (barra, combinação), razões pelas duas normas quando houver e o critério de
    comprimento de flambagem usado."""
    por: dict = {}
    for f, r in aisc.items():
        if r["razao"] > por.get(r["secao"], (None, {"razao": -1}))[1]["razao"]:
            por[r["secao"]] = (f, r)
    lin = []
    for sec, (f, r) in sorted(por.items(), key=lambda x: -x[1][1]["razao"]):
        d = r.get("detalhes") or {}
        rz = d.get("razoes_normas") or {}
        k = d.get("kl_global")
        lam = br(k["lambda"], 2) + (f" (parte {k['parte']})" if k.get("partes") else "") if k else ""
        crit = (f"flambagem global: λ = {lam}, KL2 = {br(k['KL2'] / 1e3, 2)} m" if k else
                f"K = 1, L do objeto = {br(r['L'] / 1e3, 2)} m")
        lin.append([sec, f, r["combo"], br(r["razao"], 3), br(rz.get("NBR 8800:2008"), 3) if rz else "–",
                    br(rz.get("NBR 14762:2010"), 3) if "NBR 14762:2010" in rz else "–", crit])
    doc.tabela("Maior razão de cada perfil e critério de comprimento de flambagem",
               ["Perfil", "Barra", "Comb.", "Razão", "NBR 8800", "NBR 14762", "Comprimento de flambagem"], lin)


def figura_e_contas(doc, figura, legenda: str, contas: list[tuple[str, str]]):
    """Figura à esquerda (≤ 7,5 cm de altura) e as contas (equações do Word) à direita, numa tabela de 2 colunas sem
    borda; sem figura, só as contas."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm
    from nucleo.equacao_word import bloco
    from nucleo.memoria_calculo.documento import _tabela_inteira
    if not figura or not Path(figura).exists():
        for e, s in contas:
            doc.eq(e, s)
        return None
    t = doc.d.add_table(rows=1, cols=2)
    esq, dir_ = t.cell(0, 0), t.cell(0, 1)
    esq.width, dir_.width = Cm(9.5), Cm(7.0)
    p = esq.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    img = p.add_run().add_picture(str(figura), width=Cm(9.2))
    if img.height > Cm(ALTURA_FIG_CM):
        img.width = int(img.width * Cm(ALTURA_FIG_CM) / img.height)
        img.height = Cm(ALTURA_FIG_CM)
    for e, s in contas:
        bloco(dir_, e, s, recuo_cm=0.1)
    _tabela_inteira(t)
    doc.legenda("Figura", legenda)
    return t


def paragrafos(texto: str) -> list[str]:
    """Texto livre (introdução) → parágrafos: separa nas quebras de linha (simples ou em branco) e apara os
    espaços — quebra manual dentro de parágrafo justificado estica a última linha no Word."""
    import re
    return [re.sub(r"[ \t]+", " ", x).strip() for x in re.split(r"\s*\n\s*", str(texto or "")) if x.strip()]


def _fator(v: float) -> str:
    s = f"{abs(v):.4f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def expressao_combinacao(fatores) -> str:
    """[(padrão, fator)] → "1,25 DEAD + 1,5 PISO − 0,9 VENTO" (só fatores ≠ 0; padrão repetido é somado)."""
    soma: dict = {}
    for p, f in fatores:
        soma[p] = soma.get(p, 0.0) + float(f)
    out = ""
    for p, f in soma.items():
        if abs(f) < 1e-12:
            continue
        txt = f"{_fator(f)} {p}"
        out += (" − " if f < 0 else " + ") + txt if out else ("−" if f < 0 else "") + txt
    return out or "—"


def tabela_combinacoes(doc, m, combos: list[str]):
    """Combinações legíveis: uma linha por combinação com a soma dos padrões de fator ≠ 0 (a tabela longa e
    estreita vai lado a lado — _Doc.tabela)."""
    from nucleo.conversor_sap import expandir
    lin = []
    for c in combos:
        try:
            lin.append([c, expressao_combinacao(expandir(m, c))])
        except Exception:  # noqa: BLE001 — combinação não linear: só o nome
            lin.append([c, "—"])
    from nucleo.normas.envoltoria_aco import linhas_tabela      # envoltória marcada para o aço (erros-24)
    lin += linhas_tabela(m, combos)
    doc.tabela("Combinações (fatores dos carregamentos)", ["Combinação", "Fatores"], lin, fonte=8)
