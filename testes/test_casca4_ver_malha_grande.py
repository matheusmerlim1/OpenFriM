"""Casca-4: Ver malha num modelo cuja malha não cabe na memória — antes sumia calado (nada na tela, nada no log);
agora o motivo vai para o log uma vez só (o desenho repete dados() a cada redesenho)."""
from types import SimpleNamespace

from interface.janela import casca_vista as CVi
from nucleo import casca_malha as CM
from nucleo.casca_conversao import MalhaNaoCabe


def _janela(log):
    cb = SimpleNamespace(currentText=lambda: "1a")
    return SimpleNamespace(proj=SimpleNamespace(combos=["1a"]), cb_combo=cb, log=log.append)


def test_malha_que_nao_cabe_vai_para_o_log_uma_vez(monkeypatch):
    msg = "Cascas: a malha não cabe na memória nem no tamanho máximo automático"

    def falha(proj, combo):
        raise MalhaNaoCabe(msg)
    monkeypatch.setattr(CM, "dados", falha)
    log = []
    j = _janela(log)
    assert CVi.dados(j) is None
    assert CVi.dados(j) is None                         # redesenho: não repete a mensagem
    assert log == [msg]


def test_outro_erro_continua_so_no_registro(monkeypatch):
    def falha(proj, combo):
        raise ValueError("modelo incompleto")
    monkeypatch.setattr(CM, "dados", falha)
    anotados = []
    from nucleo import registro_erros as R
    monkeypatch.setattr(R, "anotar", anotados.append)
    log = []
    assert CVi.dados(_janela(log)) is None
    assert log == [] and anotados == ["ver malha"]
