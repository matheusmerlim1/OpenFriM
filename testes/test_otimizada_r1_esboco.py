"""Análise otimizada r1 — cotas do ESBOÇO como variáveis (pedido de 29/dez: "altura, largura do esboço, outras
variáveis"): largura/altura do esboço com membros e as cotas de comando que tocam membros refazem o modelo pelo
esboço — nós, barras, cargas e apoios vão junto; nó no meio de um membro anda na mesma proporção; a treliça apoiada
na linha é refeita; o modelo do usuário não muda."""
from pathlib import Path

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import esboco_rel as RE
from nucleo import modelador as M
from nucleo.esboco_modelo import esbocos as EB
from nucleo.esboco_modelo.planos import plano_base
from nucleo.otimizacao import esboco_var as EV
from nucleo.otimizacao import rodar as R
from nucleo.otimizacao import variaveis as V
from nucleo.projeto import Projeto
from nucleo.sap.modelo_sap import Padrao
from testes.test_interface_solidworks import app, j  # noqa: F401
from testes.test_otimizacao_nucleo import NORMAS, trelica_pequena

DIM_Z, DIM_X = "esboco:dim:Esboço1:z", "esboco:dim:Esboço1:x"
COTA_L1, COTA_L2 = "esboco:cota:comprimento:L1", "esboco:cota:comprimento:L2"


def portal(pasta: Path) -> Projeto:
    """Pórtico de 6 m × 3 m desenhado no esboço (colunas verticais, viga horizontal, cotas de 3 000 e 6 000 mm) e
    uma mão-francesa do meio da coluna (z = 2 000) até a viga; engastado na base; 20 kN e 5 kN no topo."""
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    pl = plano_base("XZ")
    nome = EB.novo(e, pl.nome)
    ls = []
    for a, b in (((0, 0, 0), (0, 0, 3000)), ((0, 0, 3000), (6000, 0, 3000)), ((6000, 0, 0), (6000, 0, 3000)),
                 ((0, 0, 2000), (1000, 0, 3000))):
        ln = S.nova_linha(e, a, b, pl.nome)
        ln["esboco"] = nome
        ls.append(ln)
    base = (pl.origem, pl.u, pl.v)
    for k in (0, 2):
        RE.adicionar_relacao(m, "vertical", [f"L{ls[k]['id']}"], base)
    RE.adicionar_relacao(m, "horizontal", [f"L{ls[1]['id']}"], base)
    RE.adicionar_cota(m, "comprimento", [f"L{ls[0]['id']}"], 3000.0, base=base)
    RE.adicionar_cota(m, "comprimento", [f"L{ls[1]['id']}"], 6000.0, base=base)
    S.membro_estrutural(m, [0, 2], "W200X26.6")
    S.membro_estrutural(m, [1], "W250X32.7")
    S.membro_estrutural(m, [3], "W150X13")
    for j, c in m.juntas.items():
        if abs(c[2]) < 1:
            M.definir_apoio(m, j, M.APOIOS["Engaste"])
    m.padroes["LIVE"] = Padrao("LIVE", tipo="Live")
    for j, c in m.juntas.items():
        if abs(c[2] - 3000) < 1 and c[0] in (0, 6000):
            M.carga_nodal(m, "LIVE", j, (5000, 0, -20000, 0, 0, 0))
    arq = M.escrever_s2k(m, pasta / "portal.$2k")
    return Projeto.abrir(arq, pasta / "t")


@pytest.fixture
def pp(tmp_path):
    return portal(tmp_path)


def _no(m, x, z):
    return next((j for j, q in m.juntas.items() if np.allclose(q, (x, 0, z), atol=0.5)), None)


def test_variaveis_do_esboco(pp):
    vs = {v["chave"]: v for v in V.descobrir(pp.sap)}
    assert {DIM_X, DIM_Z, COTA_L1, COTA_L2} <= set(vs)
    assert list(vs)[:2] == [DIM_X, DIM_Z]                          # geometria primeiro
    assert vs[DIM_Z]["atual"] == 3000.0 and vs[DIM_X]["atual"] == 6000.0 and vs[DIM_Z]["grupo"] == "Esboço1"
    assert vs[COTA_L1]["rotulo"] == "Esboço1 — Comprimento (L1)" and vs[COTA_L1]["tipo"] == "cota"
    assert "esboco:dim:Esboço1:y" not in vs                         # sem extensão em Y


def test_altura_do_esboco_estica_tudo_e_o_original_fica(pp):
    m = pp.sap
    vs = V.descobrir(m)
    nos0 = {j: q.copy() for j, q in m.juntas.items()}
    apoios0, cargas0 = set(m.restricoes), [j for j, _ in m.padroes["LIVE"].nos]
    c = V.copiar(m)
    assert V.aplicar(c, vs, {DIM_Z: 3600.0}) == []
    assert _no(c, 0, 3600) and _no(c, 6000, 3600) and _no(c, 0, 2400)     # mão-francesa a 2/3 da altura
    assert set(c.restricoes) == apoios0 and [j for j, _ in c.padroes["LIVE"].nos] == cargas0
    assert all(abs(c.juntas[j][2]) < 1e-9 for j in apoios0)                 # o pé fica onde está
    cotas = {x["refs"][0]: x["valor"] for x in c.esboco["cotas"]}
    assert cotas == {"L1": 3600.0, "L2": 6000.0}                             # a cota segue a geometria
    assert EV.valor_no_modelo(c, next(v for v in vs if v["chave"] == DIM_Z)) == pytest.approx(3600.0)
    assert all(np.allclose(m.juntas[j], q) for j, q in nos0.items())       # modelo do usuário intacto
    d = V.copiar(m)
    V.aplicar(d, vs, {DIM_X: 5000.0})
    assert _no(d, 5000, 0) and _no(d, 5000, 3000) and _no(d, 833.333, 3000)


def test_cota_do_esboco_com_as_relacoes_do_usuario(pp):
    vs = V.descobrir(pp.sap)
    c = V.copiar(pp.sap)
    V.aplicar(c, vs, {COTA_L1: 3500.0})
    assert _no(c, 0, 3500) and _no(c, 6000, 3500)                          # viga horizontal: o outro lado sobe
    assert _no(c, 0, 2333.333) and _no(c, 1000, 3500) and _no(c, 6000, 0)
    ln4 = c.esboco["linhas"][3]
    assert np.allclose(ln4["a"], (0, 0, 2333.333), atol=1e-2)               # ponto do esboço no meio do membro
    d = V.copiar(pp.sap)
    V.aplicar(d, vs, {COTA_L2: 6500.0})
    assert _no(d, 6500, 0) and _no(d, 6500, 3000)                          # coluna vertical leva o pé junto


def test_valor_invalido_vira_erro_da_variante(pp):
    vs = V.descobrir(pp.sap)
    with pytest.raises(ValueError):
        V.aplicar(V.copiar(pp.sap), vs, {DIM_Z: 0.0})
    assert V.aplicar(V.copiar(pp.sap), vs, {DIM_Z: -5.0}, forcar=True)       # Adotar: avisa e não quebra


def test_rodar_variantes_de_altura(pp):
    vs = V.descobrir(pp.sap)
    res = R.rodar_todas(pp, vs, {DIM_Z: [2500.0, 3000.0, 3500.0]}, NORMAS, 0.8, "interno")
    assert all(r["erro"] is None for r in res)
    alt = {r["valores"][DIM_Z]: r for r in res}
    assert alt[2500.0]["massa"] < alt[3000.0]["massa"] < alt[3500.0]["massa"]
    assert alt[2500.0]["desloc"] < alt[3500.0]["desloc"]                    # mais alto, mais flexível
    assert pp.sap.esboco["cotas"][0]["valor"] == 3000.0


def test_vao_da_trelica_pelo_esboco(tmp_path):
    p = trelica_pequena(tmp_path)
    vs = V.descobrir(p.sap)
    ch = next(v["chave"] for v in vs if v["chave"].startswith("esboco:dim:") and v["chave"].endswith(":x"))
    c = V.copiar(p.sap)
    V.aplicar(c, vs, {ch: 7000.0})
    xs = sorted(round(float(c.juntas[j][0])) for j in c.restricoes)
    assert xs == [0, 7000] and max(round(float(q[0])) for q in c.juntas.values()) == 7000
    assert c.esboco["trelicas"][0]["barras"] and V.massa(c) > V.massa(p.sap)


def test_janela_varia_a_altura_do_esboco_e_adota(j, tmp_path):  # noqa: F811
    """Pela janela, como o usuário: marca a altura do Esboço1, passo 500, 1 abaixo e 1 acima, roda, escolhe a de
    3 500 mm no gráfico de deslocamento e clica em Adotar; Ctrl+Z volta o pórtico para 3 000 mm."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QGroupBox
    from interface.janela.otimizada import abrir
    j._carregar(portal(tmp_path))
    d = abrir(j)
    assert "Esboço1" in [g.title() for g in d.findChildren(QGroupBox)]
    for n, ck in d.ck_normas.items():
        ck.setChecked(n == "AISC 360-16")
    ln = next(x for x in d.linhas if x.var["chave"] == DIM_Z)
    QTest.mouseClick(ln.ck, Qt.LeftButton, Qt.NoModifier, QPoint(6, ln.ck.height() // 2))
    assert ln.ck.isChecked()
    ln.sp_passo.setValue(500)
    ln.barra.definir(1, 1)
    assert ln.valores() == [2500.0, 3000.0, 3500.0]
    res = d.rodar(sincrono=True)
    assert len(res) == 3 and all(r["erro"] is None for r in res)
    d.show()
    d.cb_grafico.setCurrentIndex(d.cb_grafico.findData("desloc"))
    g = d.grafico
    g.anim.stop()
    g.t = 1.0
    g.grab()
    alvo = next(i for i, r in enumerate(res) if r["valores"][DIM_Z] == 3500.0)
    q = next(p for p, i in g._pontos if i == alvo)
    QTest.mouseClick(g, Qt.LeftButton, Qt.NoModifier, QPoint(int(q.x()), int(q.y())))
    assert d.bt_aplicar.text() == f"Adotar {res[alvo]['nome']} no modelo (3 500)"
    QTest.mouseClick(d.bt_aplicar, Qt.LeftButton)
    QApplication.processEvents()
    assert _no(j.proj.sap, 0, 3500) and _no(j.proj.sap, 6000, 3500)
    assert "Modelo atualizado" in d.lb_aplicado.text()
    nova = next(x for x in d.linhas if x.var["chave"] == DIM_Z)
    assert nova.var["atual"] == 3500.0                                # a janela relê o modelo
    j.desfazer()
    assert _no(j.proj.sap, 0, 3000) and not _no(j.proj.sap, 0, 3500)
    d.close()


@pytest.mark.parametrize("vao", [4500.0, 7000.0, 9000.0])
def test_vao_esticado_mantem_paineis_e_cargas(tmp_path, vao):
    """29/dez ("tem que estar correta, não pode gerar valores errados"): ao variar o vão, a treliça mantém o número de
    painéis (o painel cresce na proporção) — mesmos nós, cada nó de cima com os seus 4 kN e a carga total igual (antes,
    com painel fixo de 1 m, o vão de 7 m ganhava um nó na ponta sem carga)."""
    p = trelica_pequena(tmp_path)
    vs = V.descobrir(p.sap)
    ch = next(v["chave"] for v in vs if v["chave"].startswith("esboco:dim:") and v["chave"].endswith(":x"))
    c = V.copiar(p.sap)
    V.aplicar(c, vs, {ch: vao})

    def cargas(m):
        tot, por_no = np.zeros(6), {}
        for j, F in m.padroes["LIVE"].nos:
            tot += F
            por_no[j] = por_no.get(j, 0.0) + F[2]
        return tot, por_no
    t0, _ = cargas(p.sap)
    t1, n1 = cargas(c)
    assert np.allclose(t0, t1)                                            # nada some, nada aparece
    assert len(c.juntas) == len(p.sap.juntas) and len(c.barras) == len(p.sap.barras)
    de_cima = [j for j, q in c.juntas.items() if q[2] > 1]
    assert de_cima and all(n1.get(j) == pytest.approx(-4000.0) for j in de_cima)
    assert c.esboco["trelicas"][0]["painel"] == pytest.approx(1000.0 * vao / 6000.0)
    assert max(float(q[0]) for q in c.juntas.values()) == pytest.approx(vao)
