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
