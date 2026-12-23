"""O olho só MOSTRA (pedido do usuário, 23/dez: "o olho só mostra o item, ele não pode anular nada"): com barras,
padrões de carga e apoios ocultos na árvore, a análise (F5), o Verificar modelo, o .$2k gravado e as figuras do
relatório usam o modelo INTEIRO; o desenho da tela é o único que não mostra o oculto. Antes o desenho trocava
proj.sap pelo modelo filtrado (e devolvia no fim): uma análise em segundo plano lia o modelo sem os ocultos."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import modelador as M, visibilidade as V  # noqa: E402
from nucleo import verificar_modelo as VM  # noqa: E402
from testes.test_interface_solidworks import app, j  # noqa: E402,F401  (fixtures)


def _modelo(j):
    """Pórtico com dois perfis (dois Membros estruturais), apoios nos pés e duas cargas."""
    m = j.proj.sap
    a, b, c, d = (M.adicionar_no(m, *p) for p in ((0, 0, 0), (0, 0, 3000), (4000, 0, 3000), (4000, 0, 0)))
    sec = "T1"
    m.secoes[sec] = dict(M.secao_catalogo("W250X32.7", "A36"), SectionName=sec)
    m.secoes["T2"] = dict(m.secoes[sec], SectionName="T2")
    M.adicionar_barra(m, a, b, sec)
    M.adicionar_barra(m, b, c, "T2")
    M.adicionar_barra(m, c, d, sec)
    M.definir_apoio(m, a, M.APOIOS["Engaste"])
    M.definir_apoio(m, d, M.APOIOS["Engaste"])
    m.padroes["Q"] = M.Padrao("Q", 0.0)
    M.carga_nodal(m, "Q", b, (5000.0, 0, -8000.0, 0, 0, 0))
    M.carga_nodal(m, "Q", c, (0, 0, -8000.0, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.4), ("Q", 1.4)])
    j._modelo_mudou()
    return m, d


def _ocultar_tudo(j, m, apoio):
    from nucleo.arvore_modelo import grupos_membros
    for ch in [("membro", *k) for k in grupos_membros(m)][:1] + [("padrao", "Q"), ("fixacao", apoio)]:
        j.alternar_oculto(ch, True)
    assert V.barras_ocultas(m) and V.padroes_ocultos(m) == {"Q"} and V.oculto(m, ("fixacao", apoio))


def _rodar(j):
    j._em_segundo_plano = lambda f, fim, *a, **kw: fim(f(*a, **kw))

    def escolher(d):
        d.marcar(d.nomes())
        d.cb_motor.setCurrentIndex(d.cb_motor.findData("interno"))
        d._ok()
        return True
    j.perguntar_ao_rodar = False
    j.rodar(escolher)
    rod = j.rodada()
    assert rod is not None
    return rod.final.desloc.tobytes(), rod.final.reacoes.tobytes() if hasattr(rod.final, "reacoes") else b""


def test_f5_igual_com_e_sem_ocultos(j):
    m, apoio = _modelo(j)
    ref = _rodar(j)
    _ocultar_tudo(j, m, apoio)
    assert _rodar(j) == ref                                            # bit a bit


def test_desenho_nao_troca_o_modelo_do_projeto(j, monkeypatch):
    """Durante o desenho (com ocultos), o Projeto continua com o modelo inteiro — o que uma análise em segundo
    plano lê nesse momento; só o desenho vê o filtrado."""
    m, apoio = _modelo(j)
    proj = j.proj
    n = (len(m.barras), len(m.restricoes), len(m.padroes["Q"].nos))
    _ocultar_tudo(j, m, apoio)
    visto = {}
    orig = j._desenhar

    def espiar(*a, **kw):
        visto["projeto"] = (proj.sap is m, len(proj.sap.barras), len(proj.sap.restricoes),
                            len(proj.sap.padroes["Q"].nos))
        visto["desenho"] = (len(j.proj.sap.barras), len(j.proj.sap.restricoes), j.proj is not proj)
        return orig(*a, **kw)
    monkeypatch.setattr(j, "_desenhar", espiar)
    j.desenhar()
    assert visto["projeto"] == (True,) + n
    assert visto["desenho"][0] < n[0] and visto["desenho"][1] < n[1] and visto["desenho"][2]
    assert j.proj is proj and proj.sap is m                            # depois do desenho, tudo como antes


def test_gravar_mantem_os_ocultos(j, tmp_path):
    from nucleo.sap.leitura import ler_sap
    m, apoio = _modelo(j)
    _ocultar_tudo(j, m, apoio)
    j.desenhar()
    arq = j.proj.salvar(str(tmp_path / "ocultos.$2k"))
    lido = ler_sap(str(arq))
    assert len(lido.barras) == len(m.barras) and set(lido.restricoes) == set(m.restricoes)
    assert len(lido.padroes["Q"].nos) == len(m.padroes["Q"].nos)
    assert lido.ocultos_vista == m.ocultos_vista                       # o olho continua só um estado da vista


def test_verificar_modelo_igual(j):
    m, apoio = _modelo(j)
    antes = [repr(x) for x in VM.verificar(j.proj.sap)]
    _ocultar_tudo(j, m, apoio)
    j.desenhar()
    from interface.janela.verificar_modelo import abrir_verificar
    d = abrir_verificar(j)
    assert [repr(x) for x in d.itens] == antes
    d.close()


def test_figura_do_relatorio_mostra_os_ocultos(j, tmp_path, monkeypatch):
    """Figura da memória / PowerPoint (imagem_analise): o modelo inteiro; a tela: sem os ocultos."""
    m, apoio = _modelo(j)
    _ocultar_tudo(j, m, apoio)
    vistos = []
    orig = j._desenhar

    def espiar(pl, *a, **kw):
        vistos.append((pl is j.vista, len(j.proj.sap.barras), len(j.proj.sap.restricoes)))
        return orig(pl, *a, **kw)
    monkeypatch.setattr(j, "_desenhar", espiar)
    j.desenhar()
    j.imagem_analise(str(tmp_path / "fig.png"), "C1", "Modelo (seções)", tamanho=(400, 300))
    tela, fig = vistos[0], vistos[-1]
    assert tela[0] and tela[1:] < (len(m.barras), len(m.restricoes))
    assert not fig[0] and fig[1:] == (len(m.barras), len(m.restricoes))


def test_vista_do_projeto():
    """ProjetoVista: só o .sap muda; métodos veem o .sap da vista; atributos e caches vão para o Projeto."""
    from interface.janela.olho_vista import ProjetoVista

    class P:
        def __init__(self):
            self.sap, self.x = "inteiro", 1

        def qual(self):
            return self.sap

        @property
        def prop(self):
            return self.sap + "!"
    p = P()
    v = ProjetoVista(p, "filtrado")
    assert v.qual() == "filtrado" and v.prop == "filtrado!" and v.x == 1 and v.projeto is p
    v.x = 2
    v.__dict__.setdefault("_cache", []).append(3)
    v.sap = "outro"
    assert p.x == 2 and p._cache == [3] and p.sap == "inteiro" and v.sap == "outro"
    import weakref
    assert weakref.ref(v)() is v
