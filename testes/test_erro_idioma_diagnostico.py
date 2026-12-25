"""Seção DIAGNÓSTICO da memória (quando algo reprova) em en/es com português (25/dez):
- motor de tradução: os modelos que começam por campo ("{} — {}: razão {} ({}). Falha por {}.") vinham depois de
  todos os de prefixo e um curto ("Barra {}") pegava a frase inteira — agora o mais específico primeiro entre todos;
- "— nó 4"/"barra 1 (P)": onde/maiores esforços traduzidos na montagem (modelos "nó {}", "barra {}");
- "força normal (65 %) + flexão no eixo principal menor…", "flexão m resultante": o nome da parcela era passado a
  minúsculas antes de traduzir (diagnostico._termo: traduz e só a 1ª letra minúscula);
- "(4 barras)" do veredito, "2 pilar(es) falham … e deslocamento horizontal …": pedaços traduzidos onde são montados."""
import re
import zipfile

import numpy as np
import pytest

pytest.importorskip("docx")
PT = re.compile(r"[ãõçêô]|\b(não|são|eixo|nó|razão|falha|falham|pilar(es)?|tração|compressão|deslocamento|força|"
                r"flexão|barras|dos|das|ao|à|às|pelo|pela)\b", re.I)


@pytest.fixture
def idioma():
    from nucleo import idioma as I
    yield I.definir
    I.definir("pt")


def _diagnostico(tmp_path, caso: str, fator: float) -> list[str]:
    from nucleo import memoria_mc
    from nucleo import relatorio_analise as R
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes import bateria_sap_modelos as A
    m = A.CASOS[caso]()
    for p in m.padroes.values():                         # cargas multiplicadas: a estrutura reprova
        p.nos = [(n, fator * np.asarray(v, float)) for n, v in p.nos]
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    aisc = pj.verificar_aisc("1a", True, "interno")
    assert max(r["razao"] for r in aisc.values()) > 1
    res = R.resumos(pj, list(pj.combos_aco())[:1], "1a")
    p = memoria_mc.gerar(pj, tmp_path / "m.docx", res, {}, aisc, {"data": "01/01/2026"}, "1a")
    x = zipfile.ZipFile(p).read("word/document.xml").decode("utf-8")
    ws = [w.replace("&amp;", "&").replace("&gt;", ">") for w in re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", x)]
    k = next(i for i, w in enumerate(ws) if re.search(r"DIAGN[OÓ]ST", w, re.I))
    return ws[k:]


@pytest.mark.parametrize("cod, razao", [("en", "ratio"), ("es", "relación")])
@pytest.mark.parametrize("caso, fator", [("portico_plano", 30.0), ("portico_espacial", 40.0)])
def test_diagnostico_que_reprova_sem_portugues(tmp_path, idioma, cod, razao, caso, fator):
    idioma(cod)
    ws = _diagnostico(tmp_path, caso, fator)
    resto = [w for w in ws if PT.search(w) and not re.search(r"pilar de nave|Pilar de nave", w)]
    if cod == "es":                                      # "barras"/"pilar" são espanhol também
        resto = [w for w in resto if PT.search(re.sub(r"\b(barras|pilar(es)?)\b", "", w, flags=re.I))]
    assert resto == []
    assert any(f": {razao} " in w for w in ws)


def test_portugues_como_antes(tmp_path, idioma):
    idioma("pt")
    txt = "\n".join(_diagnostico(tmp_path, "portico_espacial", 40.0))
    assert "Falha por flexo-compressão combinada: flexão no eixo fraco (" in txt
    assert re.search(r"A estrutura NÃO ATENDE: \d+ item\(ns\) acima do limite \(\d+ barras", txt)
    assert " — nó " in txt


def test_modelo_mais_especifico_primeiro(idioma):
    from nucleo import idioma as I
    idioma("en")
    I.carregar()
    s = I.texto("Barra — barra 2 (P): razão 9,61 (C1). Falha por flexão no eixo fraco M22 (96 % da razão).")
    assert s == "Member — member 2 (P): ratio 9.61 (C1). Fails by weak-axis bending M22 (96 % of the ratio)."
