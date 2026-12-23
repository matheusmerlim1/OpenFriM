"""Botão "Carga de área" (5 Fixações e cargas) — pedido de 19/dez: "clico no botão e não permite selecionar". Antes
ele só abria a aba Áreas (tabela, nós digitados); agora abre o PM Chapa / Área já como "Só carga" com a carga de
área ligada, e o clique nas barras fecha o contorno — também com um lado partido por um pilar (5 barras)."""
import pytest

from nucleo.sap.modelo_sap import Padrao
from interface.esboco.painel_chapa import BARRAS
from testes.test_chapas import app, j  # noqa: F401


def _patamar(j, monkeypatch):
    """Piso 2,5 × 3,0 m a 2,5 m de altura; o lado x = 0 é partido no meio (y = 1500) por um pilar."""
    from nucleo import modelador as MD
    from nucleo.edicao.secoes import secao_para
    m = j.proj.sap
    sec = secao_para(m, "W200X26.6", "A36")
    P = [(0, 0), (2500, 0), (2500, 3000), (0, 3000), (0, 1500)]
    n = [MD.adicionar_no(m, x, y, 2500) for x, y in P]
    fs = [MD.adicionar_barra(m, n[a], n[b], sec) for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (4, 0))]
    MD.adicionar_barra(m, MD.adicionar_no(m, 0, 1500, 0), n[4], sec)          # o pilar no meio do lado
    m.padroes["PASS"] = Padrao("PASS", tipo="Live")
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: fs[x] if y == -1 else None)
    return m, fs


def test_botao_abre_o_pm_de_area_com_carga(j, monkeypatch):
    m, fs = _patamar(j, monkeypatch)
    assert j.esb.abrir_carga_area() and j.esb.chapa_pm
    pch = j.esb.pch
    assert pch.esboco() == BARRAS and pch.lb_titulo.text() == "Carga de área"
    v = pch.valores()
    assert v["tipo"] == "carga" and v["carga"] is not None and v["carga"]["padrao"] == "PASS"
    assert v["carga"]["q"] == pytest.approx(0.002) and v["carga"]["dir"] == "Gravidade (−Z)"


def test_clicar_as_5_barras_cria_a_area_e_a_carga_vai_toda_as_barras(j, monkeypatch):
    m, fs = _patamar(j, monkeypatch)
    j.esb.abrir_carga_area()
    for k in range(5):
        assert j.esb.clique_chapa(k, -1)
    assert sorted(j.esb._chapa_def["barras"]) == sorted(fs) and j.esb.pch.lista.count() == 1
    nome = j.esb.aplicar_chapa()
    assert nome and not j.esb.chapa_pm
    ks = [k for k, a in m.areas.items() if a.get("chapa") == nome]
    assert ks
    for j_ in [k for k, P in m.juntas.items() if abs(P[2]) < 0.5] + [k for k, P in m.juntas.items()
                                                                 if abs(P[2] - 2500) < 0.5 and k != fs[0]]:
        m.restricoes[j_] = (True,) * 6                              # tudo apoiado: só a soma das reações importa
    m.combos["SO_PASS"] = {"tipo": "Linear Add", "aco": None, "casos": [("PASS", 1.0)]}
    rod = j.proj.rodar("SO_PASS", "1a", motor="interno")
    soma = sum(float(r["F3"]) for r in j.proj.reacoes(rod))
    assert soma == pytest.approx(2.0 * 2.5 * 3.0, rel=1e-6)       # 2 kN/m² × 7,5 m² = 15 kN, toda nas vigas
