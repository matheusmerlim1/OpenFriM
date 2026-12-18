"""Diagnóstico guardado por rodada (rodada 6 de tempo, 18/dez): o botão Diagnóstico, a memória Word, o SMath e o
PowerPoint da mesma análise refaziam a conta (~7 s cada no modelo grande). Agora a 2ª chamada com as MESMAS rodadas,
verificação e abraçadeiras devolve uma cópia do resultado guardado; rodar/verificar de novo ou mudar o modelo refaz."""
from nucleo import diagnostico as D
from testes.test_diagnostico import _balanco, _verificar


def _contar(monkeypatch):
    n = []
    orig = D._diagnosticar
    monkeypatch.setattr(D, "_diagnosticar", lambda *a, **k: (n.append(1), orig(*a, **k))[1])
    return n


def test_mesma_rodada_nao_refaz_e_devolve_copia(tmp_path, monkeypatch):
    p = _balanco(tmp_path)
    a = _verificar(p)
    n = _contar(monkeypatch)
    d1 = D.diagnosticar(p, a, None, "1a", 360.0)
    d2 = D.diagnosticar(p, a, None, "1a", 360.0)
    assert len(n) == 1 and d1 == d2 and d1 is not d2 and not d1["ok"]
    d2["falhas"].clear()                                      # quem recebe pode mexer: o guardado não muda
    assert D.diagnosticar(p, a, None, "1a", 360.0) == d1 and len(n) == 1
    D.diagnosticar(p, a, None, "1a", 250.0)                   # outro limite de flecha: refaz
    D.diagnosticar(p, a, None, "1a", 250.0, sugerir=False)
    assert len(n) == 3


def test_nova_verificacao_ou_modelo_mudado_refaz(tmp_path, monkeypatch):
    p = _balanco(tmp_path)
    a = _verificar(p)
    n = _contar(monkeypatch)
    d1 = D.diagnosticar(p, a)
    a2 = _verificar(p)                                        # verificar de novo: outra rodada e outro resultado
    d2 = D.diagnosticar(p, a2)
    assert len(n) == 2 and d1 == d2
    p.sap.secoes["S"]["I33"] *= 10                            # modelo mudou: a interface chama atualizar()
    p.atualizar()
    D.diagnosticar(p, a2)
    assert len(n) == 3
