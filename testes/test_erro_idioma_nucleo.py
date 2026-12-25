"""Tradução do núcleo (24/dez): textos em português que o núcleo mostra (mensagens de erro do desenho de perfil, do
guarda-corpo, da emenda de barras, avisos de equilíbrio, do içamento e da sapata, diálogo de atalhos do SOLIDWORKS…)
ficavam sem en/es — 101 traduzidos em nucleo/idioma/{en,es}_nucleo_12.json; os internos (identificadores CamelCase,
einsum, tabelas sintéticas, XML do SLDPRT) entram nas regras de ferramentas/idioma_ignorar.json. Aqui: nenhum texto
do núcleo com acento ou palavra portuguesa fica sem tradução (os sem acento e sem palavra portuguesa — siglas,
fórmulas, nomes do SAP2000/SOLIDWORKS — ainda estão na triagem de ferramentas/idioma_cobertura.py)."""
import importlib.util
from pathlib import Path

ARQ = Path(__file__).resolve().parent.parent / "ferramentas" / "idioma_cobertura.py"


def _cob():
    spec = importlib.util.spec_from_file_location("idioma_cobertura", ARQ)
    cob = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cob)
    return cob


def test_nucleo_sem_texto_portugues_sem_traducao():
    cob = _cob()
    for cod in ("en", "es"):
        f = cob.faltando(cod)
        pt = [s for s in f["exato"] + f["modelos"]
              if cob._ACENTO.search(s.replace("{}", "")) or cob._PT.search(s.replace("{}", ""))]
        assert pt == [], (cod, pt[:10])


def test_internos_novos():
    cob = _cob()
    for s in ("TorsConst", "GetBodies2", "IcNorma", "mki,mji->mkj", "{}Peso", "@CARGAS GERADAS - NOS",
              '<Feature Name="{}" Type="Cut-List-Item" id="{}">'):
        assert cob.interno(s), s
    for s in ("Peso das lingas: {} kg ({} kN)", "Contorno fechado", "OpenSees: flambagem sem nenhum modo",
              "Tabela 1", "Perna", "Majorada"):
        assert not cob.interno(s, "nucleo/x.py"), s


def test_traducoes_em_tempo_de_execucao(monkeypatch):
    from nucleo import idioma as I
    casos = {"en": [("barras 3 e 4 em grupos diferentes", "members 3 and 4 in different groups"),
                    ("Ponto 3 (1.5, 2, 0)", "Point 3 (1.5, 2, 0)"), ("arco sem raio", "arc without radius")],
             "es": [("rótula no nó 7", "rótula en el nudo 7"), ("Peso das lingas: 12 kg (0.12 kN)",
                                                               "Peso de las eslingas: 12 kg (0.12 kN)")]}
    for cod, pares in casos.items():
        monkeypatch.setenv("OPENFRIM_IDIOMA", cod)
        I.carregar()
        for pt, esperado in pares:
            assert I._tr().t(pt) == esperado
    monkeypatch.delenv("OPENFRIM_IDIOMA")
    I.carregar()
