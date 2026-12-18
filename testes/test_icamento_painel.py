"""Içamento com o modelo à vista (pedido de 18/dez): geometria das lingas (ângulos, comprimentos, altura ↔ ângulo
↔ comprimento), esboço 3D "Içamento", e o painel — clique nos nós põe/tira olhais, prévia com rótulos e aviso de
ângulo, ✓ gera o mesmo modelo que o diálogo antigo, reabrir edita, Ctrl+Z, textos sem corte."""
import math

import numpy as np
import pytest

from nucleo import icamento as I
from nucleo import icamento_geo as IG
from nucleo.conversor_sap import ler_sap
from nucleo.projeto import Projeto
from testes.test_carga_clique_ui import _clicar
from testes.test_fadiga_icamento import _estrado
from testes.test_simulacoes import app, j  # noqa: F401

# 4 olhais nos cantos de um retângulo 6 × 4 m em Z = 0, CG no centro (3000, 2000): raio em planta = √(3000² + 2000²)
P4 = {1: (0, 0, 0), 2: (6000, 0, 0), 3: (0, 4000, 0), 4: (6000, 4000, 0)}
CG4 = (3000.0, 2000.0)
R4 = math.hypot(3000, 2000)


# ---- núcleo --------------------------------------------------------------------------------------------------
def test_angulos_e_comprimentos_com_resposta_analitica():
    h = R4 * math.tan(math.radians(60))
    assert IG.altura_por_angulo(P4, CG4, 60) == pytest.approx(h)
    ls = IG.lingas(P4, IG.gancho(P4, CG4, h))
    for x in ls:
        assert x["ang_h"] == pytest.approx(60) and x["ang_v"] == pytest.approx(30)
        assert x["L"] == pytest.approx(R4 / math.cos(math.radians(60)))      # = 2 R
    assert IG.angulo_por_altura(P4, CG4, R4) == pytest.approx(45)            # h = R → 45°
    assert IG.comprimento_por_altura(P4, CG4, R4) == pytest.approx(R4 * math.sqrt(2))


def test_altura_angulo_comprimento_ligados():
    """Olhais em alturas diferentes: os três caminhos dão a mesma altura; e o igual ao de icamento.montar."""
    P = {1: (0, 0, 500), 2: (6000, 0, 0), 3: (0, 4000, 0), 4: (6000, 4000, 1000)}
    cg = (2500.0, 1500.0)
    a = IG.ligar(P, cg, "angulo", 55.0)
    b = IG.ligar(P, cg, "altura", a["altura"])
    c = IG.ligar(P, cg, "comprimento", a["comprimento"])
    for k in ("altura", "angulo", "comprimento"):
        assert a[k] == pytest.approx(b[k]) == pytest.approx(c[k])
    assert a["angulo"] == pytest.approx(55.0)
    ls = IG.lingas(P, IG.gancho(P, cg, a["altura"]))
    assert min(x["ang_h"] for x in ls) == pytest.approx(55.0)
    assert max(x["L"] for x in ls) == pytest.approx(a["comprimento"])
    with pytest.raises(ValueError, match="alcança"):
        IG.ligar(P, cg, "comprimento", 1000.0)
    with pytest.raises(ValueError, match="ao menos"):
        IG.ligar(P, cg, "altura", 10.0)


def test_avisos_de_angulo_e_de_olhais_alinhados():
    ls = IG.lingas(P4, IG.gancho(P4, CG4, R4))                               # 45°
    assert IG.avisos(P4, CG4, ls, 45) == []
    av = IG.avisos(P4, CG4, ls, 60)
    assert len(av) == 1 and av[0].count("(45.0°)") == 4 and "mínimo de 60°" in av[0]
    P = {1: (0, 0, 0), 2: (3000, 0, 0), 3: (6000, 0, 0)}
    ls = IG.lingas(P, IG.gancho(P, (3000, 600), 3000))
    assert any("gira" in a for a in IG.avisos(P, (3000, 600), ls, 45))
    assert any("vertical do CG" in a for a in IG.avisos(P4, CG4, IG.lingas(P4, (0, 0, 9e3)), 5, g_atual=(0, 0, 9e3)))


def test_esboco_icamento_gravado_lido_e_trocado(tmp_path):
    m, P = _estrado()
    ol = [P[(0, 0)], P[(6000, 0)], P[(0, 4000)], P[(6000, 4000)]]
    pts = {m.nome_junta(j): m.juntas[j] for j in ol}
    g = IG.gancho(pts, CG4, 3000)
    IG.gravar_esboco(m, IG.lingas(pts, g), CG4)
    IG.gravar_esboco(m, IG.lingas(pts, g), CG4)                             # refazer troca, não duplica
    e = m.esboco
    meus = [ln for ln in e["linhas"] if ln.get("esboco") == IG.ESBOCO]
    assert len(meus) == 5 and sum(ln["construcao"] for ln in meus) == 1      # 4 lingas + prumo
    assert [s["nome"] for s in e["esbocos"]].count(IG.ESBOCO) == 1
    Projeto(tmp_path / "e.$2k", tmp_path / "t", m).salvar()
    m2 = ler_sap(tmp_path / "e.$2k")
    d = IG.do_esboco(m2)
    assert np.allclose(IG.gancho_do_esboco(m2), g) and len(d["lingas"]) == 4
    assert sorted(x["olhal"] for x in d["lingas"]) == sorted(pts)
    assert IG.tabela(m2)[2][0][3] == pytest.approx(math.hypot(R4, 3000) / 1e3, abs=1e-3)


# ---- interface -----------------------------------------------------------------------------------------------
def _tela(j):
    """Posição de cada nó na vista (pixels do VTK)."""
    ren, out = j.vista.renderer, {}
    for k, q in j.proj.sap.juntas.items():
        ren.SetWorldPoint(*q, 1.0)
        ren.WorldToDisplay()
        out[k] = np.array(ren.GetDisplayPoint()[:2])
    return out


def _abrir(j, tmp_path):
    m, P = _estrado()
    Projeto(tmp_path / "estrado.$2k", tmp_path / "t", m).salvar()
    j.abrir(str(tmp_path / "estrado.$2k"))
    j.camera("xy")
    j.desenhar()
    return j.proj.sap, P


def test_clicar_nos_poe_olhais_previa_e_aviso(j, tmp_path):  # noqa: F811
    m, P = _abrir(j, tmp_path)
    rot = []
    orig = j._rotulos
    j._rotulos = lambda pl, pts, txt, **k: (rot.extend(txt), orig(pl, pts, txt, **k))[1]
    p = j.icamento()
    assert j.ic_ativo() and j.pilha.currentWidget() is j.area_ic and p.lb_titulo.text() == "Içamento"
    assert sorted(j.ic_olhais) == sorted(I.olhais_sugeridos(m))             # começa pelos 4 cantos do topo
    j.ic_definir([])
    assert "ao menos 2 olhais" in p.lb_previa.text()
    t = _tela(j)
    for q in ((0, 0), (6000, 0), (6000, 4000), (0, 4000)):
        ev = _clicar(j, *t[P[q]])
        assert not ev.abortou                                                # clique não trava o giro da vista
    assert j.ic_olhais == [P[(0, 0)], P[(6000, 0)], P[(6000, 4000)], P[(0, 4000)]]
    _clicar(j, *t[P[(0, 4000)]])                                             # clicar de novo tira
    assert len(j.ic_olhais) == 3
    _clicar(j, *t[P[(0, 4000)]])
    assert p.lista.count() == 4 and "W = " in p.lb_previa.text() and "CG em X = 3000" in p.lb_previa.text()
    assert any("60.0° c/ horiz." in x for x in rot) and any("CG: X = 3000" in x and "W = " in x for x in rot)
    assert p.sp_ang.value() == pytest.approx(60.0)
    p.sp_alt.setValue(p.sp_alt.value() / 2)                                  # gancho mais baixo → ângulo cai
    assert p.sp_ang.value() < 45 and "⚠" in p.lb_previa.text() and "mínimo" in p.lb_previa.text()
    p.sp_comp.setValue(10.0)                                                 # comprimento manda
    assert max(x["L"] for x in j._ic_res["lingas"]) == pytest.approx(10000.0, abs=1)
    p.ed_no.setText("9999")
    p._digitou()
    assert "não existe" in p.lb_previa.text()
    j.keyPressEvent(_tecla("Escape"))
    assert not j.ic_ativo() and IG.gancho_do_esboco(m) is None              # Esc fecha sem gravar nada


def _tecla(nome):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    return QKeyEvent(QEvent.KeyPress, getattr(Qt, f"Key_{nome}"), Qt.NoModifier)


def test_confirmar_gera_o_mesmo_modelo_do_dialogo_antigo_e_reabrir_edita(j, tmp_path):  # noqa: F811
    from interface.icamento_ui import DialogoIcamento
    m, P = _abrir(j, tmp_path)
    j._em_segundo_plano = lambda func, fim, *a, **k: fim(func(*a, **k))
    d = DialogoIcamento(j, m)                                                # o diálogo antigo, mesmas entradas
    d.cb_norma.setCurrentText(I.NORMAS[2])
    antigo = d.ler()
    n_ant, r_ant = I.montar(m, **antigo)
    p = j.icamento()
    p.cb_norma.setCurrentText(I.NORMAS[2])
    assert j.ic_parametros()["altura"] == pytest.approx(r_ant["h"])
    p.recarregar.emit()                                                      # Recarregar: só o esboço
    assert j.ic_ativo() and IG.gancho_do_esboco(m) is not None and j.modificado
    j.desfazer()                                                             # Ctrl+Z tira o esboço
    assert IG.gancho_do_esboco(m) is None
    j.modificado = False                                                     # (sem a pergunta de salvar)
    arq = j.ic_confirmar(gerar=True)
    assert arq is not None and j.proj.arquivo == arq and I.config(j.proj.sap) is not None
    n = j.proj.sap
    assert float(n.verificacao["IcPeso"]) == pytest.approx(float(n_ant.verificacao["IcPeso"]), rel=1e-5)
    assert n.verificacao["IcFatores"] == n_ant.verificacao["IcFatores"]
    assert np.allclose(n.juntas[I.config(n)["gancho"]], n_ant.juntas[r_ant["gancho"]])
    for c in I.COMBOS.values():                                             # (lido do .$2k: arredondado)
        assert [x[0] for x in n.combos[c]["casos"]] == [x[0] for x in n_ant.combos[c]["casos"]]
        assert [x[1] for x in n.combos[c]["casos"]] == pytest.approx([x[1] for x in n_ant.combos[c]["casos"]])
    assert IG.gancho_do_esboco(n) is not None                                # o esboço vai junto (figuras)
    j.abrir(str(tmp_path / "estrado.$2k"))                                   # o original ficou gravado com o esboço
    m2 = j.proj.sap
    assert IG.ler_parametros(m2)["norma"] == I.NORMAS[2]
    p = j.icamento()                                                         # reabrir edita o içamento gravado
    assert p.cb_norma.currentText() == I.NORMAS[2] and sorted(j.ic_olhais) == sorted(I.olhais_sugeridos(m2))
    assert p.sp_ang.value() == pytest.approx(60.0, abs=0.05) and "⚠" not in p.lb_previa.text()


def test_textos_do_painel_sem_corte(j, tmp_path):  # noqa: F811
    from PySide6.QtWidgets import QApplication, QLabel
    j.resize(1366, 768)
    j.show()
    _abrir(j, tmp_path)
    p = j.icamento()
    QApplication.processEvents()
    for lb in p.findChildren(QLabel):
        if lb.isVisible() and lb.text():
            assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
    for w in (p.sp_ang, p.sp_alt, p.sp_comp, p.sp_min, p.cb_norma, p.lista, p.ed_no):
        assert w.isVisible() and w.width() >= min(w.minimumSizeHint().width(), 50) - 1


def test_memoria_tem_a_figura_e_a_tabela_do_esboco(j, tmp_path):  # noqa: F811
    """O modelo de içamento leva o esboço: a memória (Word) ganha a figura com lingas, ângulos e CG e a tabela."""
    from testes.test_memoria_mc import texto_docx
    m, P = _abrir(j, tmp_path)
    j._em_segundo_plano = lambda func, fim, *a, **k: fim(func(*a, **k))
    j.icamento()
    rot = []
    orig = j._rotulos
    j._rotulos = lambda pl, pts, txt, **k: (rot.extend(txt), orig(pl, pts, txt, **k))[1]
    j.modificado = False
    j.ic_confirmar(gerar=True)
    j.proj.rodar(I.COMBOS["estatico"], "1a", "interno")
    rot.clear()
    feitos = j.gerar_relatorio({"word": tmp_path / "mc.docx"}, [I.COMBOS["estatico"]], [], {})
    assert (tmp_path / "imagens" / "icamento.png").exists()
    assert any("c/ horiz." in x for x in rot) and any("CG: X = " in x for x in rot)
    x = texto_docx(feitos["word"])
    assert "Içamento — lingas" in x and "Ângulo c/ horizontal" in x
