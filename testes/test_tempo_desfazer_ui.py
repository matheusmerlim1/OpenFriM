"""Ctrl+Z / Ctrl+Y mais rápidos (rodada 9 de tempo, 18/dez; modelo de 17 mil barras 0,91 → 0,40 s):
- o estado atual vai INTEIRO para a outra pilha (sem copiar o modelo de novo: o modelo passa a usar os objetos da
  pilha, que ninguém mais tem);
- o estado de definição do esboço guarda os últimos esboços (voltar a um deles não recalcula);
- os símbolos de apoio montados direto numa malha (testes/test_tempo_simbolos_apoio.py).
O modelo depois de desfazer/refazer tem de ser IGUAL (pickle byte a byte) ao de antes de cada mudança, e o que fica
nas pilhas, independente do modelo."""
import os
import pickle

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402
from testes import modelos_grandes as MG  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def janela(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto(tmp_path / "m.$2k", tmp_path / "t", MG.portico()))
    j.vista.ren_win.SetSize(800, 600)
    yield j
    j.modificado = False
    j.close()


def _foto(m) -> bytes:
    return pickle.dumps(sorted(vars(m).items(), key=lambda kv: kv[0]), protocol=5)


def _ids(x, out=None) -> set:
    """ids dos objetos mutáveis (dicts, listas, arrays, objetos) dentro de x."""
    out = set() if out is None else out
    if isinstance(x, (int, float, str, bool, bytes, type(None), tuple)) and not isinstance(x, tuple):
        return out
    if id(x) in out:
        return out
    if not isinstance(x, tuple):
        out.add(id(x))
    if isinstance(x, dict):
        for k, v in x.items():
            _ids(k, out)
            _ids(v, out)
    elif isinstance(x, (list, tuple, set)):
        for v in x:
            _ids(v, out)
    elif hasattr(x, "__dict__") and not isinstance(x, (type, np.ndarray)):
        _ids(vars(x), out)
    return out


def test_desfazer_refazer_volta_ao_mesmo_modelo(janela):
    j = janela
    m = j.proj.sap
    fotos = [_foto(m)]
    for passo in range(3):
        j.marco()
        k = sorted(m.juntas)[passo]
        m.juntas[k] = m.juntas[k] + np.array([10.0, 0.0, 5.0])
        if passo == 1:
            f = next(iter(m.barras))
            m.barras[f]["ang"] = 30.0
        j._modelo_mudou(desenhar=False)
        j.desenhar()
        fotos.append(_foto(m))
    for k in (2, 1, 0):
        assert j.desfazer()
        assert _foto(m) == fotos[k]
        vivos = _ids(vars(m))
        for st in j.esb.refazer + j.esb.historico:                 # pilhas independentes do modelo
            assert not (_ids(st) & vivos)
    assert not j.desfazer()
    for k in (1, 2, 3):
        assert j.refazer()
        assert _foto(m) == fotos[k]
    j.marco()                                                      # nova mudança depois de refazer: limpa o refazer
    assert not j.esb.refazer and j.desfazer() and _foto(m) == fotos[3]


def test_estado_do_esboco_volta_sem_recalcular(monkeypatch):
    from nucleo import esboco as S
    from nucleo import modelador as M
    from nucleo.relacoes import estado as E
    m = M.novo_modelo()
    pl = next(p for p in S.planos_do_modelo(m) if p.nome == "Plano XY (Z = 0)")
    S.adicionar_linha(m, np.array([0.0, 0.0, 0.0]), np.array([1000.0, 300.0, 0.0]), pl.nome)
    n = []
    orig = E.estado
    monkeypatch.setattr(E, "estado", lambda mm: (n.append(1), orig(mm))[1])
    a = E.estado_guardado(m)
    S.adicionar_linha(m, np.array([1000.0, 300.0, 0.0]), np.array([1000.0, 900.0, 0.0]), pl.nome)
    b = E.estado_guardado(m)
    assert len(n) == 2 and b == orig(m)
    m.esboco["linhas"].pop()                                       # volta ao esboço anterior (Ctrl+Z)
    assert E.estado_guardado(m) is a and len(n) == 2 and a == orig(m)
    for k in range(E._N_GUARDADOS + 1):                            # outros esboços empurram o mais antigo
        S.adicionar_linha(m, np.array([0.0, 0.0, 0.0]), np.array([10.0 + k, 0.0, 0.0]), pl.nome)
        E.estado_guardado(m)
    assert len(E._GUARDADO) == E._N_GUARDADOS
