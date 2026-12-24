"""Regressão (24/dez): gravar → abrir → gravar o .$2k mudava o modelo:
- tubo HSS da AISC (biblioteca do SAP2000, FromFile): ao reabrir virava o círculo exato (A 955 → 952,3 mm², I −0,3 %)
  — o SAP2000 usa as tabeladas, e o modelo antes de gravar também; agora o FromFile da tabela do SAP2000 fica;
- tubo retangular e outras seções recalculadas: a 2ª gravação punha todas na tabela própria por diferença de
  arredondamento (10 algarismos) do próprio .$2k."""
from nucleo import modelos_prontos as MP
from nucleo.conversor_sap import ler_sap
from nucleo.edicao.exportar_sap import escrever_s2k
from testes import bateria_sap_box as B

PROPS = ("Area", "I33", "I22", "TorsConst", "S33", "S22", "Z33", "Z22", "AS2", "AS3")


def _ida_volta(m, pasta):
    m1 = ler_sap(escrever_s2k(m, pasta / "a.$2k"))
    m2 = ler_sap(escrever_s2k(m1, pasta / "b.$2k"))
    return m1, m2, [(pasta / n).read_text(encoding="utf-8").splitlines()[1:] for n in ("a.$2k", "b.$2k")]


def test_hss_da_biblioteca_mantem_as_tabeladas(tmp_path):
    m = MP.gerar("plataforma")
    m1, m2, _ = _ida_volta(m, tmp_path)
    s0 = m.secoes["HSS73X4.8"]
    for mx in (m1, m2):
        s = mx.secoes["HSS73X4.8"]
        assert str(s.get("FromFile")).lower() == "yes"
        for k in PROPS:
            if s0.get(k) is not None:
                assert abs(s[k] - s0[k]) <= 1e-9 * abs(s0[k]), k


def test_segunda_gravacao_igual_a_primeira(tmp_path):
    for k, f in (("box", B.quadrado_compacto), ("plataforma", lambda: MP.gerar("plataforma"))):
        (tmp_path / k).mkdir()
        m1 = ler_sap(escrever_s2k(f(), tmp_path / k / "0.$2k"))     # já lido de arquivo: gravar de novo não muda
        _, _, (t1, t2) = _ida_volta(m1, tmp_path / k)
        assert t1 == t2, k
        assert not any("OPENSEES INTERFACE - SECOES\"" in x for x in t2), k
