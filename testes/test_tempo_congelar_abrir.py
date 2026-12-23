"""gc.freeze() da rodada 7 conferido na rodada 8 de tempo (23/dez): com o programa congelado, abrir o modelo A, o B,
o A de novo… e Arquivo › Novo não deixa os modelos antigos vivos nem faz a memória crescer sem limite (os objetos
congelados nunca são coletados, mas o modelo é lido depois do gc.freeze(), então os dele continuam coletáveis).
Achado na medição: a caixa não modal "Importação do SAP2000" era filha da janela e ficava viva a cada abertura com
avisos — agora sai antes da próxima (interface.aviso_nao_modal)."""
import gc
import weakref

from PySide6.QtWidgets import QApplication, QMessageBox

from nucleo.projeto import Projeto
from testes.test_interface_solidworks import app, j  # noqa: F401
from testes.test_origem_sap import _sap

NOS_A = {1: (0, 0, 0), 2: (0, 0, 3000), 3: (4000, 0, 3000), 4: (4000, 0, 0)}
NOS_B = {k: (x * 2, y, z) for k, (x, y, z) in NOS_A.items()} | {5: (16000, 0, 0)}


def _modelos(tmp_path):
    a, b = tmp_path / "a.$2k", tmp_path / "b.$2k"
    a.write_text(_sap(NOS_A, {1: (1, 2), 2: (2, 3), 3: (4, 3)}), encoding="utf-8")
    b.write_text(_sap(NOS_B, {1: (1, 2), 2: (2, 3), 3: (4, 3), 4: (4, 5)}), encoding="utf-8")
    return str(a), str(b)


def _caixas(j) -> int:
    QApplication.sendPostedEvents(None, 0)               # deleteLater
    return sum(isinstance(w, QMessageBox) for w in j.findChildren(QMessageBox))


def test_abrir_a_b_a_e_novo_com_o_programa_congelado(j, tmp_path, monkeypatch):
    a, b = _modelos(tmp_path)
    original = Projeto.abrir.__func__

    def com_aviso(cls, *args, **kw):                    # a importação sempre com um aviso (caixa não modal)
        p = original(cls, *args, **kw)
        p.sap.avisos = list(p.sap.avisos) + ["aviso de teste"]
        return p
    monkeypatch.setattr(Projeto, "abrir", classmethod(com_aviso))
    monkeypatch.setattr(j, "verificar_origem", lambda *x, **k: None)
    gc.collect()
    gc.freeze()
    try:
        refs, contagens = [], []
        for _ in range(6):
            for arq in (a, b):
                j.modificado = False
                j.abrir(arq)
                refs.append(weakref.ref(j.proj))
                gc.collect()
                assert sum(r() is not None for r in refs) == 1      # só o modelo que está na janela
                assert _caixas(j) <= 1                              # uma caixa de aviso por vez
            j.modificado = False
            j.novo()                                                # Arquivo › Novo
            gc.collect()
            contagens.append(len(gc.get_objects()))
            assert all(r() is None for r in refs)                   # nenhum modelo aberto ficou vivo
        # memória limitada: depois das duas primeiras voltas o número de objetos não cresce
        assert max(contagens[2:]) - min(contagens[2:]) < 500, contagens
    finally:
        gc.unfreeze()


def test_aviso_nao_modal_um_por_vez_e_apaga_no_ok(j):
    from interface import aviso_nao_modal as AV
    c1 = AV.mostrar(j, "_aviso_teste", "T", "um")
    c2 = AV.mostrar(j, "_aviso_teste", "T", "dois")
    assert j._aviso_teste is c2 and c2.text() == "dois" and _caixas(j) == 1
    c2.button(QMessageBox.Ok).click()                    # OK: a caixa se apaga sozinha
    assert _caixas(j) == 0
    AV.fechar(j._aviso_teste)                            # já apagada pelo Qt: não dá erro
    AV.fechar(c1)
    AV.fechar(None)
