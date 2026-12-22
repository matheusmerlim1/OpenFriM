"""Botão "Legenda" na barra de cima (22/dez): mostra ou esconde a legenda dos perfis / materiais na vista, lembrado
entre as sessões; as figuras do relatório (desenho fora da vista) continuam com legenda."""
from interface.janela import legenda_caixa as LC
from interface.janela import valores_cargas as VC
from testes.test_chapas import app, j  # noqa: F401


def _chamadas(monkeypatch):
    feitas = []
    orig = LC.legenda_caixa

    def gravar(jan, pl, entradas, face, tam, chave, interactor=None):
        feitas.append((pl, chave))
        return orig(jan, pl, entradas, face, tam, chave, interactor)
    monkeypatch.setattr(LC, "legenda_caixa", gravar)
    return feitas


def test_botao_na_barra_de_cima_liga_e_desliga(j, monkeypatch):  # noqa: F811
    a = j.ac_legenda_perfis
    assert a in j.tb_principal.actions() and a.isCheckable() and a.text() == "Legenda"
    j.novo("portico")
    feitas = _chamadas(monkeypatch)
    a.setChecked(True)
    j.desenhar()
    assert (j.vista, "legenda_secoes") in feitas
    feitas.clear()
    a.setChecked(False)                                                  # redesenha sozinho
    j.desenhar()
    assert (j.vista, "legenda_secoes") not in feitas
    assert j.cfg.value(VC.CHAVE_LEGENDA) == "0"                          # lembrado entre as sessões
    a.setChecked(True)
    assert j.cfg.value(VC.CHAVE_LEGENDA) == "1"


def test_figuras_fora_da_vista_continuam_com_legenda(j):  # noqa: F811
    j.ac_legenda_perfis.setChecked(False)
    try:
        assert VC.legenda_perfis(j, object())                             # outro plotter (relatório, print)
        assert not VC.legenda_perfis(j, j.vista)
    finally:
        j.ac_legenda_perfis.setChecked(True)
