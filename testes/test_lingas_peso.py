"""Peso por metro da linga (22/dez, nucleo/lingas.py): típico por tipo e dimensão, entra no peso próprio fora do
modelo de içamento, fica fora da análise no içamento (só informado na tabela/memória), gravado na tabela LINGAS
(arquivo antigo sem a coluna: 0) e nos parâmetros do esboço do içamento."""
import math

import pytest

from nucleo import icamento as I
from nucleo import icamento_geo as IG
from nucleo import lingas as LG
from nucleo import modelador as M
from nucleo.conversor_sap import ler_sap
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.projeto import Projeto
from testes.test_fadiga_icamento import _estrado

G = 9.80665


def _olhais(P):
    return [P[(0, 0)], P[(6000, 0)], P[(0, 4000)], P[(6000, 4000)]]


def test_peso_tipico_por_tipo():
    assert LG.peso_tipico({"tipo": "cabo", "d": 20}) == pytest.approx(1.6)
    assert LG.peso_tipico({"tipo": "corrente", "d": 13}) == pytest.approx(0.022 * 169)
    assert LG.peso_tipico({"tipo": "cinta", "d": 60}) == pytest.approx(0.48)
    assert LG.normalizar({"tipo": "cabo", "d": 20})["peso"] == 0.0         # sem peso informado: 0 (arquivo antigo)


def _rz(m, tmp_path, nome):
    if "PP" not in m.combos:
        M.definir_combinacao(m, "PP", [("DEAD", 1.0)], aco=False)
    pj = Projeto(tmp_path / f"{nome}.$2k", tmp_path / nome, m)
    rod = pj.rodar("PP", "1a", "interno")
    return sum(d["F3"] for d in pj.reacoes(rod)) * 1e3


@pytest.mark.parametrize("peso", [0.0, 50.0])
def test_peso_da_linga_entra_no_peso_proprio(tmp_path, peso):
    """Pendural vertical de 3 m (linga) do nó fixo acima ao estrado: Rz total cresce L × peso × g."""
    m, P = _estrado()
    base = _rz(m, tmp_path, "sem")
    h = M.adicionar_no(m, 3000, 0, 3000)
    M.definir_apoio(m, h, (True,) * 6)
    f = M.adicionar_barra(m, h, P[(3000, 0)], "W")
    LG.definir(m, f, {"tipo": "cabo", "d": 20, "peso": peso})
    assert LG.peso_kg(m, f) == pytest.approx(3 * peso)
    assert _rz(m, tmp_path, "com") - base == pytest.approx(3 * peso * G, rel=1e-6, abs=1e-6)


def test_mesmo_nome_com_outro_peso_ganha_sufixo():
    m = M.novo_modelo()
    a = LG.secao(m, {"tipo": "cabo", "d": 20, "peso": 1.6})
    b = LG.secao(m, {"tipo": "cabo", "d": 20, "peso": 2.0})
    assert a == "LINGA-CA-D20" and b == "LINGA-CA-D20-P2"
    assert m.materiais[a]["gama"] * m.secoes[a]["Area"] * 1e3 == pytest.approx(1.6 * G)
    assert LG.secao(m, {"tipo": "cabo", "d": 20, "peso": 1.6}) == a             # mesmo peso: a mesma seção
    assert LG.secao(m, {"tipo": "cabo", "d": 20, "peso": 1.6}, com_peso=False) == "LINGA-CA-D20-P0"


def test_icamento_sem_peso_na_analise_e_peso_informado(tmp_path):
    m, P = _estrado()
    n, r = I.montar(m, _olhais(P), ["DEAD"], I.NORMAS[0], linga={"tipo": "cabo", "d": 20, "peso": 1.6})
    assert n.materiais[I.SECAO]["gama"] == 0.0                            # o gancho continua sobre o CG
    assert all(n.barras[f]["linga"]["peso"] == 1.6 for f in r["lingas"])
    f0 = r["lingas"][0]
    LG.definir(n, f0, n.barras[f0]["linga"], I.SECAO)                     # editar no modelo de içamento: sem peso
    assert n.materiais[n.barras[f0]["secao"]]["gama"] == 0.0
    res = I.verificar(Projeto(tmp_path / "ic.$2k", tmp_path / "t", n), "interno")
    assert res["residuo"] < 1e-4 * res["W"]
    nome, cols, lin = I.tabela(res, n)
    assert cols[-1] == "Sling weight (kg)"
    for x, row in zip(res["lingas"], lin):
        assert row[-1] == pytest.approx(x["L"] / 1e3 * 1.6)
    kg = sum(row[-1] for row in lin)
    t = LG.texto_peso_icamento(n)
    assert t.startswith(f"Peso das lingas: {kg:.1f}".replace(".", ",")) and "não é somado" in t
    n2, _ = I.montar(m, _olhais(P), ["DEAD"], I.NORMAS[0], diametro=20)   # sem peso informado: nada a dizer
    assert LG.texto_peso_icamento(n2) is None and LG.texto_peso_icamento(m) is None


def test_gravar_reabrir_e_arquivo_antigo_sem_peso(tmp_path):
    m, P = _estrado()
    f = 1
    LG.definir(m, f, {"tipo": "corrente", "d": 13, "wll": 5.3, "peso": 3.8})
    arq = tmp_path / "a.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    assert m2.barras[f]["linga"]["peso"] == pytest.approx(3.8)
    s = m2.secoes[m2.barras[f]["secao"]]
    assert m2.materiais[s["Material"]]["gama"] * s["Area"] * 1e3 == pytest.approx(3.8 * G, rel=1e-4)
    txt = arq.read_text(encoding="utf-8")                                 # arquivo de antes: sem a coluna Peso
    antigo = tmp_path / "antigo.$2k"
    antigo.write_text(txt.replace("   Peso=3.8", "").replace(" Peso=3.8", ""), encoding="utf-8")
    assert "Peso=" not in antigo.read_text(encoding="utf-8").split(LG.TABELA)[1].split("\n\n")[0]
    m3 = ler_sap(antigo)
    assert m3.barras[f]["linga"]["peso"] == 0.0
    t = LG.tabela_memoria(m2)
    assert t[1][-1] == "Peso (kg/m)" and t[2][0][-1] == "3,8"


def test_parametros_do_esboco_com_peso_e_antigos_sem():
    m, P = _estrado()
    prm = dict(padroes=["DEAD"], norma=I.NORMAS[0], local="Offshore", skl=1.0, contingencia=1.0, altura=3000.0,
               diametro=20.0, lateral=0.05, manual=(2.0, 1.35, 2.0),
               linga={"tipo": "cabo", "d": 20, "wll": 3, "mbl": 0, "EA": 0, "peso": 1.7})
    IG.gravar_parametros(m, prm, "angulo", 45.0, [m.nome_junta(j) for j in _olhais(P)])
    assert IG.ler_parametros(m)["linga"]["peso"] == pytest.approx(1.7)
    m.verificacao[IG.PREFIXO + "Linga"] = "cabo;3;0;0"                  # gravado antes de 22/dez
    assert "peso" not in IG.ler_parametros(m)["linga"]
    assert math.isclose(IG.ler_parametros(m)["linga"]["wll"], 3)


def test_memoria_do_icamento_informa_o_peso_das_lingas():
    from types import SimpleNamespace
    from nucleo.memoria_calculo import secao_icamento as SI
    from nucleo.memoria_calculo.documento import _Doc
    m, P = _estrado()
    n, _ = I.montar(m, _olhais(P), ["DEAD"], I.NORMAS[0], linga={"tipo": "cabo", "d": 20, "peso": 1.6})
    d = _Doc("x", "MC")
    SI.escrever(d, None, SimpleNamespace(sap=n), {"verificacoes": {}, "criterios": []})
    txt = "\n".join(p.text for p in d.d.paragraphs)
    assert "Peso das lingas:" in txt and "não é somado ao peso içado" in txt
