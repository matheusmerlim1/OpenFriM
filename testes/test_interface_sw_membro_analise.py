"""Interface como o SOLIDWORKS (continuação de test_interface_sw_membro_fixacao — dividido na rodada 55 de
organização, 389 linhas): verificação pela norma, resultado na tela, membro estrutural depois da análise e importar
peça soldada. Os testes são os mesmos, movidos sem mudança."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco as S  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

from testes.test_interface_solidworks import app, j  # noqa: E402,F401


def test_verificar_norma_pergunta_a_norma_antes(j, monkeypatch):
    """Pedido (09/dez): ao clicar em Verificar norma, escolhe primeiro a norma e depois verifica."""
    from interface.comparar_ui import DialogoVerificar
    from nucleo.normas import metodo_do_modelo, norma_do_modelo
    m = j.proj.sap
    d = DialogoVerificar(j, m)
    assert d.norma() == norma_do_modelo(m) and d.metodo() == metodo_do_modelo(m)
    d.escolher("NBR 8800:2008")
    assert d.norma() == "NBR 8800:2008" and "NBR 8800" in d.lb_nota.text()
    assert [d.cb_metodo.itemText(i) for i in range(d.cb_metodo.count())] != ["ASD", "LRFD"]
    d.escolher("AISC 360-16", "LRFD")
    assert (d.norma(), d.metodo()) == ("AISC 360-16", "LRFD")
    rodou = []
    monkeypatch.setattr(j, "_pode_rodar", lambda: True)
    monkeypatch.setattr(j, "_em_segundo_plano", lambda *a: rodou.append(a))
    j.verificar(escolher=lambda pai, sap: None)                                  # Cancelar: não verifica
    assert not rodou
    j.verificar(escolher=lambda pai, sap: ("DNV-OS-C101 (LRFD)", None))
    assert norma_do_modelo(m) == "DNV-OS-C101 (LRFD)" and len(rodou) == 1
    assert j.editor.cb_norma.currentText() == "DNV-OS-C101 (LRFD)"               # a aba Norma acompanha
    j.verificar(escolher=lambda pai, sap: ("AISC 360-16", "LRFD"))
    assert norma_do_modelo(m) == "AISC 360-16" and m.preferencias_aco["Provision"] == "LRFD" and len(rodou) == 2


def test_verificar_norma_com_varias_marcadas_compara(j, monkeypatch):
    """Pedido (15/dez): clicar em mais de uma norma no Verificar norma → compara as normas marcadas."""
    from interface.comparar_ui import DialogoVerificar
    d = DialogoVerificar(j, j.proj.sap)
    assert len(d.normas()) == 1 and d.bt_ok.text() == "Verificar"
    d.escolher("AISC 360-16")
    d.lista.item(next(i for i in range(d.lista.count()) if d.lista.item(i).data(0x0100) == "NBR 8800:2008")
                 ).setSelected(True)                                           # 2º clique marca outra
    assert d.normas() == ["AISC 360-16", "NBR 8800:2008"] and d.bt_ok.text() == "Comparar 2 normas"
    assert not d.cb_metodo.isEnabled() and d.resposta() == (["AISC 360-16", "NBR 8800:2008"], None)
    d.lista.clearSelection()
    assert not d.bt_ok.isEnabled()
    chamou = []
    monkeypatch.setattr(j, "_pode_rodar", lambda: True)
    monkeypatch.setattr(j, "comparar_normas", lambda ns, fonte="norma", **k: chamou.append((ns, fonte)))
    j.verificar(escolher=lambda pai, sap: (["AISC 360-16", "NBR 8800:2008"], None))
    assert chamou == [(["AISC 360-16", "NBR 8800:2008"], "norma")]


def _rodado(j, tmp_path):
    from testes.test_projeto import S2K
    arq = tmp_path / "p.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    S.linhas_das_barras(j.proj.sap)
    j.cb_combo.setCurrentText("C1")
    j.cb_motor.setCurrentIndex(1)
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    assert j.mostrando_resultado() and j.esb.linhas


def test_resultado_na_tela_esconde_o_esboco(j, tmp_path):
    """Pedido de 09/dez: com o resultado na tela só aparece o que foi modelado, sem as linhas do esboço."""
    import pyvista as pv
    _rodado(j, tmp_path)
    chamadas = []
    orig = pv.line_segments_from_points
    pv.line_segments_from_points = lambda P: (chamadas.append(len(P)), orig(P))[1]
    try:
        j.esb.desenhar(j.vista)
    finally:
        pv.line_segments_from_points = orig
    assert not chamadas
    j.cb_vista.setCurrentText("Modelo (seções)")                               # no modelo o esboço volta
    assert not j.mostrando_resultado()


def test_membro_estrutural_depois_da_analise(j, tmp_path):
    """Bug de 09/dez: depois de rodar, Membro estrutural abria por baixo da deformada — volta à vista do modelo
    e o clique nas linhas escolhe a linha."""
    _rodado(j, tmp_path)
    j.esb.abrir_membro()
    assert j.esb.membro and j.cb_vista.currentText() == "Modelo (seções)" and not j.mostrando_resultado()
    ln = j.esb.linhas[0]
    r = j.vista.renderer
    r.SetWorldPoint(*((ln["a"] + ln["b"]) / 2), 1)
    r.WorldToDisplay()
    x, y, _ = r.GetDisplayPoint()
    j.esb.clique(x, y)
    assert j.esb.sel == [0]
    j.esb.fechar_membro()
    j.cb_vista.setCurrentText("Deformada")
    j.abrir_carga_clique("apoio")                                              # fixações também voltam ao modelo
    assert j.cb_vista.currentText() == "Modelo (seções)"
    j.cc_fechar()


def test_importar_peca_soldada_do_solidworks(j, tmp_path, monkeypatch):
    """Pedido de 09/dez: ler a peça do SOLIDWORKS com as linhas, o perfil e o material de cada membro."""
    from nucleo import sw_com
    from testes.test_leitor_sw import I, U, _corte
    pts = [([0, 0, 0], [0, 0, 3000]), ([0, 0, 3000], [4000, 0, 3000])]
    dados = {"arquivo": str(tmp_path / "Portico.SLDPRT"), "material": "",
             "membros": [{"recurso": "Membro1", "perfil": "I200", "segs": I,
                          "barras": [{"a": a, "b": b, "corte": _corte(I, a, b, 90.0)} for a, b in pts[:1]]},
                         {"recurso": "Membro2", "perfil": "U200X75", "segs": U,
                          "barras": [{"a": a, "b": b, "corte": _corte(U, a, b, 0.0, 8)} for a, b in pts[1:]]}]}
    chamadas = []
    monkeypatch.setattr(sw_com, "disponivel", lambda: True)
    monkeypatch.setattr(sw_com, "ler_peca", lambda arq, pid=None, log=None: (chamadas.append(arq), dados)[1])
    monkeypatch.setattr(j, "_em_segundo_plano", lambda func, fim, *a, **k: fim(func(*a, **k)))
    j.abrir(str(tmp_path / "Portico.SLDPRT"))                                   # Abrir aceita .sldprt
    m = j.proj.sap
    assert chamadas and len(m.barras) == 2 and set(m.secoes) == {"I200", "U200X75"}
    assert j.proj.arquivo.name == "Portico.$2k" and j.modificado
    col = next(b for b in m.barras.values() if b["secao"] == "I200")
    assert col["ang"] == pytest.approx(90.0, abs=0.2)
    viga = next(b for b in m.barras.values() if b["secao"] == "U200X75")
    assert viga["cardinal"] == 8
    assert len(S.esboco_do_modelo(m)["linhas"]) == 2
    j.desenhar()                                                                # perfis 3D pelo contorno lido
    n = len(m.barras)
    j.importar_sw(str(tmp_path / "Outra.SLDPRT"))                               # importar: soma ao modelo aberto
    assert len(m.barras) == n and j.proj.sap is m                               # mesmas linhas: nada duplicado
    assert len(S.esboco_do_modelo(m)["linhas"]) == 2
