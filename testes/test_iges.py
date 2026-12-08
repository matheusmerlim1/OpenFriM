"""Importação de linhas IGES (esboço/linhas de centro do SOLIDWORKS) → barras ligadas."""
import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.iges import ler_linhas


def _iges(ents, unidade=2):
    """ents = [(tipo, forma, [parâmetros], matriz_de)] → texto IGES de colunas fixas."""
    G = f"1H,,1H;,4Hteste,8Hteste.igs,2HSW,2HSW,32,38,6,308,15,4Hteste,1.,{unidade},2HMM,1,0.01,13H261208.120000,0.001,10000.,1HA,1HB,11,0,13H261208.120000;"
    lin_g = [G[k:k + 72] for k in range(0, len(G), 72)]
    D, P = [], []
    for k, (tipo, forma, par, mat) in enumerate(ents):
        de = 2 * k + 1
        txt = f"{tipo}," + ",".join(str(x) for x in par) + ";"
        pedacos = [txt[i:i + 64] for i in range(0, len(txt), 64)]
        ini = len(P) + 1
        for pd in pedacos:
            P.append(f"{pd:<64}{de:>8}P{len(P) + 1:>7}")
        D.append(f"{tipo:>8}{ini:>8}{0:>8}{0:>8}{0:>8}{0:>8}{mat:>8}{0:>8}{'00000000':>8}D{de:>7}")
        D.append(f"{tipo:>8}{0:>8}{0:>8}{len(pedacos):>8}{forma:>8}{'':>8}{'':>8}{'':>8}{0:>8}D{de + 1:>7}")
    S = [f"{'teste':<72}S{1:>7}"]
    Gs = [f"{g:<72}G{k + 1:>7}" for k, g in enumerate(lin_g)]
    T = [f"S{1:>7}G{len(Gs):>7}D{len(D):>7}P{len(P):>7}{'':>40}T{1:>7}"]
    return "\n".join(S + Gs + D + P + T) + "\n"


def test_linhas_polilinha_transformacao(tmp_path):
    ents = [(110, 0, [0, 0, 0, 0, 0, 3000], 0),                      # pilar
            (106, 12, [2, 3, 0, 0, 3000, 2000, 0, 3000, 4000, 0, 3000], 0),   # viga em polilinha
            (110, 0, [0, 0, 0, 0, 0, 3000], 7),                      # outro pilar, transladado pela 124 (DE 7)
            (124, 0, [1, 0, 0, 4000, 0, 1, 0, 0, 0, 0, 1, 0], 0),
            (100, 0, [0, 0, 0, 1, 0, 1, 0], 0)]                      # arco: ignorado
    arq = tmp_path / "e.igs"
    arq.write_text(_iges(ents), encoding="latin-1")
    linhas, info = ler_linhas(arq)
    assert len(linhas) == 4 and info["ignoradas"] == {100: 1}
    assert np.allclose(linhas[-1][0], [4000, 0, 0]) and np.allclose(linhas[-1][1], [4000, 0, 3000])


def test_polegadas_viram_mm(tmp_path):
    arq = tmp_path / "pol.igs"
    arq.write_text(_iges([(110, 0, [0, 0, 0, 10, 0, 0], 0)], unidade=1), encoding="latin-1")
    (a, b), = ler_linhas(arq)[0]
    assert b[0] == pytest.approx(254.0)


def test_importar_divide_ligacao_em_t():
    m = M.novo_modelo()
    m.secoes["W"] = M.secao_catalogo("W150X29.8", "A36")
    linhas = [((0, 0, 3000), (4000, 0, 3000)),        # viga
              ((2000, 0, 0), (2000, 0, 3000)),        # pilar chegando no meio da viga (T)
              ((0, 0, 3000), (4000, 0, 3000.4))]      # linha repetida (dentro da tolerância): não duplica
    novas = M.importar_linhas(m, linhas, "W")
    assert len(novas) == 3 and len(m.juntas) == 4
    meio = M.adicionar_no(m, 2000, 0, 3000)
    assert sum(meio in (b["i"], b["j"]) for b in m.barras.values()) == 3


def test_importar_liga_em_barra_existente_com_tolerancia():
    """Regressão (08/dez, WK-00269 do SOLIDWORKS): a passarela (esboço em EL 35 978, W 150 começando em Y 2 540)
    chega na língua (esboço em EL 36 000, W 410 em Y 2 535) importada de OUTRO arquivo: com tolerância de 30 mm
    a ponta da W 150 tem de partir a W 410 e ficar ligada a ela."""
    m = M.novo_modelo()
    m.secoes["W410"] = M.secao_parametrica("W410", "I", "A36", 399, 140, 8.8, 6.4)
    m.secoes["W150"] = M.secao_parametrica("W150", "I", "A36", 157, 153, 9.3, 6.6)
    M.importar_linhas(m, [((17840, 2535, 36000), (19107, 2535, 36000))], "W410", tol=30)
    M.carga_distribuida(m, "DEAD", 1, "Gravity", 2.0)
    novas = M.importar_linhas(m, [((18506.5, 2540, 35978), (18506.5, 5335, 35978))], "W150", tol=30)
    assert len(novas) == 1 and len(m.barras) == 3                       # a W 410 foi partida em duas
    pe = m.barras[novas[0]]["i"]
    assert sum(pe in (b["i"], b["j"]) for b in m.barras.values()) == 3
    tot = sum((b - a) * (qa + qb) / 2 for c in m.padroes["DEAD"].barras for a, b, qa, qb in c.trechos)
    assert tot == pytest.approx(2.0 * 1267, rel=1e-3)                     # carga da W 410 continua inteira


def test_grupos_de_esboco(tmp_path):
    ents = [(110, 0, [0, 0, 0, 1000, 0, 0], 0), (110, 0, [1000, 0, 0, 1000, 1000, 0], 0),
            (110, 0, [0, 0, 0, 0, 0, 500], 0), (402, 16, [1, 2, 1, 3], 0)]   # grupo = esboço com as 2 primeiras
    arq = tmp_path / "g.igs"
    arq.write_text(_iges(ents), encoding="latin-1")
    linhas, info = ler_linhas(arq)
    assert [g["linhas"] for g in info["grupos"]] == [[0, 1], [2]]
    assert info["grupos"][0]["nome"].startswith("Esboço 1 — 2 linha(s), Z = 0")


def test_viga_que_para_na_face_vai_para_o_eixo():
    """Regressão (08/dez, WK-00269 do SOLIDWORKS): a U transversal do esboço para na face da W 150 (77,5 mm antes do
    eixo). Com tolerância 80 mm a ponta da U tem de ir para o eixo da W 150, que continua reta."""
    m = M.novo_modelo()
    m.secoes["W"] = M.secao_catalogo("W150X29.8", "A36")
    linhas = [((18506.5, 2540, 0), (18506.5, 5335, 0)), ((18953.5, 2540, 0), (18953.5, 5335, 0)),
              ((18584, 3800, 0), (18876, 3800, 0))]
    M.importar_linhas(m, linhas, "W", tol=80)
    assert len(m.barras) == 5
    xs = sorted({round(p[0], 1) for p in m.juntas.values()})
    assert xs == [18506.5, 18953.5]


def test_aplicar_perfil_pelo_botao():
    """Regressão (08/dez): o clicked do botão passava checked=False como lista de barras (TypeError)."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QPushButton
    from interface.editor import EditorModelo
    app = QApplication.instance() or QApplication([])
    m = M.novo_modelo()
    m.secoes["W"] = M.secao_catalogo("W150X29.8", "A36")
    M.importar_linhas(m, [((0, 0, 0), (1000, 0, 0))], "W")
    ed = EditorModelo()
    ed.definir_modelo(m)
    ed.recarregar()
    ed.t_barras.selectRow(0)
    ed.cb_secao_nova.setCurrentText("W200X15")
    [b for b in ed.findChildren(QPushButton) if b.text() == "Aplicar perfil às selecionadas"][0].click()
    assert m.barras[1]["secao"] == "W200X15"
