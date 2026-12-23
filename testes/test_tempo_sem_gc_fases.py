"""Coletor de lixo cíclico parado nas fases pesadas (rodada 6 de tempo, 23/dez — nucleo.sem_gc.sem_gc_em): leitura do
.$2k, análise de várias combinações, Verificar modelo, carga do modelo na janela e desenho da vista. Dentro da fase o
coletor está desligado; no fim volta ao estado de antes (também com erro), e o resultado não muda (a fase não
depende do coletor)."""
import gc

import pytest

from nucleo import modelador as M
from nucleo import projeto_rodadas as PR
from nucleo import verificar_modelo as VM
from nucleo.projeto import Projeto
from nucleo.sap import leitura as LT
from nucleo.sem_gc import sem_gc_em
from testes import modelos_grandes as MG


def test_decorador_religa_mesmo_com_erro():
    vistos = []

    @sem_gc_em
    def f(erro=False):
        vistos.append(gc.isenabled())
        if erro:
            raise ValueError("x")
        return 7
    assert gc.isenabled()
    assert f() == 7
    with pytest.raises(ValueError):
        f(True)
    assert vistos == [False, False] and gc.isenabled()
    gc.disable()
    try:
        f()
        assert not gc.isenabled()                       # estava desligado: continua
    finally:
        gc.enable()


def test_fases_do_nucleo_sem_coletor(tmp_path, monkeypatch):
    m = MG.portico(3)
    arq = tmp_path / "m.$2k"
    M.escrever_s2k(m, arq)
    vistos = {}

    def espia(nome, f):
        def g(*a, **kw):
            vistos[nome] = gc.isenabled()
            return f(*a, **kw)
        return g
    monkeypatch.setattr(LT, "modelo_de_tabelas", espia("ler", LT.modelo_de_tabelas))
    monkeypatch.setattr(PR, "_rodar_varias", espia("rodar", PR._rodar_varias))
    monkeypatch.setattr(VM.CE, "conferir", espia("verificar", VM.CE.conferir))
    p = Projeto.abrir(arq, tmp_path / "t")
    rods = p.rodar_varias(p.combos, "1a", "interno")
    VM.verificar(p.sap)
    assert vistos == {"ler": False, "rodar": False, "verificar": False}
    assert gc.isenabled() and all(not isinstance(r, Exception) for r in rods)


def test_janela_carregar_e_desenhar_sem_coletor(tmp_path, monkeypatch):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from interface.janela import arquivo as ARQ
    vistos = []
    orig = ARQ.adotar
    monkeypatch.setattr(ARQ, "adotar", lambda sap: vistos.append(("carregar", gc.isenabled())) or orig(sap))
    j = Janela(fora_da_tela=True)
    try:
        orig_d = j._desenhar
        j._desenhar = lambda *a, **kw: vistos.append(("desenhar", gc.isenabled())) or orig_d(*a, **kw)
        j._carregar(Projeto(tmp_path / "m.$2k", tmp_path / "t", MG.portico(2)))
        j.desenhar()
        assert ("carregar", False) in vistos and ("desenhar", False) in vistos
        assert all(not ligado for _, ligado in vistos) and gc.isenabled()
    finally:
        j.modificado = False
        j.close()


def test_comprimentos_em_lote_iguais_a_norma():
    import numpy as np
    from nucleo.grafico import comprimentos, flecha_admissivel
    for m in (MG.portico_misto(), MG.andaime_solto(3, 1, 2, 1), MG.portico(1)):
        ref = [float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]])) for b in m.barras.values()]
        assert comprimentos(m).tolist() == ref
        assert flecha_admissivel(m, 250.0) == (max(ref) / 250.0, max(ref))
    vazio = M.novo_modelo()
    assert flecha_admissivel(vazio, 250.0) == (0.0, 0.0)


def test_rodaram_e_pode_rodar_sem_coletor():
    from interface.janela.analise import AnaliseMixin, Trabalho
    from interface.janela.trabalho import Trabalho as T2
    assert Trabalho is T2                                          # nome público continua em analise
    for nome in ("_rodaram", "_pode_rodar"):
        assert getattr(getattr(AnaliseMixin, nome), "__wrapped__", None) is not None, nome


def test_congelar_programa_tira_os_objetos_das_coletas():
    """Rodada 7: depois de abrir a janela, gc.freeze() — os objetos que já existem saem das coletas; os criados
    depois continuam sendo coletados (ciclo novo some normalmente)."""
    import weakref
    from nucleo.sem_gc import congelar_programa
    try:
        assert congelar_programa() > 0

        class C:
            pass
        a, b = C(), C()
        a.b, b.a = b, a
        r = weakref.ref(a)
        del a, b
        gc.collect()
        assert r() is None
    finally:
        gc.unfreeze()


def test_main_congela_depois_de_mostrar_a_janela():
    import inspect
    from interface import app
    src = inspect.getsource(app.main)
    assert src.index("j.show()") < src.index("congelar_programa()")
