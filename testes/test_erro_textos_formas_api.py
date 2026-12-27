"""Erros-14 (25/dez): textos desatualizados depois das erros-10..13 — a nota da API RP 2A-WSD dizia "perfis I e U pela
AISC 335-89" (tubo retangular, cantoneira e dupla cantoneira também, desde a erros-13), a da AISC 360-22 não citava a
F10 da cantoneira (erros-12) e a leitura do .$2k avisava "SEM verificação de norma" para cantoneira e dupla cantoneira
(verificadas pela AISC 360, ASD 89 e API). Traduções en/es dos textos novos."""
from nucleo.idioma import _ler
from nucleo.normas import NORMAS
from nucleo.sap.conferencia import _conferir_modelo
from testes import bateria_sap_modelos as M


def traduzir(s, lg):
    return _ler(lg).t(s)


def test_notas_das_normas_citam_as_formas_verificadas():
    api = NORMAS["API RP 2A-WSD"]["nota"]
    assert "tubo retangular, cantoneira e dupla cantoneira" in api
    assert "F10" in NORMAS["AISC 360-22"]["nota"]
    for lg, termo in (("en", "double angle"), ("es", "doble angular")):
        assert termo in traduzir(api, lg)
        assert traduzir(NORMAS["AISC 360-22"]["nota"], lg) != NORMAS["AISC 360-22"]["nota"]


def test_leitura_nao_avisa_cantoneira_sem_verificacao():
    avisos: list = []
    _conferir_modelo(M.trelica_l(), avisos.append)
    assert not any("SEM verificação" in a for a in avisos)
    m = M.trelica_l()
    m.secoes["LA"]["Shape"] = "General"             # erros-33: o T passou a ser verificado (AISC 360)
    _conferir_modelo(m, avisos.append)
    a = next(a for a in avisos if "SEM verificação" in a)
    assert "General" in a and "cantoneira" in a
    assert "angle" in traduzir("barras analisadas mas SEM verificação de norma (só I, U, tubo, tubo retangular, "
                               "cantoneira, dupla cantoneira e, na AISC 360, T, barra maciça e dupla U): ", "en")
