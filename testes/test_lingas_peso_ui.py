"""Peso por metro da linga na interface (22/dez): campo no GrupoLinga (típico, "editar"), no diálogo de converter
barras, no diálogo antigo do içamento (agora com os mesmos campos da linga, não só o diâmetro), no log do içamento e
nos balões dos campos, com tradução."""
import pytest
from PySide6.QtWidgets import QApplication, QFormLayout, QLabel

from interface.dica_campo_anim import TIPOS
from interface.dicas_campos_lingas import DICAS_LINGAS
from interface.lingas_ui import GrupoLinga
from nucleo import icamento as I
from nucleo import lingas as LG
from testes.test_icamento_painel import _abrir
from testes.test_simulacoes import app, j  # noqa: F401


def test_grupo_linga_peso_tipico_editar_e_arquivo_antigo(app):  # noqa: F811
    g = GrupoLinga()
    g.carregar({"tipo": "cabo", "d": 20})                                 # sem a chave peso: típico
    assert g.dados()["peso"] == pytest.approx(1.6) and "típico" in g.lb_peso.text()
    assert not g.sp_peso.isVisibleTo(g)
    g.sp_d.setValue(30)                                                   # o típico acompanha a dimensão
    assert g.dados()["peso"] == pytest.approx(0.004 * 900)
    g.ck_peso.setChecked(True)
    g.sp_peso.setValue(4.2)
    assert g.dados()["peso"] == pytest.approx(4.2) and "típico" not in g.lb_peso.text()
    g.carregar({"tipo": "corrente", "d": 13, "peso": 0.0})                # arquivo antigo: 0, em "editar"
    assert g.ck_peso.isChecked() and g.dados()["peso"] == 0.0
    g.carregar({"tipo": "cinta", "d": 60, "peso": LG.peso_tipico({"tipo": "cinta", "d": 60})})
    assert not g.ck_peso.isChecked() and g.dados()["peso"] == pytest.approx(0.48)


def test_dialogo_antigo_do_icamento_usa_os_campos_da_linga(j, tmp_path):  # noqa: F811
    from interface.icamento_ui import DialogoIcamento
    m, P = _abrir(j, tmp_path)
    d = DialogoIcamento(j, m)
    assert isinstance(d.linga, GrupoLinga) and d.sp_d is d.linga.sp_d
    d.linga.carregar({"tipo": "corrente", "d": 16, "wll": 8, "mbl": 400})
    prm = d.ler()
    assert prm["linga"]["tipo"] == "corrente" and prm["linga"]["wll"] == 8 and prm["diametro"] == 16
    n, r = I.montar(m, **prm)
    dd = n.barras[r["lingas"][0]]["linga"]
    assert dd["tipo"] == "corrente" and dd["mbl"] == 400 and dd["peso"] == pytest.approx(0.022 * 256)
    assert n.materiais[I.SECAO]["gama"] == 0.0


def test_converter_barra_redonda_com_peso_tipico_entra_no_peso_proprio(j, tmp_path):  # noqa: F811
    from interface import lingas_ui as LU
    _abrir(j, tmp_path)
    m = j.proj.sap
    f = next(iter(m.barras))
    vistos = []

    def escolher(d):
        vistos.append(d.grupo.dados()["peso"])
        d.grupo.carregar({"tipo": "cabo", "d": 20})
        return True
    assert LU.converter(j, ("linga", f) if m.barras[f].get("linga") else ("barras", [f]), escolher) == [f]
    m = j.proj.sap
    s = m.secoes[m.barras[f]["secao"]]
    assert m.barras[f]["linga"]["peso"] == pytest.approx(1.6)
    assert m.materiais[s["Material"]]["gama"] * s["Area"] * 1e3 == pytest.approx(1.6 * LG.G)
    assert "1,6 kg/m" in j.txt_log.toPlainText() and vistos == [pytest.approx(1.6)]   # barra comum: típico


def test_log_do_icamento_informa_o_peso_das_lingas(j, tmp_path):  # noqa: F811
    from nucleo.projeto import Projeto
    m, P = _abrir(j, tmp_path)
    ol = [P[(0, 0)], P[(6000, 0)], P[(0, 4000)], P[(6000, 4000)]]
    n, _ = I.montar(m, ol, ["DEAD"], I.NORMAS[0], linga={"tipo": "cabo", "d": 20, "peso": 1.6})
    Projeto(tmp_path / "ic.$2k", tmp_path / "t", n).salvar()
    j.abrir(str(tmp_path / "ic.$2k"))
    j._icamento_ok(I.verificar(j.proj, "interno"))
    assert "Içamento: Peso das lingas:" in j.txt_log.toPlainText()
    j._dlg_tabelas.close()


def test_balao_e_traducao_dos_campos_da_linga(app):  # noqa: F811
    from interface.dica_campos import instalar
    from interface.dicas_campos_textos import dica
    from nucleo import idioma as ID
    g = GrupoLinga()
    instalar(g)
    f = g.layout()
    for r in range(f.rowCount()):
        it = f.itemAt(r, QFormLayout.LabelRole)
        lb = it.widget() if it is not None else None
        if isinstance(lb, QLabel):
            assert dica(lb.text()) is not None and getattr(lb, "_ofm_dica", None) is lb, lb.text()
    for k in ("cabo", "corrente", "cinta"):
        assert LG.TIPOS[k]["dim"] in DICAS_LINGAS
    for cod in ("en", "es"):
        tr = ID._ler(cod)
        for rot, (anim, txt) in DICAS_LINGAS.items():
            assert anim in TIPOS and tr.t(txt) != txt and (tr.t(rot) != rot or cod == "es"), (cod, rot)


def test_campo_peso_sem_corte(j, tmp_path):  # noqa: F811
    j.resize(1366, 768)
    j.show()
    _abrir(j, tmp_path)
    p = j.icamento()
    p.linga.ck_peso.setChecked(True)
    QApplication.processEvents()
    for w in (p.linga.lb_peso, p.linga.sp_peso, p.linga.ck_peso):
        assert w.isVisible() and w.width() >= min(w.minimumSizeHint().width(), 50) - 1
    assert p.linga.ck_peso.width() >= p.linga.ck_peso.sizeHint().width() - 1
