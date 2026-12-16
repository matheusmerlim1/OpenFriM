"""Pedido de 16/dez: "ao mostrar a abraçadeira com maior carga pode só marcar qual é. e o texto que acompanha ficar
posicionado em outro lugar para não atrapalhar a imagem. permitir clicar no texto e arrastar ele". Na vista fica só o
marcador do pior caso (abraçadeira e tubo da equação (9)) com rótulo curto fora do modelo e arrastável; o detalhe vai
para o log, a tabela e a dica do marcador."""
import numpy as np

from nucleo import abracadeiras as AB
from testes.test_abracadeiras import _contrav
from testes.test_simulacoes import _Clique, app, j  # noqa: F401


def _verificado(j, tmp_path, modo="maior"):
    p, _ = _contrav(tmp_path)
    p.salvar(tmp_path / "c.$2k")
    j.abrir(str(tmp_path / "c.$2k"))
    j.vista.ren_win.SetSize(1000, 700)
    j._em_segundo_plano = lambda func, fim, *a, **k: fim(func(*a, **k))
    logs = []
    j.log = lambda t, *a, **k: logs.append(str(t))

    def escolher(d):
        d.marcar(["W"])
        d.cb_mostrar.setCurrentIndex(d.cb_mostrar.findData(modo))
        return True
    j.abracadeiras(escolher)
    j.cb_combo.setCurrentText("W")
    j.desenhar()
    return logs


def _texto(j, nome):
    return j.vista.actors[nome].GetMapper().GetInputAlgorithm().GetInput().GetPointData().GetAbstractArray(0).GetValue(0)


def test_so_marcador_e_rotulo_curto(j, tmp_path):
    logs = _verificado(j, tmp_path)
    pior, _ = AB.mais_carregada(j.abrac_res)
    nome = j.proj.sap.nome_junta(pior["no"])
    curto = _texto(j, "abrac_maior_rot-labels")
    assert curto == f"nó {nome} · {pior['razao']:.2f}".replace(".", ",")          # ex. "nó 6 · 0,05"
    assert "\n" not in curto and "Fs1" not in curto and "MAIOR" not in curto
    assert _texto(j, "abrac_tubo_en_rot-labels").startswith("tubo ") and "eq. (9)" in _texto(j, "abrac_tubo_en_rot-labels")
    assert "abrac_maior" in j.vista.actors                                          # o marcador continua
    # o detalhe saiu da vista e foi para o log (cada abraçadeira do nó, com as forças)
    assert any(t.strip().startswith(f"MAIOR FATOR — nó {nome}: fator") for t in logs)
    assert any("Fs1" in t and "governa" in t for t in logs)
    assert any(t.startswith("Tubo mais carregado (equação (9))") for t in logs)


def test_rotulo_fora_do_modelo_e_dentro_da_vista(j, tmp_path):
    _verificado(j, tmp_path)
    P = np.array([j._na_tela(q) for q in j.proj.sap.juntas.values()])
    (x0, y0), (x1, y1) = P.min(axis=0), P.max(axis=0)
    w, h = j.vista.renderer.GetSize()
    assert len(j._rotulos_abrac) == 2
    for (_, p0, pos), nome in zip(sorted(j._rotulos_abrac, key=lambda r: r[0][0]),
                                  ("abrac_maior_rot-labels", "abrac_tubo_en_rot-labels")):
        sx, sy = j._na_tela(pos)
        fora = sx < x0 or sx > x1 or sy < y0 or sy > y1
        assert fora, (nome, sx, sy, (x0, x1, y0, y1))                              # não cobre o modelo
        tw, th = j._caixa_texto(_texto(j, nome))
        assert tw / 2 <= sx <= w - tw / 2 and th / 2 <= sy <= h - th / 2          # não fica cortado
        assert nome.replace("-labels", "_chamada") in j.vista.actors              # linha até o marcador
    a, b = (j._na_tela(r[2]) for r in j._rotulos_abrac)
    assert np.linalg.norm(a - b) > 10                                             # um não fica em cima do outro


def test_rotulo_arrastavel_com_o_mouse(j, tmp_path):
    _verificado(j, tmp_path)
    j.ck_valores.setChecked(False)                     # mesmo com os valores desligados o rótulo da abraçadeira arrasta
    k = next(i for i, r in enumerate(j._arrastaveis()) if r[0][0] == "abrac")
    chave, p0, pos = j._arrastaveis()[k]
    x, y = j._na_tela(pos)
    j._clique_tela(_Clique(x, y), None)
    assert j._arrasto_rot == k                           # pegou o rótulo (não gira nem seleciona)
    j._tag_soltar = None                                 # fora da tela não há interator (nem observador)
    j._soltou(type("S", (), {"GetEventPosition": lambda s: (int(x - 300), int(y - 200)),
                             "GetCommand": lambda s, t: type("C", (), {"SetAbortFlag": lambda s, v: None})()})(), None)
    assert (j.cb_vista.currentText(), chave) in j._rot_desloc
    novo = next(r for r in j._rotulos_abrac if r[0] == chave)[2]
    assert np.linalg.norm(j._na_tela(novo) - (x - 300, y - 200)) < 3                # ficou onde soltou
    j.rotulos_no_lugar()                                                           # volta à posição automática
    assert np.linalg.norm(j._na_tela(next(r for r in j._rotulos_abrac if r[0] == chave)[2]) - (x, y)) < 3


def test_dica_com_o_detalhe_no_marcador(j, tmp_path):
    _verificado(j, tmp_path)
    pior, _ = AB.mais_carregada(j.abrac_res)
    x, y = j._na_tela(j.proj.sap.juntas[pior["no"]])
    dica = j.dica_abracadeira(x + 2, y - 2)
    assert dica.startswith("MAIOR FATOR — nó") and "Fs1" in dica
    assert j.passar_abracadeira(x + 2, y - 2)
    tubo = next(r for r in j._rotulos_abrac if r[0][0] == "tubo_en")
    assert j.dica_abracadeira(*j._na_tela(tubo[2])).startswith("Tubo mais carregado (equação (9))")
    assert j.dica_abracadeira(-400, -400) is None and not j.passar_abracadeira(-400, -400)


def test_modo_ponto_rotulo_curto_e_todas_continua(j, tmp_path):
    _verificado(j, tmp_path, "ponto")
    outro = j.abrac_res["abracadeiras"][0]["no"]
    assert j.escolher_abracadeira(outro)
    assert _texto(j, "abrac_maior_rot-labels").startswith(f"nó {j.proj.sap.nome_junta(outro)} · ")
    assert "abrac_tubo_en" not in j.vista.actors
    j.mostrar_abracadeiras("todas")
    assert "abrac_rot-labels" in j.vista.actors and "abrac_maior_rot-labels" in j.vista.actors
    j.mostrar_abracadeiras("nenhum")
    assert j._rotulos_abrac == [] and j._marcas_abrac == []                          # nada arrastável sobrando
