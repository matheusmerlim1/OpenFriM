"""Relatório personalizável — núcleo (21/dez: "uma aba para o usuário personalizar o relatório … mais opção"): cada
opção de nucleo/memoria_calculo/opcoes chega ao Word, e o padrão sai igual à memória aprovada."""
import math
import os

import pytest

from nucleo.memoria_calculo import opcoes as OP
from testes.test_resultados_tensao import _balanco

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
docx = pytest.importorskip("docx")


@pytest.fixture(scope="module")
def modelo(tmp_path_factory):
    from nucleo import relatorio_analise as R
    pj, rod = _balanco(tmp_path_factory.mktemp("rel"))
    aisc = pj.verificar_aisc("1a", True, "interno")
    return pj, aisc, R.resumos(pj, ["C1"], "1a")


def _gerar(modelo, tmp_path, nome="m", **dados):
    from nucleo import memoria_mc
    pj, aisc, res = modelo
    p = memoria_mc.gerar(pj, tmp_path / f"{nome}.docx", res, {}, dados.pop("_aisc", aisc),
                         {"data": "01/01/2026", **dados}, "1a")
    return docx.Document(str(p))


def _texto(d) -> str:
    return "\n".join(el.text for el in d.element.body.iter() if el.tag.endswith("}t") and el.text)


def _titulos(d) -> list[str]:
    return [p.text for p in d.paragraphs if p.style.name.startswith("Heading")]


def test_padrao_explicito_e_igual_ao_de_antes(modelo, tmp_path):
    """Todas as opções nos valores padrão (como o diálogo manda) = documento sem opção nenhuma."""
    a = _texto(_gerar(modelo, tmp_path, "a"))
    b = _texto(_gerar(modelo, tmp_path, "b", **{k: (list(v) if isinstance(v, list) else v)
                                               for k, v in OP.PADRAO.items()}))
    assert a == b
    assert OP.formato(None)["fonte"] == "Arial" and OP.largura_util() == pytest.approx(16.5)


def test_secoes_e_indices_desligados_somem_e_a_numeracao_refaz(modelo, tmp_path):
    d = _gerar(modelo, tmp_path, secoes_off=["capa", "lista_figuras", "introducao", "materiais", "equacoes",
                                             "apendice_a", "tab_perfil", "env_reacoes"])
    t, tit = _texto(d), _titulos(d)
    assert "MEMÓRIA DE CÁLCULO" not in [p.text for p in d.paragraphs]           # sem capa
    assert "SUMÁRIO" in t and "LISTA DE TABELAS" in t and "LISTA DE FIGURAS" not in t
    assert not any("INTRODUÇÃO" in x or "MATERIAIS" in x for x in tit)
    assert tit[0] == "1. REFERÊNCIAS" and "APÊNDICE A – IDENTIFICAÇÃO DOS ELEMENTOS" not in tit
    assert "Equações da norma usadas" not in t and "Envoltória das reações" not in t
    assert "Maior razão de cada perfil" not in t


def test_lista_de_simbolos_no_inicio_sem_onde(modelo, tmp_path):
    normal = _texto(_gerar(modelo, tmp_path, "n"))
    d = _gerar(modelo, tmp_path, "s", lista_simbolos=True)
    t = _texto(d)
    assert "onde:" in normal and "onde:" not in t
    i = t.index("LISTA DE SÍMBOLOS")
    assert i < t.index("INTRODUÇÃO") and "Lista de símbolos (significado e unidade)" in t[i:t.index("INTRODUÇÃO")]
    assert "resistência ao escoamento do aço" in t[i:t.index("INTRODUÇÃO")]


def test_nivel_pior_caso_so_a_combinacao_que_governa(modelo, tmp_path):
    from nucleo.memoria_calculo.secao_resultados import _so
    res = [{"combo": "A"}, {"combo": "B"}, {"combo": "C"}]
    assert _so(res, False, res[1]) == res and _so(res, True, res[1], res[1], None) == [res[1]]
    t = _texto(_gerar(modelo, tmp_path, nivel="pior"))
    assert "Deslocamento máximo (combinação que governa, mm)" in t


def test_propriedades_das_secoes_detalhadas_ou_resumidas(modelo, tmp_path):
    det = _texto(_gerar(modelo, tmp_path, "d"))
    res = _texto(_gerar(modelo, tmp_path, "r", detalhe_secoes="resumido"))
    assert "calculado × modelo" in det and "Propriedades geométricas desenvolvidas" in det
    assert "calculado × modelo" not in res and "propriedades geométricas" in res and "Ix = I33 (mm⁴)" in res


def test_formatacao_abnt_ou_personalizada(modelo, tmp_path):
    from docx.enum.section import WD_ORIENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH as W
    abnt = _gerar(modelo, tmp_path, "a", fonte="Calibri", alinhamento="direita")      # ABNT ignora
    assert abnt.styles["Normal"].font.name == "Arial"
    assert any(p.alignment == W.JUSTIFY for p in abnt.paragraphs)
    d = _gerar(modelo, tmp_path, "p", formatacao="personalizado", fonte="Calibri", fonte_tam=11.0,
               alinhamento="esquerda", espacamento=1.5, margens=[3.0, 2.0, 2.5, 2.0], papel="A3",
               orientacao="paisagem")
    st = d.styles["Normal"]
    assert st.font.name == "Calibri" and st.font.size.pt == 11 and st.paragraph_format.line_spacing == 1.5
    s = d.sections[0]
    assert s.orientation == WD_ORIENT.LANDSCAPE and s.page_width.cm == pytest.approx(42.0, abs=0.01)
    assert s.left_margin.cm == pytest.approx(3.0, abs=0.01) and s.top_margin.cm == pytest.approx(2.5, abs=0.01)
    assert not any(p.alignment == W.JUSTIFY for p in d.paragraphs)
    assert any(p.alignment == W.LEFT for p in d.paragraphs)
    assert OP.largura_util("A3", "paisagem", [3.0, 2.0, 2.5, 2.0]) == pytest.approx(37.0)


def test_tabelas_maximo_de_linhas_e_logo(modelo, tmp_path):
    import pyvista as pv
    logo = tmp_path / "logo.png"
    pv.Plotter(off_screen=True, window_size=(120, 60)).screenshot(str(logo))
    d = _gerar(modelo, tmp_path, max_linhas=2, logo=str(logo))
    assert "primeiras linhas (" in _texto(d) and "omitidas)" in _texto(d)
    cab = d.sections[0].header
    assert any(r._r.xpath(".//pic:pic") for p in cab.paragraphs for r in p.runs)
    assert OP.limitar([1, 2, 3], 0) == ([1, 2, 3], 0) and OP.limitar([1, 2, 3], 2) == ([1, 2], 1)


def test_passo_nenhum_minimo_e_barras_desligadas(modelo, tmp_path):
    from nucleo.passo_a_passo import PASSO_MODOS, barras_do_passo
    pj, aisc, _ = modelo
    assert "nenhum" in PASSO_MODOS and barras_do_passo(aisc, "nenhum") == []
    assert OP.filtrar_razao(aisc, 0) is aisc and OP.filtrar_razao(aisc, 99.0) == {}
    t = _texto(_gerar(modelo, tmp_path, "n", passo="nenhum"))
    assert "Verificação das barras" in t and "Verificação desenvolvida" not in t
    t = _texto(_gerar(modelo, tmp_path, "m", passo_min=99.0))
    assert "(razão ≥ 99,00)" in t and "Resumo da verificação (como o Steel" not in t
    t = _texto(_gerar(modelo, tmp_path, "b", verificacoes_off=["barras", "flechas"]))
    assert "Verificação das barras" not in t and "Verificação de deformação" not in t


def test_complementares_fadiga_entra_e_pode_sair(modelo, tmp_path):
    fad = {1: {"secao": "S", "cat": "A", "N": 1e6, "estacao": 0.0, "dsr": 10.0, "fsr": 100.0, "razao": 0.1,
               "vida": math.inf, "pico": 1.0, "razao_pico": 0.01}}
    t = _texto(_gerar(modelo, tmp_path, "f", fadiga_res=fad))
    assert "VERIFICAÇÕES COMPLEMENTARES" in t and "Fadiga por barra" in t and "ilimitada" in t
    assert "Fadiga" in t[:t.index("METODOLOGIA")]                       # no resumo da conclusão
    t = _texto(_gerar(modelo, tmp_path, "g", fadiga_res=fad, verificacoes_off=["fadiga"]))
    assert "VERIFICAÇÕES COMPLEMENTARES" not in t
    pj = modelo[0]
    assert OP.disponiveis(pj, None, {"fadiga": fad})[:3] == ["barras", "flechas", "fadiga"]


def test_varias_normas_uma_secao_por_norma_e_a_que_governa(modelo, tmp_path):
    from nucleo.comparacao import verificar_normas
    pj = modelo[0]
    normas = ["AISC 360-16", "NBR 8800:2008"]
    cmp = verificar_normas(pj, normas, "1a", "interno", "modelo")
    if not all(cmp["normas"][n]["barras"] for n in normas):
        pytest.skip("modelo sem combinação de verificação para as duas normas")
    d = _gerar(modelo, tmp_path, normas_res=cmp, _aisc=cmp["normas"][normas[0]]["barras"])
    t, tit = _texto(d), _titulos(d)
    assert sum(x.split(". ", 1)[-1].startswith("Verificação das barras —") for x in tit) == 2
    concl = t[t.index("CONCLUSÃO"):t.index("METODOLOGIA")]
    assert "Barras — AISC 360-16" in concl and "Barras — NBR 8800:2008" in concl and "Governa a" in concl
    assert t.count("Fatores de resistência/segurança (NBR 8800:2008") >= 1
