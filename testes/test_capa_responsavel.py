"""Capa da memória ajustada pelo usuário (23/dez): "Engenheiro Responsável" + registro com o conselho como rótulo no
lugar de autor/verificador/aprovador, e cabeçalho sem a linha do título (opção). Sem responsável, tudo como antes."""
from nucleo.memoria_calculo import blocos
from nucleo.memoria_calculo.documento import _Doc


def test_responsavel_substitui_autor_verificador_aprovador():
    p = blocos.pessoas({"responsavel": "Fulano de Tal", "conselho": "CREA-XX", "registro": "0000000000",
                        "elaborado": "Outro"})
    assert p == [("Engenheiro Responsável", "Fulano de Tal"), ("CREA-XX", "0000000000")]


def test_responsavel_sem_conselho_e_com_art():
    p = blocos.pessoas({"responsavel": "Fulano", "registro": "123", "art": "999"})
    assert p == [("Engenheiro Responsável", "Fulano"), ("Registro profissional", "123"), ("ART nº", "999")]


def test_sem_responsavel_igual_a_antes():
    p = dict(blocos.pessoas({"elaborado": "Fulano"}))
    assert p == {"Autor": "Fulano", "Verificador": "Fulano", "Aprovador": "Fulano"}


def test_cabecalho_sem_titulo():
    for com, esperado in ((True, True), (False, False)):
        d = _Doc("Obra X", "MC-001")
        d.titulo_no_cabecalho = com
        d.cabecalho()
        textos = [p.text for p in d.d.sections[0].header.paragraphs]
        assert any("MC-001" in t for t in textos) and ("Obra X" in textos) is esperado


def test_dialogo_campos_e_obrigatorios():
    from interface.relatorio_abas import CAMPOS_CAPA, OPCIONAIS_COM_RESPONSAVEL
    chaves = [k for k, _ in CAMPOS_CAPA]
    assert "responsavel" in chaves and "conselho" in chaves
    assert set(OPCIONAIS_COM_RESPONSAVEL) == {"elaborado", "verificado", "aprovado"}


def test_traducoes():
    from nucleo import idioma as I
    esperado = {"en": "Responsible engineer", "es": "Ingeniero responsable"}
    try:
        for lingua, txt in esperado.items():
            I.definir(lingua)
            assert I.t("Engenheiro responsável") == txt
            for s in ("Conselho (ex.: CREA-UF)", "Título do relatório também no cabeçalho de cada folha",
                      "Engenheiro Responsável"):
                assert I.t(s) != s
    finally:
        I.definir("pt")
