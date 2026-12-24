"""Exceção à regra "dimensionar como o SAP2000" (decisão do usuário, 24/dez): perfil I de MESA INCLINADA (I americano,
S, IPN, J…) e cartola/telha continuam verificados com as propriedades do catálogo — razão igual à de antes do
props_sap.de_projeto — e levam o aviso de que o SAP2000 os dimensiona pelas dimensões (mesas paralelas) e diverge;
I de mesas paralelas fora da biblioteca (W Gerdau) segue o SAP2000 (test_razoes_sap)."""
import pytest

from nucleo.edicao.secoes import secao_catalogo
from nucleo.sap import props_sap as PS
from testes import bateria_sap_razoes as BR

FORA = ["IPN280", "J127X76X16", "I5”-GERDAU", "I200"]
SAP = ["W310X129.0-GERDAU", "W200X26.6-GERDAU", "HEA200", "S310X74"]
SW = {"PERFIL CARTOLA (SOLIDWORKS SolidworksDB/Profiles)": True, "TELHA ONDULADA 17 (SOLIDWORKS x)": True,
      "TELHA TRAPEZIO 40 (SOLIDWORKS x)": True, "PERFIL I AMERICANO (SOLIDWORKS x)": True,
      "s beam (SOLIDWORKS DIN)": True,
      "s section (SOLIDWORKS ansi)": True, "ipn (SOLIDWORKS DIN)": True, "rsj (SOLIDWORKS BSI)": True,
      "i (SOLIDWORKS JIS)": True, "double t (SOLIDWORKS GB)": True, "al i beam standard (SOLIDWORKS ansi)": True,
      "PERFIL W - ABNT NBR 15980 (SOLIDWORKS x)": False, "ipe (SOLIDWORKS DIN)": False, "W (Gerdau)": False,
      "PERFIL VS (SOLIDWORKS x)": False, "al i beam (SOLIDWORKS ansi)": False, "hea (SOLIDWORKS DIN)": False}


def _modelo(perfil: str):
    m = BR.viga(-20000.0, 20e6)()                      # flexão + compressão (H1.3 / H1-1)
    m.secoes[perfil] = dict(secao_catalogo(perfil, "A36"), SectionName=perfil)
    del m.secoes["W200X26.6"]
    for b in m.barras.values():
        b["secao"] = perfil
    return m


def _verificar(m, pasta):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pasta.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(m, pasta / "m.$2k"), pasta / "t")
    return pj.verificar_aisc("1a", motor="interno", combos=["C1"])


@pytest.mark.parametrize("perfil", FORA + SAP)
def test_familias(perfil):
    s = secao_catalogo(perfil, "A36")
    assert PS.fora_do_sap(s, perfil) is (perfil in FORA)
    if perfil in FORA:
        assert PS.de_projeto(s, perfil) is s           # catálogo, sem recalcular pelas dimensões


@pytest.mark.parametrize("fam", list(SW))
def test_familias_do_solidworks(monkeypatch, fam):
    """Catálogo do SOLIDWORKS (fora dos testes): mesa inclinada e cartola/telha pela família."""
    import nucleo.edicao.secoes as S
    monkeypatch.setattr(S, "entrada", lambda nome: {"familia": fam})
    for shape in ("I/Wide Flange", "Channel"):
        assert PS.fora_do_sap({"Shape": shape, "SectionName": "X"}) is SW[fam]
    assert not PS.fora_do_sap({"Shape": "Box/Tube", "SectionName": "X"})


@pytest.mark.parametrize("perfil", FORA + SAP[:2])
def test_razao_mesa_inclinada_igual_a_de_antes(tmp_path, monkeypatch, perfil):
    novo = _verificar(_modelo(perfil), tmp_path / "novo")[1]
    monkeypatch.setattr(PS, "de_projeto", lambda s, nome=None: s)     # como antes do 86beed4: catálogo
    antes = _verificar(_modelo(perfil), tmp_path / "antes")[1]
    if perfil in FORA:
        assert novo["razao"] == pytest.approx(antes["razao"], rel=1e-12)
        assert novo["aviso_sap"] == PS.AVISO_SAP
    else:                                              # mesas paralelas: pelas dimensões, como o SAP2000
        assert novo["razao"] > antes["razao"] * 1.001 and "aviso_sap" not in novo


def test_aviso_no_diagnostico_e_na_memoria(tmp_path):
    from nucleo.diagnostico import diagnosticar
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pasta = tmp_path / "d"
    pasta.mkdir()
    pj = Projeto.abrir(escrever_s2k(_modelo("IPN280"), pasta / "m.$2k"), pasta / "t")
    aisc = pj.verificar_aisc("1a", motor="interno", combos=["C1"])
    linha = PS.resumo_aviso_sap(aisc)
    assert linha.startswith("Atenção: 1 barra(s) com perfil de mesas inclinadas")
    assert linha in diagnosticar(pj, aisc, sugerir=False)["gerais"]
    assert PS.resumo_aviso_sap({1: {"razao": 0.5}}) == ""

    class Doc:
        def __init__(self):
            self.txt = []

        def __getattr__(self, nome):
            return lambda *a, **k: self.txt.extend(x for x in a if isinstance(x, str))
    from nucleo.memoria_calculo import secao_verificacao as SV

    class Num:
        def sub(self, t):
            return t
    doc = Doc()
    SV.barras(doc, Num(), pj, aisc, {"passo": "nenhum"}, {}, "AISC 360-16", "ASD")
    assert linha in doc.txt


@pytest.mark.parametrize("cod", ["en", "es"])
def test_aviso_traduzido(monkeypatch, cod):
    import nucleo.idioma as I
    monkeypatch.setenv("OPENFRIM_IDIOMA", cod)
    I.carregar()
    try:
        assert I.t(PS.AVISO_SAP) != PS.AVISO_SAP and "SAP2000" in I.t(PS.AVISO_SAP)
        t = I.t(PS.resumo_aviso_sap({1: {"aviso_sap": PS.AVISO_SAP}}))
        assert "SAP2000" in t and t.startswith(("Warning: 1 ", "Atención: 1 "))
    finally:
        monkeypatch.delenv("OPENFRIM_IDIOMA")
        I.carregar()
