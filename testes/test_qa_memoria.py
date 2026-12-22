"""Regressões de QA da memória de cálculo (22/dez)."""
from nucleo.memoria_calculo.documento import _Doc


def test_titulo_vazio_nao_quebra_o_cabecalho():
    """Bug: com o campo Título do relatório vazio, o Word caía em IndexError no cabeçalho (o parágrafo do título
    não tem run) — achado no Salvar como › Word de um modelo misto aço + concreto + sapata + laje."""
    for titulo in ("", "Obra X"):
        d = _Doc(titulo, "MC-001")
        d.cabecalho()
        textos = [p.text for p in d.d.sections[0].header.paragraphs]
        assert any("MC-001" in t for t in textos) and titulo in textos
