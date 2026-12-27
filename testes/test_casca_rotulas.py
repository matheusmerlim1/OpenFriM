"""Casca-2 (6): rótula / liberação da barra representada na análise em CASCAS (nucleo/casca_rotulas): o corpo
rígido da ponta vai a um nó mestre próprio, ligado à junta só nos graus que a barra transmite (eixos locais), com a
mola parcial pela rigidez dela.

- viga W200X26.6 de 6 m engastada nas duas juntas, M3 liberado nas duas pontas, 5 N/mm: M3 integrado na ponta ≈ 0,
  momento de engaste ≈ 0 e flecha 5qL⁴/384EI (+1,5 %: cortante e empenamento da casca, como a biapoiada sem rótula);
- mola parcial de M3 (5·10⁹ N·mm/rad) nas duas pontas: momento de engaste igual ao das barras;
- balanço com M3 liberado no engaste: mecanismo — a verificação do modelo dá o erro e a análise avisa;
- pórtico (2 pilares engastados + viga rotulada nas duas pontas): reações ≈ as das barras (≤ 1 %);
- liberação instável nas duas pontas (T e T): aviso de mecanismo na casca; o de "rótula não representada" saiu."""
import numpy as np

from testes.test_casca_esforcos_norma import _modos, _proj


def _viga(bal=False, molas=None):
    from nucleo import modelador as MD
    from nucleo.edicao.links_cargas import definir_rotulas
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    s = secao_para(m, "W200X26.6", "A36")
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 3000 if bal else 6000, 0, 0)
    f = MD.adicionar_barra(m, a, b, s)
    m.padroes["DEAD"].peso_proprio = 0.0
    MD.definir_apoio(m, a, (True,) * 6)
    if bal:
        definir_rotulas(m, f, ("M3I",), ())
        MD.carga_nodal(m, "DEAD", b, [0, 0, -1000.0, 0, 0, 0])
    else:
        MD.definir_apoio(m, b, (True,) * 6)
        definir_rotulas(m, f, ("M3I",), ("M3J",), molas)
        MD.carga_distribuida(m, "DEAD", f, "Gravity", 5.0)
    return m, f, a, b


def _rodar(m, tmp, modo="cascas"):
    from nucleo import casca_config as CC
    CC.definir_modelo(m, modo)
    tmp.mkdir(exist_ok=True)
    pj = _proj(m, tmp, modo)
    return pj, pj.rodar("DEAD", "1a", "interno")


def _reacoes(pj, rod):
    from nucleo.saida_sap import tabela_reacoes
    return {x["Joint"]: np.array([x[k] for k in ("F1", "F2", "F3", "M1", "M2", "M3")])
            for x in tabela_reacoes(pj.sap, pj.mapa("DEAD"), rod.final, "DEAD")}


def test_rotula_m3_nas_duas_pontas_vira_biapoiada(tmp_path):
    from nucleo.casca_conversao import modelo_analise
    from nucleo.saida_sap import esforcos_colunas, tabela_deslocamentos
    m, f, a, b = _viga()
    pj, rod = _rodar(m, tmp_path)
    mc = modelo_analise(pj)
    assert len(mc.casca_rotulas) == 2 and not any("não é representada" in x for x in mc.avisos_casca)
    R = _reacoes(pj, rod)
    assert abs(R[a][4]) < 1e-3 and abs(R[b][4]) < 1e-3 and abs(R[a][2] - 15.0) < 1e-6   # kN·m, kN
    est, c = esforcos_colunas(pj.sap, pj.mapa("DEAD"), rod.final)
    M3 = np.asarray(c["M3"], float)[np.asarray(est["frame"]) == f]
    assert abs(M3[0]) < 0.01 * 22.5 and abs(M3[-1]) < 0.01 * 22.5 and abs(M3.max() - 22.5) < 0.01 * 22.5
    J = mc.casca_mapa[f]["juntas"]
    u = {x["Joint"]: x["U3"] for x in tabela_deslocamentos(mc, pj.mapa("DEAD"), rod.final, "DEAD")}
    flecha = -float(np.mean([u[j] for j in J[len(J) // 2]]))
    s = m.secoes[m.barras[f]["secao"]]
    teoria = 5 * 5.0 * 6000.0 ** 4 / (384 * m.materiais[s["Material"]]["E"] * s["I33"])
    assert 1.0 < flecha / teoria < 1.03


def test_mola_parcial_igual_as_barras(tmp_path):
    m, f, a, b = _viga(molas={"M3I": 5e9, "M3J": 5e9})
    Mb = _reacoes(*_rodar(m, tmp_path / "b", "barras"))[a][4]
    Mc = _reacoes(*_rodar(m, tmp_path / "c"))[a][4]
    assert abs(Mb) > 5.0 and abs(Mc - Mb) < 0.01 * abs(Mb)


def test_balanco_rotulado_e_mecanismo(tmp_path):
    from nucleo import casca_config as CC
    from nucleo import verificar_modelo as VM
    m, f, a, b = _viga(bal=True)
    CC.definir_modelo(m, "cascas")
    assert any(x["nivel"] == "erro" and x["texto"].startswith("Mecanismo") for x in VM.verificar(m))
    _, rod = _rodar(m, tmp_path)
    assert any(str(x).startswith("Mecanismo") for x in rod.avisos)


def test_portico_com_viga_rotulada(tmp_path):
    from nucleo.edicao.links_cargas import definir_rotulas
    from testes.test_casca_esforcos_norma import _portico
    m, fs = _portico()
    definir_rotulas(m, fs[2], ("M3I",), ("M3J",))
    R = {k: _reacoes(*_rodar(m, tmp_path / k, k)) for k in ("barras", "cascas")}
    escala = max(np.abs(v).max() for v in R["barras"].values())
    for j in R["barras"]:
        assert np.abs(R["cascas"][j] - R["barras"][j]).max() < 0.01 * escala


def test_liberacao_instavel_avisa():
    from nucleo import casca_conversao as CV
    from nucleo.edicao.links_cargas import definir_rotulas
    m, f, a, b = _viga()
    definir_rotulas(m, f, ("TI",), ("TJ",))
    mc = CV.converter(m)
    assert any("liberação nas duas pontas" in x and "(T)" in x for x in mc.avisos_casca)


def test_esforcos_do_portico_rotulado_perto_das_barras(tmp_path):
    from nucleo.edicao.links_cargas import definir_rotulas
    from testes.test_casca_esforcos_norma import _comparar, _portico
    m, fs = _portico()
    definir_rotulas(m, fs[2], ("M3I",), ("M3J",))
    r = _modos(m, tmp_path)
    for f in fs:
        _comparar(r, f, tol=0.02, tol_razao=0.01)
