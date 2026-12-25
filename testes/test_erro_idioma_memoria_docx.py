"""Memória de cálculo (.docx) em en/es com texto em português (25/dez). A tradução do Word é por trecho (w:t) na
hora de gravar; o que o código monta com pedaços ou corta depois não batia com nenhuma chave do dicionário:
- legenda "onde:" ("Fe — tensão de flambagem elástica (MPa);") — o motor agora traduz o texto antes do último
  parêntese e o de dentro à parte; bibliografia "[4] Beer & Johnston, …" — prefixo "[n] " como numeração;
- nomes cortados do desenvolvimento das seções ("Raios de giração", "Momentos de inércia"…), fatores e tipo de
  flecha passados a minúsculas ("perfil i laminado: ωv", que também estragava o português), conclusão
  "A estrutura ATENDE" + " à …", peso próprio, "Restrito em " + GDL e "Deslocamento máximo " + "(…)".
A tradução "(H2-1; x, y = eixos principais w, z)" do doc.eq (sufixo em w:t) sai traduzida no documento — e o passo a
passo da cantoneira, que não saía ("detalhe não disponível: float division by zero"), agora sai (passo/cantoneira)."""
import os
import re
import zipfile

import pytest

pytest.importorskip("docx")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PT = re.compile(r"[ãõçâêô]|\b(não|são|eixo|do|da|dos|das|em|ao|à|às|pelo|pela|um|uma)\b", re.I)


@pytest.fixture
def idioma():
    from nucleo import idioma as I
    yield I.definir
    I.definir("pt")


def _memoria(tmp_path):
    from nucleo import memoria_mc
    from nucleo import relatorio_analise as R
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes import bateria_sap_modelos as A
    pj = Projeto.abrir(escrever_s2k(A.CASOS["trelica_l_1"](), tmp_path / "m.$2k"), tmp_path / "t")
    aisc = pj.verificar_aisc("1a", True, "interno")
    res = R.resumos(pj, ["C1"], "1a")
    p = memoria_mc.gerar(pj, tmp_path / "m.docx", res, {}, aisc, {"data": "01/01/2026"}, "1a")
    x = zipfile.ZipFile(p).read("word/document.xml").decode("utf-8")
    return [w.replace("&amp;", "&") for w in re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", x)]


@pytest.mark.parametrize("cod,h21", [("en", "principal axes w, z"), ("es", "ejes principales w, z")])
def test_memoria_da_trelica_de_cantoneira_sem_portugues(tmp_path, idioma, cod, h21):
    idioma(cod)
    trechos = _memoria(tmp_path)
    resto = [w for w in trechos if PT.search(w) or (cod == "en" and re.search("[áéíóú]", w))]
    assert resto == []
    txt = "".join(trechos)
    assert f"(H2-1; x, y = {h21})" in txt
    assert "[4] Beer & Johnston" in txt and "Mecânica" not in txt


def test_portugues_igual_e_fatores_com_simbolos(tmp_path, idioma):
    idioma("pt")
    txt = "\n".join(_memoria(tmp_path))
    assert "(cortante (perfil I laminado: Ωv = 1,50, G2.1(a)), G1)" in txt       # .lower() dava "perfil i", "ωv"
    assert "A estrutura ATENDE à ANSI/AISC 360-16" in txt
    assert "Raios de giração" in txt and "Restrito em U2 U3" in txt
    # passo a passo da cantoneira (25/dez): caía nas contas do perfil I (r_ts = 0 com Cw = 0, divisão por zero)
    assert "detalhe não disponível" not in txt
    assert "Flexão no eixo principal maior w (F10)." in txt and "(H2-1; x, y = eixos principais w, z)" in txt


def test_motor_parentese_e_referencia(idioma):
    from nucleo import idioma as I
    idioma("en")
    assert I.texto("Fe — tensão de flambagem elástica (MPa);") == "Fe — elastic buckling stress (MPa);"
    assert I.texto("Ae — área efetiva (alma esbelta) (mm²);") == "Ae — effective area (slender web) (mm²);"
    from nucleo.memoria_calculo.simbolos import descricao
    assert descricao("A.1") == ("A1", "part 1 area (mm²)")                       # o modelo levava a unidade junto
    assert I.texto("[9] OpenFriM – interface de modelagem e análise (código aberto)") == \
        "[9] OpenFriM – modeling and analysis interface (open source)"
    assert I.texto("xyz (MPa)") == "xyz (MPa)"                                    # nada traduzível: igual
