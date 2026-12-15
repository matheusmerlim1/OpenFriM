"""Linha do tempo (pedido de 15/dez, como o SOLIDWORKS): editando um esboço, a vista mostra só o que foi criado ANTES
dele — perfis (membros, andaime), cargas, apoios e acessórios feitos depois somem até sair do esboço; o perfil feito
antes do esboço continua. Os carimbos vão para o .$2k; refazer uma feature não a move no tempo."""
import numpy as np

from nucleo import esboco as S
from nucleo import linha_tempo as LT
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.projeto import Projeto
from nucleo.sap.modelo_sap import Padrao
from testes.test_chapas import XY, app, j  # noqa: F401


def _modelo_com_historia():
    """Viga ANTES do esboço; depois: Esboço1 (2 linhas), membros nas linhas, apoio e carga."""
    m = M.novo_modelo()
    m.secoes["W150X29.8"] = M.secao_catalogo("W150X29.8", "A36")
    (antes,) = M.importar_linhas(m, [((0, 0, -1000), (0, 0, 0))], "W150X29.8")
    e = S.esboco_do_modelo(m)
    from nucleo.esboco_modelo import esbocos as ES
    nome = ES.novo(e, XY, LT.agora(m))
    for a, b in (((0, 0, 0), (2000, 0, 0)), ((2000, 0, 0), (2000, 1000, 0))):
        S.adicionar_linha(m, np.array(a, float), np.array(b, float), XY)
    ES.marcar(e, nome, XY)
    S.membro_estrutural(m, [0, 1], "W150X29.8")
    m.padroes["Q"] = Padrao("Q")
    no = next(n for n, c in m.juntas.items() if tuple(c) == (2000.0, 1000.0, 0.0))
    M.definir_apoio(m, no, (True,) * 6)
    M.carga_nodal(m, "Q", no, (0, 0, -1000.0, 0, 0, 0))
    return m, antes, nome


def test_so_o_que_veio_antes_do_esboco(tmp_path):
    m, antes, nome = _modelo_com_historia()
    v = LT.ate(m, LT.do_esboco(m, nome))
    assert list(v.barras) == [antes] and not v.restricoes and not v.padroes["Q"].nos
    assert len(m.barras) == 3 and m.padroes["Q"].nos                           # o modelo não mudou
    f = next(f for f in m.barras if f != antes)
    t0 = m.barras[f]["t"]
    from nucleo.edicao.nos_barras import partir_barra
    nova = partir_barra(m, f, M.adicionar_no(m, *(m.juntas[m.barras[f]["i"]] + m.juntas[m.barras[f]["j"]]) / 2))
    assert m.barras[nova]["t"] == t0                                         # o pedaço fica no mesmo ponto do tempo
    M.escrever_s2k(m, tmp_path / "t.$2k")
    m2 = Projeto.abrir(tmp_path / "t.$2k").sap
    v2 = LT.ate(m2, LT.do_esboco(m2, nome))
    assert len(v2.barras) == 1 and not v2.restricoes and not v2.padroes["Q"].nos
    assert m2.tempo["n"] == m.tempo["n"]


def test_refazer_feature_nao_move_no_tempo():
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    for k, (a, b) in enumerate((((0, 0, 0), (2000, 0, 0)), ((2000, 0, 0), (2000, 1000, 0)),
                                ((2000, 1000, 0), (0, 1000, 0)), ((0, 1000, 0), (0, 0, 0)))):
        S.nova_linha(e, a, b)
    t = T3.nova(m, "andaime", [e["linhas"][0]["id"]], altura=2000.0)
    LT.agora(m)
    LT.agora(m)                                                               # o tempo anda
    T3.editar(m, t["nome"], nivel=1000.0)
    assert {m.barras[f]["t"] for f in t["barras"]} == {t["t"]}
    assert {m.tempo["apoios"][j] for j in m.restricoes} == {t["t"]}


def test_editar_esboco_esconde_o_que_veio_depois(j, monkeypatch):
    m, antes, nome = _modelo_com_historia()
    j.proj.sap = m
    vistos = []
    orig = j._desenhar

    def espiao(pl, *a):
        sap = j.proj.sap
        vistos.append((sorted(sap.barras), len(sap.padroes["Q"].nos), len(sap.restricoes)))
        return orig(pl, *a)
    monkeypatch.setattr(j, "_desenhar", espiao)
    j.desenhar()
    assert vistos[-1] == (sorted(m.barras), 1, 1)                             # fora do esboço: tudo
    j.esb.editar_esboco(nome)
    assert j.esb.ativo and j.esb.limite_tempo() == LT.do_esboco(m, nome)
    j.desenhar()
    assert vistos[-1] == ([antes], 0, 0)                                      # só a viga feita antes do esboço
    assert j.proj.sap is m and len(m.barras) == 3                             # o modelo continua inteiro
    j.esb.sair(True)
    j.desenhar()
    assert vistos[-1] == (sorted(m.barras), 1, 1)
