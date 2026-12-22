"""Desenho interativo da janela do chumbador (22/dez): planta + corte refeitos a cada mudança (geometria pura em
interface/chumbador_esquema, pintura em interface/chumbador_desenho), cotas que acompanham os valores, textos
dentro do desenho e sem sobreposição, pintura no tema claro e no escuro, sem mudar os dados da janela."""
import os

import pytest

from interface import chumbador_esquema as ES
from nucleo import chumbadores_dados as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

W, H = 400, 380
CASOS = {"padrao": {}, "borda_graute": {"borda": 150, "ha": 300, "graute": True, "linhas": 3, "tipo": "pre"},
         "longe_grande": {"borda": 5000, "ha": 9000, "sx": 600, "sy": 80, "colunas": 4},
         "uma_linha": {"linhas": 1, "colunas": 3, "sx": 150},
         "ressalto": {"ligacao": "ressalto", "tipo": "pre", "laje": 150, "n": 6},
         "ressalto_sem_laje": {"ligacao": "ressalto", "tipo": "pre", "laje": 0, "bx": 600, "by": 400},
         "vergalhao": {"material": "CA-50", "d": "V16", "ponta": "gancho", "tipo": "pre", "borda": 300}}


def _v(**kw):
    return dict(D.PADRAO, **kw)


def _cotas(**kw):
    return ES.cotas(ES.esquema(_v(**kw), W, H))


def _textos(prims):
    return [p for p in prims if p["t"] in ("texto", "cota")]


def test_cotas_acompanham_os_valores():
    c = _cotas()
    assert c["sx"] == "sx = 200" and c["sy"] == "sy = 200" and c["hef"] == "hef = 100"
    assert "ca" not in c and "ha" not in c                                    # longe de bordas, ha não informada
    c = _cotas(sx=350, sy=125.5, hef=180, borda=120, ha=400)
    assert (c["sx"], c["sy"], c["hef"]) == ("sx = 350", "sy = 125,5", "hef = 180")
    assert c["ca"] == "ca,min = 120" and c["ha"] == "ha = 400"
    assert "sy" not in _cotas(linhas=1) and "sx" not in _cotas(colunas=1)
    c = _cotas(ligacao="ressalto", bx=500, by=450, hp=250, laje=120)
    assert (c["B"], c["L"], c["H"], c["laje"]) == ("B = 500", "L = 450", "H = 250", "laje = 120")


def test_geometria_muda_com_espacamento_linhas_hef_graute_e_borda():
    base = ES.esquema(_v(), W, H)

    def aco(prims):
        return [p["c"] for p in prims if p["t"] == "circ" and p["e"] == "aco"]
    assert len(aco(base)) == 4 and len(aco(ES.esquema(_v(linhas=3, colunas=4), W, H))) == 12
    sx = [p for p in ES.esquema(_v(sx=400), W, H) if p.get("nome") == "sx"][0]
    sx0 = [p for p in base if p.get("nome") == "sx"][0]
    assert sx["p"] != sx0["p"]
    for hef, ha in ((200, 500), (120, 300)):                                   # escala proporcional no corte
        c = {p["nome"]: p for p in ES.esquema(_v(hef=hef, ha=ha), W, H) if p["t"] == "cota"}
        alt = {k: abs(c[k]["p"][1][1] - c[k]["p"][0][1]) for k in ("hef", "ha")}
        assert alt["hef"] / alt["ha"] == pytest.approx(hef / ha, rel=1e-6)
    assert not any(p.get("e") == "graute" for p in base)
    assert any(p.get("e") == "graute" for p in ES.esquema(_v(graute=True), W, H))
    assert not any(p.get("e") == "borda" for p in base)
    assert any(p.get("e") == "borda" for p in ES.esquema(_v(borda=150), W, H))
    assert any(p.get("e") == "furo" for p in base)                             # pós-instalado: furo
    assert not any(p.get("e") == "furo" for p in ES.esquema(_v(tipo="pre"), W, H))
    assert any(p.get("e") == "cone" for p in base)


def test_valor_grande_fica_fora_de_escala():
    c = {p["nome"]: p for p in ES.esquema(_v(borda=5000, ha=9000), W, H) if p["t"] == "cota"}
    assert not c["ca"]["escala"] and not c["ha"]["escala"] and c["hef"]["escala"]
    assert c["ca"]["texto"] == "ca,min = 5000"


@pytest.mark.parametrize("nome", CASOS)
@pytest.mark.parametrize("tam", [(W, H), (380, 350), (560, 420)])
def test_textos_dentro_e_sem_sobreposicao(nome, tam):
    w, h = tam
    ts = _textos(ES.esquema(_v(**CASOS[nome]), w, h))
    for t in ts:
        x, y, tw, th = t["rect"]
        assert x >= 0 and y >= 0 and x + tw <= w and y + th <= h, (nome, t["texto"])
    for i, a in enumerate(ts):
        for b in ts[i + 1:]:
            ax, ay, aw, ah = a["rect"]
            bx, by, bw, bh = b["rect"]
            assert ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay, (nome, a["texto"], b["texto"])


@pytest.fixture()
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_desenho_na_janela_acompanha_os_campos(app):
    from interface.chumbador_ui import DialogoChumbador
    dlg = DialogoChumbador(None, {})
    antes = dlg.valores()
    assert dlg.desenho.isVisibleTo(dlg) and dlg.desenho.toolTip().startswith("Esquema ilustrativo")
    assert dlg.desenho.parent() is dlg.f2.parentWidget()                      # caixa "Concreto e cálculo"
    g0 = ES.cotas(dlg.desenho.geometria(W, H))
    dlg.sp_sx.setValue(320)
    dlg.sp_hef.setValue(150)
    dlg.sp_borda.setValue(90)
    dlg.ck_graute.setChecked(True)
    dlg.sp_linhas.setValue(3)
    prims = dlg.desenho.geometria(W, H)
    g1 = ES.cotas(prims)
    assert g0["sx"] == "sx = 200" and g1["sx"] == "sx = 320" and g1["hef"] == "hef = 150"
    assert g1["ca"] == "ca,min = 90" and any(p.get("e") == "graute" for p in prims)
    assert sum(p["t"] == "circ" for p in prims) == 6
    dlg.cb_lig.setCurrentIndex(dlg.cb_lig.findData("ressalto"))
    assert "B" in ES.cotas(dlg.desenho.geometria(W, H))
    dlg.close()
    d2 = DialogoChumbador(None, antes)                                        # só visual: dados iguais
    assert d2.valores() == antes
    d2.close()


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_pinta_no_claro_e_no_escuro(app, tema):
    from PySide6.QtGui import QFontMetrics
    from interface import tema as T
    from interface.chumbador_desenho import DesenhoChumbador
    w = DesenhoChumbador()
    if tema == "escuro":
        w.setPalette(T.paleta_escura())
    for v in CASOS.values():
        w.definir(_v(**v))
        img = w.imagem(W, H)
        assert not img.isNull()
        cores = {img.pixel(x, y) for x in range(0, W, 7) for y in range(0, H, 7)}
        assert len(cores) > 4
        fundo = img.pixelColor(W - 3, H // 2).lightness()
        assert (fundo < 128) == (tema == "escuro")
        fm = QFontMetrics(w.font())
        ts = _textos(w.prims)
        for i, t in enumerate(ts):                                             # rótulo inteiro, dentro, sem sobrepor
            x, y, tw, th = t["rect"]
            assert tw >= fm.horizontalAdvance(t["texto"]) and th >= fm.height() - 1
            assert x >= 0 and y >= 0 and x + tw <= W and y + th <= H, t["texto"]
            for b in ts[i + 1:]:
                bx, by, bw, bh = b["rect"]
                assert x + tw <= bx or bx + bw <= x or y + th <= by or by + bh <= y, (t["texto"], b["texto"])
