"""Chumbadores em concreto nos apoios (19/dez): resistências do ACI 318-19 Cap. 17 conferidas à mão num grupo de 4,
distribuição das forças pela placa rígida, automático (menor que passa), fator ASD × majorada, avisos de
geometria (N-0134), gravação no .$2k (fora do arquivo só do SAP2000) e a verificação com as reações da análise."""
import math
from pathlib import Path

import numpy as np
import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_aci as A
from nucleo import modelador as M
from nucleo.projeto import Projeto

PRE = {"tipo": "pre", "d": "M16", "material": "F1554-36", "hef": 150, "fc": 25, "sx": 200, "sy": 200}


def test_resistencias_do_grupo_de_4_conferidas_a_mao():
    """4 × M16 F1554 Gr 36 pré-concretado, 200 × 200 mm, hef 150 mm, f'c 25 MPa fissurado, longe de bordas."""
    ch = CH.normalizar(PRE)
    f = A.forcas(ch, [20e3, 0, -40e3, 0, 0, 0])          # reação: puxa para baixo 40 kN (arrancamento), corte 20 kN
    assert f["T"] == pytest.approx([10e3] * 4) and f["V"] == pytest.approx([5e3] * 4)
    assert f["Nua"] == pytest.approx(40e3) and f["Vua"] == pytest.approx(20e3)
    phi = A.resistencias(ch, f)
    assert phi["aco_tracao"] == pytest.approx(0.75 * 157 * 400)               # φ·Ase·futa (futa < 1,9 fya)
    assert phi["aco_corte"] == pytest.approx(0.65 * 0.6 * 157 * 400)
    Nb = 10 * math.sqrt(25) * 150 ** 1.5                                      # kc = 10 (pré-concretado)
    ANc, ANco = (200 + 3 * 150) ** 2, 9 * 150 ** 2
    assert phi["cone"] == pytest.approx(0.70 * ANc / ANco * Nb)
    assert phi["pryout"] == pytest.approx(0.70 * 2 * ANc / ANco * Nb)        # kcp = 2 (hef ≥ 65 mm)
    abrg = 0.866 * 27 ** 2 - math.pi * 16 ** 2 / 4                            # porca pesada M16 (s = 27 mm)
    assert phi["pullout"] == pytest.approx(0.70 * 8 * abrg * 25)
    assert phi["borda"] is None and phi["lateral"] is None                    # sem borda
    r = A.razoes(ch, f)
    rN, rV = 40e3 / phi["cone"], 5e3 / phi["aco_corte"]
    assert r["cone"] == pytest.approx(rN) and r["aco_corte"] == pytest.approx(rV)
    assert r["interacao"] == pytest.approx((rN + rV) / 1.2)                   # as duas > 0,2 → 17.8.3
    res = CH.verificar(ch, [("C1", [20e3, 0, -40e3, 0, 0, 0], 1.0)])
    assert res["governa"] == "interacao" and res["razao"] == pytest.approx(0.4186, abs=1e-3)


def test_momento_traciona_so_uma_fila_e_cone_dos_tracionados():
    ch = CH.normalizar(PRE)
    f = A.forcas(ch, [0, 0, 0, -20e6, 0, 0])                  # placa recebe Mx = +20 kN·m → fila y = +100 tracionada
    assert sorted(f["T"]) == pytest.approx([0, 0, 50e3, 50e3])
    Nb = 10 * 5 * 150 ** 1.5
    assert A.resistencias(ch, f)["cone"] == pytest.approx(0.70 * (200 + 450) * 450 / (9 * 150 ** 2) * Nb)
    f = A.forcas(ch, [0, 0, 0, 0, 0, 10e6])                   # torção: corte = M/Σr² · r em cada um
    assert f["V"] == pytest.approx([10e6 * math.hypot(100, 100) / (4 * 2e4)] * 4)
    um = CH.normalizar({**PRE, "linhas": 1, "colunas": 1})
    assert A.forcas(um, [0, 0, 0, -5e6, 0, 0])["sem_braco"] == ["Mx"]


def test_borda_pos_instalado_nao_fissurado_e_np_do_fabricante():
    ch = CH.normalizar({"tipo": "pos", "d": "M12", "hef": 80, "borda": 150, "ha": 200, "fissurado": False})
    f = A.forcas(ch, [5e3, 0, -10e3, 0, 0, 0])
    phi = A.resistencias(ch, f)
    assert phi["pullout"] is None                             # sem Np: não verificado
    hef, ca = 80.0, 150.0
    Nb = 7 * math.sqrt(25) * hef ** 1.5
    ANc = (200 + 1.5 * hef + min(1.5 * hef, ca)) * (200 + 3 * hef)
    psi_cp = max(ca, 1.5 * hef) / (4 * hef)
    assert phi["cone"] == pytest.approx(0.65 * ANc / (9 * hef ** 2) * 1.4 * psi_cp * Nb)
    assert phi["borda"] is not None and phi["borda"] > 0
    assert "Np do fabricante (ETA/ESR) — não verificado" in CH.avisos_geometria(ch)
    com_np = CH.normalizar({**ch, "np": 20})
    assert A.resistencias(com_np, f)["pullout"] == pytest.approx(0.65 * 20e3)
    geo = {"tipo": "pos", "d": "M20", "hef": 80, "sx": 50, "sy": 50, "borda": 60}
    av = CH.avisos_geometria(CH.normalizar({**geo, "n0134": True}))           # N-0134 pedida (21/dez: opção)
    assert any("5d = 100 mm" in a for a in av) and any("espaçamento sx" in a for a in av)
    assert any("borda 60 mm" in a for a in av)
    av = CH.avisos_geometria(CH.normalizar(geo))                              # padrão: só o ACI 318-19 17.9
    assert not any("N-0134" in a for a in av)
    assert "espaçamento sx = 50 mm < 120 mm (6d, ACI 318-19 17.9.2)" in av                 # pós: 6·20
    assert "distância à borda 60 mm < 120 mm (6d, ACI 318-19 Tab. 17.9.2 b)" in av


def test_automatico_escolhe_o_menor_que_passa():
    cargas = [("C1", [20e3, 0, -40e3, 0, 0, 0], 1.6)]
    ch = CH.normalizar({**PRE, "d": "M10", "hef": 100, "auto": True})
    esc, res = CH.automatico(ch, cargas)
    assert res["razao"] <= 1.0
    i = CH.D.METRICOS.index(esc["d"])
    if i > 0:                                                 # o diâmetro anterior não passa com nenhuma hef
        menor = CH.D.METRICOS[i - 1]
        assert all(CH.verificar({**ch, "d": menor, "hef": float(h)}, cargas)["razao"] > 1.0
                   for h in CH.D.HEF_PRE if h >= 100)
    assert esc["d"] == "M16" and esc["hef"] == 100.0


def test_normalizar_recusa_dados_ruins():
    for ruim in ({"d": "M99"}, {"material": "X"}, {"linhas": 0}, {"hef": 0}, {"tipo": "?"}):
        with pytest.raises(ValueError):
            CH.normalizar(ruim)


def _coluna(tmp_path, fator_dead=1.0, tipo="Dead"):
    """Pilar de 3 m engastado na base com chumbador; no topo 10 kN em X e 20 kN para cima (DEAD)."""
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "W")
    M.definir_apoio(m, a, (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = tipo
    M.carga_nodal(m, "DEAD", b, (10e3, 0, 20e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", fator_dead)])
    CH.definir(m, a, {**PRE, "sx": 300, "sy": 300, "hef": 200})
    m.arquivo = str(tmp_path / "pilar.$2k")
    return Projeto(Path(m.arquivo), tmp_path / "trab", m), a


@pytest.mark.parametrize("fd, tipo, fator", [(1.0, "Dead", 1.6), (1.4, "Dead", 1.0), (1.4, "", 1.6)])
def test_verificacao_com_as_reacoes_da_analise_e_fator(tmp_path, fd, tipo, fator):
    """Combinação de serviço (DEAD × 1,0) → reação × 1,6; majorada (DEAD × 1,4) → × 1,0; sem padrão permanente
    vale a norma do modelo (AISC 360-16 ASD: serviço → × 1,6)."""
    p, a = _coluna(tmp_path, fd, tipo)
    rod = p.rodar("C1", "1a", "interno")
    (r,) = CH.resultados(p, [rod])
    assert r["fator"] == pytest.approx(fator) and r["combo"] == "C1"
    rea = next(d for d in p.reacoes(rod) if d["Joint"] == a)
    R = np.array([rea[k] for k in ("F1", "F2", "F3")] + [rea[k] * 1e3 for k in ("M1", "M2", "M3")]) * 1e3 * fator
    f = A.forcas(r["ch"], R)
    assert r["Nua"] == pytest.approx(f["Nua"]) and r["Vua"] == pytest.approx(fd * fator * 10e3, rel=1e-6)
    assert r["razao"] == pytest.approx(max(v for v in A.razoes(r["ch"], f).values() if v is not None))
    nome, cols, lin = CH.tabela(p, [rod])
    assert nome == "Chumbadores" and len(lin) == 1 and lin[0][1].startswith("4 × M16 ASTM F1554 Gr 36, hef 200 mm")
    assert len(cols) == len(lin[0])
    assert "razão" in CH.resumo(r) and "," in CH.rotulo_vista(r)
    from nucleo import tabelas_sap
    assert any(t[0] == "Chumbadores" for t in tabelas_sap.todas(p, [rod]))
    assert CH.linhas_log(p, [rod])[0].startswith(f"Chumbador no apoio {a}:")


def test_gravado_no_2k_e_fora_do_arquivo_so_do_sap(tmp_path):
    from nucleo.conversor_sap import ler_sap
    p, a = _coluna(tmp_path)
    p.sap.chumbadores[a].update(d="1-1/4", material="ISO-8.8", borda=250.0, np=30.0, auto=True, graute=True,
                                fissurado=False, tipo="pos", fator=1.4)
    M.escrever_s2k(p.sap, tmp_path / "v.$2k")
    m2 = ler_sap(tmp_path / "v.$2k")
    assert m2.chumbadores == {a: CH.normalizar(p.sap.chumbadores[a])}
    p.sap.chumbadores[a]["d"] = "1"                             # "1" volta como número do leitor
    M.escrever_s2k(p.sap, tmp_path / "w.$2k")
    assert ler_sap(tmp_path / "w.$2k").chumbadores[a]["d"] == "1"
    txt = M.exportar_sap(p.sap, tmp_path / "v.s2k").read_text(encoding="utf-8")
    assert "CHUMBADORES" not in txt
    M.definir_apoio(p.sap, a, (False,) * 6)                    # tirar a fixação tira o chumbador
    assert a not in p.sap.chumbadores
    with pytest.raises(ValueError):
        CH.definir(p.sap, a, PRE)                               # nó que não é apoio


def test_painel_de_fixacao_grava_chumbador_nos_nos(tmp_path):
    """Núcleo do painel (nucleo/carga_clique): apoio com chumbador em vários nós; editar lê de volta; sem a opção
    o chumbador sai."""
    from nucleo import carga_clique as CC
    from nucleo import carga_clique_editar as E
    m = M.novo_modelo()
    n = [M.adicionar_no(m, x, 0, 0) for x in (0, 1000)]
    msg = CC.aplicar(m, "apoio", n, {"apoio": "Engaste", "chumbador": True, "chumb": {**PRE, "auto": True}})
    assert "chumbador 4 × M16" in msg and "(automático)" in msg
    assert set(m.chumbadores) == set(n) and m.chumbadores[n[0]]["auto"]
    tipo, sel, par = E.ler(m, ("fixacao", n[0]))
    assert par["chumbador"] and par["chumb"]["hef"] == 150.0
    CC.aplicar(m, "apoio", [n[0]], {"apoio": "Engaste"})
    assert n[0] not in m.chumbadores and n[1] in m.chumbadores
    with pytest.raises(ValueError):
        CC.aplicar(m, "apoio", [n[0]], {"apoio": "Engaste", "chumbador": True, "chumb": {"d": "M99"}})
    assert n[0] in m.restricoes and n[0] not in m.chumbadores   # erro antes de mexer no modelo


def test_quadro_de_chumbadores_no_relatorio_word(tmp_path):
    pytest.importorskip("docx")
    import docx
    from nucleo import relatorio_analise as R
    p, a = _coluna(tmp_path)
    p.rodar("C1", "1a", "interno")
    w = R.gerar_word(p, tmp_path / "r.docx", R.resumos(p))
    doc = docx.Document(str(w))
    assert any(par.text == "Chumbadores (base em concreto)" for par in doc.paragraphs)
    celulas = [c.text for t in doc.tables for row in t.rows for c in row.cells]
    assert any(c.startswith("4 × M16 ASTM F1554 Gr 36") for c in celulas)
