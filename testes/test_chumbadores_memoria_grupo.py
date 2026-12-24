"""Memória dos chumbadores com grupo no ressalto comum (24/dez, pedido "ajuste o OpenFriM para gerar essas imagens
certas"): o texto de quem governa cita o GRUPO (razão e combinação do grupo) quando é ele que governa, a linha do
quadro mostra a combinação e as razões do grupo, e o quadro usa TODAS as combinações de projeto — não só as
incluídas no corpo da memória — sem figuras a mais. Modelo genérico: 4 montantes de um pilar treliçado num ressalto
400 × 400, 1 chumbador por montante na quina; C1 = 1,0·DEAD e C2 = 2,0·DEAD (só C1 entra na memória)."""
from pathlib import Path

import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_combos as CC
from nucleo import chumbadores_grupo as GR
from nucleo import modelador as M
from nucleo.projeto import Projeto

BASE = {"ligacao": "ressalto", "n": 1, "tipo": "pre", "d": "5/8", "material": "F1554-36", "hef": 400, "fc": 25,
        "bx": 400, "by": 400, "hp": 300, "laje": 150, "fator": 1.0, "grupo": "CT1"}
SINAIS = ((1, 1), (-1, 1), (-1, -1), (1, -1))
E = 102.3


class Doc:
    """Documento de mentira: guarda parágrafos, tabelas e figuras."""
    def __init__(self):
        self.pars, self.tabelas, self.figuras = [], [], []

    def par(self, t="", negrito=False, italico=False):
        self.pars.append(t)

    def tabela(self, titulo, cab, lin, **k):
        self.tabelas.append((titulo, cab, lin))

    def figura(self, arq, texto, largura_cm=None):
        self.figuras.append((arq, texto))

    def eq(self, t):
        self.pars.append(t)


def modelo(tmp_path):
    """Pilar treliçado genérico: 4 montantes HSS a (±125; ±125), ressalto comum, C1 e C2."""
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    for sx, sy in SINAIS:
        a, b = M.adicionar_no(m, 125 * sx, 125 * sy, 0), M.adicionar_no(m, 125 * sx, 125 * sy, 3000)
        M.adicionar_barra(m, a, b, "T")
        M.definir_apoio(m, a, (True,) * 6)
        M.carga_nodal(m, "DEAD", b, (0, 0, 8e3, 0, 0, 0))
        CH.definir(m, a, {**BASE, "ex": sx * E, "ey": sy * E})
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    M.definir_combinacao(m, "C2", [("DEAD", 2.0)])
    m.arquivo = str(tmp_path / "ct.$2k")
    return Projeto(Path(m.arquivo), tmp_path / "trab", m)


def test_quadro_usa_todas_as_combinacoes_de_projeto(tmp_path):
    p = modelo(tmp_path)
    so_c1 = [p.rodar("C1", "1a", "interno")]
    assert [r.combo for r in CC.rodadas(p, so_c1, rodar=False)] == ["C1"]
    rods = CC.rodadas(p, so_c1)                                   # roda C2 (não estava rodada)
    assert sorted(r.combo for r in rods) == ["C1", "C2"]
    completo = CH.resultados(p, rods)
    parcial = CH.resultados(p, so_c1)
    assert all(r["grupo"]["combo"] == "C2" for r in completo)
    assert completo[0]["razao"] == pytest.approx(2 * parcial[0]["razao"], rel=1e-6)
    _, cols, lin = CH.tabela(p, rods)
    k = cols.index("Combinação")
    assert {li[k] for li in lin} == {"C2"}
    assert {li[cols.index("Razão")] for li in lin} == {round(completo[0]["grupo"]["razao"], 3)}


def test_linha_e_texto_do_grupo_que_governa(tmp_path):
    from nucleo.memoria_calculo import secao_chumbador as SC
    p = modelo(tmp_path)
    rods = CC.rodadas(p, [p.rodar("C1", "1a", "interno")])
    r = CH.resultados(p, rods)[0]
    assert r["por_grupo"] and r["combo_apoio"] == "C2" and r["razao_apoio"] < r["razao"]
    g = GR.governante(r)
    assert g["grupo"] == "CT1" and g["combo"] == "C2" and g["razao"] == pytest.approx(r["grupo"]["razao"])
    assert g["Nua"] == pytest.approx(16e3, rel=1e-3)                # 2 × 8 kN no montante, na combinação C2
    _, cols, lin = CH.tabela(p, rods)
    obs = lin[0][cols.index("Observação")]
    assert obs.startswith("apoio sozinho: razão " + f"{r['razao_apoio']:.3f}".replace(".", ","))
    doc = Doc()
    SC._governa(doc, r)
    rz = f"{r['grupo']['razao']:.3f}".replace(".", ",")
    assert doc.pars[0].startswith("Governa o grupo CT1 (apoios ") and f"razão {rz}" in doc.pars[0]
    assert doc.pars[0].endswith("combinação C2.")
    assert "apoio sozinho" in doc.pars[1] and f"{r['razao_apoio']:.3f}".replace(".", ",") in doc.pars[1]


def test_detalhe_do_grupo_mostra_o_apoio_mais_carregado(tmp_path):
    """Grupo governa (mesma razão nos 4 apoios): o detalhe do apoio é o de maior razão sozinho, não o 1º da lista."""
    from nucleo.memoria_calculo import secao_chumbador as SC
    p = modelo(tmp_path)
    m = p.sap
    j = sorted(m.chumbadores)[2]
    m.chumbadores[j] = {**m.chumbadores[j], "d": "1/2"}            # mais fraco sozinho: maior razão do apoio
    res = CH.resultados(p, CC.rodadas(p, [p.rodar("C1", "1a", "interno")]))
    alvo = max(res, key=lambda r: r["razao_apoio"])
    assert alvo["junta"] == j and alvo is not res[0]
    doc = Doc()
    SC.escrever(doc, p, res, {})
    assert any(t.startswith(f"Verificação de cada apoio sozinho — apoio {alvo['nome']}:") for t in doc.pars)
