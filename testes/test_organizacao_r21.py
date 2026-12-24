"""Organização r21: arquivos perto das 400 linhas divididos com os mesmos nomes importáveis dos módulos antigos
(nucleo/leitor_sw → leitor_sw_encaixe; nucleo/sap/areas_sap → areas_sap_bordas)."""
from pathlib import Path


def _linhas(m) -> int:
    return len(Path(m.__file__).read_text(encoding="utf-8").splitlines())


def test_leitor_sw_dividido_mesmos_nomes():
    """nucleo/leitor_sw.py (389 linhas): geometria do encaixe (contorno do perfil × corte do sólido) em
    nucleo/leitor_sw_encaixe; os mesmos objetos em nucleo.leitor_sw (LS._encaixar, LS.corte_2d, …)."""
    from nucleo import leitor_sw as LS
    from nucleo import leitor_sw_encaixe as LE
    for n in ("_reamostrar", "_distancia_media", "_girar", "_encaixar", "encaixar", "pontos_cardinais", "_vertices",
              "_encaixe_na_linha", "insercao", "_base_barra", "corte_2d"):
        assert getattr(LS, n) is getattr(LE, n), n
    assert LE.encaixar is LE._encaixar
    for m in (LS, LE):
        assert _linhas(m) <= 400


def test_areas_sap_dividido_mesmos_nomes():
    """nucleo/sap/areas_sap.py (380 linhas): bordas das áreas e repartição da carga em nucleo/sap/areas_sap_bordas;
    os mesmos objetos em nucleo.sap.areas_sap e no conversor_sap."""
    from nucleo import conversor_sap as CS
    from nucleo.sap import areas_sap as AS
    from nucleo.sap import areas_sap_bordas as AB
    for n in ("_geometria_barras", "_barras_na_borda", "eixos_area", "_aplicar_borda", "_um_sentido",
              "_dois_sentidos_retangulo", "_retangulo"):
        assert getattr(AS, n) is getattr(AB, n) is getattr(CS, n), n
    for m in (AS, AB):
        assert _linhas(m) <= 400


def test_relacoes_dividido_mesmos_metodos():
    """interface/esboco/relacoes.py (386 linhas): as cotas do esboço em interface/esboco/cotas_esboco
    (CotasEsbocoMixin, base do RelacoesMixin); os mesmos métodos no ControleEsboco, vindos do mesmo lugar."""
    from interface.esboco import cotas_esboco as CE
    from interface.esboco import relacoes as RL
    from interface.esboco.controle import ControleEsboco
    for n in ("plano_da_cota", "_base_pl", "editar_cota", "_cotar", "cotar_selecao", "medida_sel", "_clique_cota",
              "cotar_em"):
        assert getattr(ControleEsboco, n) is getattr(CE.CotasEsbocoMixin, n), n
        assert n not in vars(RL.RelacoesMixin), n
    assert issubclass(RL.RelacoesMixin, CE.CotasEsbocoMixin)
    for m in (RL, CE):
        assert _linhas(m) <= 400


def test_copias_unidas_r21():
    """Cópias iguais unidas: fechar() dos filtros de dica (dica_campos.FechaBalao), rowCount/columnCount/
    horizontalHeaderItem/item das tabelas sobre modelo (tabela_como_widget.ComoTabelaWidget)."""
    from interface import dica_animada as DA
    from interface import dica_campos as DC
    from interface import tabela_resultados as TR
    from interface.editor_abas import tabela_modelo as TM
    from interface.tabela_como_widget import ComoTabelaWidget
    assert DA.FiltroDica.fechar is DC.FiltroCampo.fechar is DC.FechaBalao.fechar
    for cls, item in ((TR.TabelaResultados, TR._Item), (TM.TabelaModelo, TM._Item)):
        assert cls._ITEM is item
        for n in ("rowCount", "columnCount", "horizontalHeaderItem", "item"):
            assert getattr(cls, n) is getattr(ComoTabelaWidget, n), (cls, n)


def test_fechar_balao_igual_ao_de_antes():
    from interface.dica_campos import FechaBalao

    class _Timer:
        parado = False

        def stop(self):
            self.parado = True

    class _Balao:
        fechado = False

        def fechar(self):
            self.fechado = True

    for manter in (False, True):
        f = FechaBalao()
        f.espera, f.balao = _Timer(), _Balao()
        b = f.balao
        f.fechar(manter_alvo=manter)
        assert f.balao is None and b.fechado and f.espera.parado is (not manter)
        f.fechar()                                       # sem balão: só para a espera
        assert f.espera.parado


def test_tabelas_item_e_cabecalho():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from interface.editor_abas.tabela_modelo import TabelaModelo
    from interface.tabela_resultados import TabelaResultados
    for t in (TabelaResultados(["A", "B"]), TabelaModelo(["A", "B"])):
        t.preencher([["x", 1.5], ["y", 2]])
        assert (t.rowCount(), t.columnCount()) == (2, 2)
        assert t.horizontalHeaderItem(1).text() == "B" and t.horizontalHeaderItem(2) is None
        assert sorted(t.item(i, 0).text() for i in range(2)) == ["x", "y"]      # resultados: ordenada na tela
        assert t.item(2, 0) is None and t.item(0, -1) is None and isinstance(t.item(1, 1), t._ITEM)


def test_chave_celulas_igual_a_de_antes():
    """grade.chave_celulas = a função interna de linhas_barras.pares_caixa e nos_meio_lote.barras_suspeitas."""
    import numpy as np

    from nucleo.esboco_modelo.grade import chave_celulas
    r = np.random.default_rng(5)
    CP = r.integers(-50, 50, (300, 3)).astype(np.int64)
    lo = r.integers(-60, 0, (40, 3)).astype(np.int64)
    hi = lo + r.integers(0, 5, (40, 3))
    mn = np.minimum(CP.min(0), lo.min(0))
    D = np.maximum(CP.max(0), hi.max(0)) - mn + 1
    antes = ((CP[:, 0] - mn[0]) * D[1] + (CP[:, 1] - mn[1])) * D[2] + (CP[:, 2] - mn[2])
    assert np.array_equal(chave_celulas(CP, lo, hi)(CP), antes)
    big = np.array([[0, 0, 0], [2 ** 21, 2 ** 21, 2 ** 21]], np.int64)
    assert chave_celulas(big, big, big) is None


def test_na_tela_igual_a_de_antes():
    import numpy as np

    from interface.cotas_perfil import na_tela
    tudo = np.array([[-50.0, -100.0], [50.0, 100.0], [10.0, 30.0]])
    T, esc, (x0, y0, x1, y1) = na_tela(tudo, 300, 260, 34)
    esc0 = min((300 - 68) / 100.0, (260 - 68) / 200.0)
    assert esc == esc0 and (x0, y0, x1, y1) == (-50.0, -100.0, 50.0, 100.0)
    q = T(10.0, 30.0)
    assert (q.x(), q.y()) == (150 + 10.0 * esc0, 130 - 30.0 * esc0)
