"""Rodada 9 (30/dez — galpão, conferência das chamadas): no detalhe E a seta dos "Itens 8, 10" (U 100 de topo, 10 mm
no papel a 1:10) não tinha lugar a 3 mm de nó e canto e as vigas U 100 do plano terminavam no eixo, por cima da aba
do U de topo; no detalhe H o "43°" (vértice fora do centro, raios grandes vetados) caía sobre a aresta do U 75.

- aparar.manda: com a mesma seção, a peça vista de topo manda na que chega no plano;
- ligacoes._raio_topo: peça de topo sem lugar para a seta → a escala seguinte, o mesmo círculo no papel (e o
  empacotamento não a reduz);
- detalhe_lugar.angulos: os raios grandes valem quando o arco e o texto cabem no círculo; texto sobre linha pesa
  mais que texto dentro da peça;
- chamada_livrar._empurrar: a coluna de rótulos anda junta para a chamada não correr sobre a aresta."""
from types import SimpleNamespace

import numpy as np

from nucleo.detalhe import aparar as AP, detalhe_lugar as DL, empacotar as EP, ligacoes as LG


def _d(topo, alinhada=True, raio=59.0):
    return {"raio": raio, "topo": topo, "alinhada": alinhada, "xi": np.zeros(3), "xj": np.array([0.0, 0.0, 9.0]),
            "tampas": (True, True)}


def test_topo_manda_na_do_plano_com_a_mesma_secao():
    e = np.array([0.0, 0.0, 9.0])
    assert AP.manda(_d(False), _d(True), e)
    assert not AP.manda(_d(True), _d(False), e)
    assert not AP.manda(_d(False), _d(False), e)


def _vista(lado):
    """Viga no plano (bordas em ±lado) chegando numa peça de topo quadrada de lado 2·lado (mm do modelo), a 1:10."""
    q = [(-lado, -lado), (lado, -lado), (lado, lado), (-lado, lado)]
    cont = [[(-300.0, -lado), (0.0, -lado)], [(-300.0, lado), (0.0, lado)]] + [[q[k], q[(k + 1) % 4]] for k in range(4)]
    geo = SimpleNamespace(barras=[1, 2], eixos=np.array([[(-300.0, 0.0), (0.0, 0.0)], [(0.0, 0.0), (0.0, 0.0)]]),
                          contorno=np.array(cont), dono=np.array([0, 0, 1, 1, 1, 1]))
    return SimpleNamespace(geo=geo, escala=10.0, cx=0.0, cy=0.0, circulo=370.0)


def test_peca_de_topo_sem_lugar_para_a_seta_amplia_o_detalhe():
    m = SimpleNamespace(juntas={1: (0.0, 0.0, 0.0), 2: (-3000.0, 0.0, 0.0)}, secoes={"U": {"t3": 168.0}},
                        barras={7: {"i": 2, "j": 1, "secao": "U"}})
    t = LG.Tipo(1, [1], (0.0, 1.0, 0.0), [7])
    assert LG._raio_topo(m, t, _vista(20.0)) == 185.0     # 4 mm no papel: todo ponto a < 3 mm de um canto
    assert LG._raio_topo(m, t, _vista(100.0)) is None      # 20 mm: há lugar
    v = SimpleNamespace(circulo=370.0, escala_max=5.0)
    assert EP._legivel(v, 10.0, 5.0) == 5.0                 # o empacotamento não a reduz
    assert EP._legivel(SimpleNamespace(circulo=370.0), 10.0, 5.0) == 10.0   # sem ela: reduz


def test_angulo_fora_do_centro_usa_raio_grande_que_cabe_no_circulo():
    o, a, b = (-15.09, 0.0), (-6.09, 0.0), (-8.51, 6.14)              # 43°, vértice fora do centro
    S = np.array([[(-40.0, y), (40.0, y)] for y in (4.0, 6.0, 8.0)])   # o texto dos raios até 22 cai nelas
    c = {"texto": "43°", "pts": [o, a, b], "lado": 7.0}
    DL.angulos([c], S, [], rmax=33.5)
    assert c["lado"] in DL.R_EXTRA                                      # antes: só R + 8 < rmax (até 22)


def test_texto_sobre_linha_pesa_mais_que_dentro_da_peca():
    c = {"texto": "90°", "pts": [(0.0, 0.0), (9.0, 0.0), (0.0, 9.0)], "lado": 7.0}
    poli = np.array([(4.4, 4.4), (10.4, 4.4), (10.4, 10.4), (4.4, 10.4)])     # o texto do raio 7 dentro da peça
    S = np.array([[(-40.0, y), (40.0, y)] for y in np.arange(9.5, 40.0, 1.5)])   # o dos outros sobre linha
    DL.angulos([c], S, [], rmax=60.0, polis=[poli])
    assert c["lado"] == 7.0


def test_galpao_e_h_limpos():
    from nucleo.detalhe import estado as E, chamada_livre as CL
    from testes.detalhe_completo import detalhar
    from testes.detalhe_modelos_tipicos import galpao
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    d = detalhar(galpao(), est)[0]
    vs = {v.titulo.split()[1]: v for fo in d.folhas for v in fo.vistas if v.titulo.startswith("DETALHE")}
    e = vs["E"]
    assert e.escala == 5.0
    c = next(c for c in e.cotas if c["tipo"] == "drot" and c["texto"].startswith("Itens 8, 10"))
    K = np.concatenate([CL.nos(e), CL.cantos(e)])
    assert np.hypot(*(K - c["ponta"]).T).min() >= CL.PERTO               # a seta longe de nó e canto
    f = list(e.geo.barras).index(c["barra"])
    C = (np.asarray(e.geo.contorno, float) - [e.cx, e.cy]) / e.escala
    caixa = C[np.asarray(e.geo.dono) == f].reshape(-1, 2)
    outras = C[np.asarray(e.geo.dono) != f]
    x0, x1, y1 = caixa[:, 0].min() + 0.1, caixa[:, 0].max() - 0.1, caixa[:, 1].max()
    assert not [s for s in outras if abs(s[0][1] - y1) < 0.05 and abs(s[1][1] - y1) < 0.05
                and min(s[0][0], s[1][0]) < x1 and max(s[0][0], s[1][0]) > x0]   # viga do plano sobre a aba do U
    from nucleo.detalhe.conferir_chamadas import linhas_vista, textos_sobre
    h = vs["H"]
    assert not any(textos_sobre(h, a, linhas_vista(h)) for a in h.cotas if a["tipo"] == "dang")
