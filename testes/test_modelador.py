"""Modelador: modelo feito na interface (sem linha de comando) → .$2k → leitura igual → análise e AISC."""
import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.conversor_sap import ler_sap
from nucleo.projeto import Projeto
from testes.test_projeto import S2K


def _iguais(a, b):
    assert a.juntas.keys() == b.juntas.keys()
    for j in a.juntas:
        assert np.allclose(a.juntas[j], b.juntas[j])
    assert a.restricoes == b.restricoes
    assert a.barras == b.barras
    assert a.secoes.keys() == b.secoes.keys()
    for s in a.secoes:
        for k, v in a.secoes[s].items():
            assert b.secoes[s][k] == pytest.approx(v) if isinstance(v, float) else b.secoes[s][k] == v, (s, k)
    for k in a.materiais:
        assert b.materiais[k] == pytest.approx(a.materiais[k])
    assert a.padroes.keys() == b.padroes.keys()
    for p in a.padroes:
        pa, pb = a.padroes[p], b.padroes[p]
        assert pa.peso_proprio == pb.peso_proprio
        assert [(j, list(F)) for j, F in pa.nos] == [(j, list(F)) for j, F in pb.nos]
        assert [(c.barra, list(c.direcao), c.trechos) for c in pa.barras] == \
               [(c.barra, list(c.direcao), [tuple(t) for t in c.trechos]) for c in pb.barras]
    assert a.combos == b.combos
    assert a.grupos == b.grupos
    assert a.preferencias_aco == b.preferencias_aco


def test_ida_e_volta_do_s2k_do_sap(tmp_path):
    arq = tmp_path / "portico.$2k"
    arq.write_text(S2K, encoding="utf-8")
    a = ler_sap(arq)
    b = ler_sap(M.escrever_s2k(a, tmp_path / "copia.$2k"))
    _iguais(a, b)


def _portico():
    m = M.novo_modelo()
    m.secoes["W150X29.8"] = M.secao_catalogo("W150X29.8", "A36")
    m.secoes["U"] = M.secao_parametrica("U", "C", "A36", 152, 48.8, 8.7, 5.1)
    m.secoes["Tubo"] = M.secao_parametrica("Tubo", "Pipe", "A36", 114.3, tw=6.02)
    n = [M.adicionar_no(m, *p) for p in [(0, 0, 0), (0, 0, 3000), (4000, 0, 3000), (4000, 0, 0)]]
    f1 = M.adicionar_barra(m, n[0], n[1], "Tubo")
    f2 = M.adicionar_barra(m, n[1], n[2], "W150X29.8")
    f3 = M.adicionar_barra(m, n[2], n[3], "U")
    M.definir_apoio(m, n[0], M.APOIOS["Engaste"])
    M.definir_apoio(m, n[3], M.APOIOS["Rótula (fixo)"])
    M.definir_rotulas(m, f2, fim=("M2J", "M3J"))
    m.barras[f2]["cardinal"] = 8                                       # viga pendurada no topo (regressão 08/dez)
    m.padroes["LIVE"] = M.Padrao("LIVE")
    M.carga_distribuida(m, "LIVE", f2, "Gravity", 2.0)                 # 2 kN/m
    M.carga_distribuida(m, "LIVE", f2, "X", 0.5, 1.0, 1000, 3000)
    M.carga_nodal(m, "LIVE", n[1], [3000, 0, 0, 0, 0, 0])
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("DEAD", 1.0), ("LIVE", 1.0)]}
    m.grupos["Pilares"] = [f1, f3]
    return m, f2


def test_modelo_novo_ida_e_volta_e_validacao(tmp_path):
    m, _ = _portico()
    assert M.validar(m) == []
    _iguais(m, ler_sap(M.escrever_s2k(m, tmp_path / "novo.$2k")))
    m.restricoes.clear()
    assert "nenhum apoio definido" in M.validar(m)


def test_adicionar_no_reaproveita_posicao():
    m = M.novo_modelo()
    assert M.adicionar_no(m, 0, 0, 0) == M.adicionar_no(m, 0.2, 0, 0) == 1
    assert M.adicionar_no(m, 10, 0, 0) == 2


@pytest.mark.parametrize("perfil", ["W150X29.8", "W310X38.7", "C150X12.2"])
def test_parametrica_perto_do_catalogo(perfil):
    """Sem raios de concordância a seção fica um pouco menor que a tabelada — diferença pequena."""
    c = M.catalogo()[perfil]
    s = M.secao_parametrica("x", c["forma"], "A36", c["d"], c["bf"], c["tf"], c["tw"])
    assert s["Area"] == pytest.approx(c["A"], rel=0.05)
    assert s["I33"] == pytest.approx(c["Ix"], rel=0.05)
    assert s["Z33"] == pytest.approx(c["Zx"], rel=0.05)
    if c["forma"] == "I":            # U americano tem aba cônica (tf = média): eixo fraco não compara com aba reta
        assert s["I22"] == pytest.approx(c["Iy"], rel=0.08)
        assert s["Z22"] == pytest.approx(c["Zy"], rel=0.08)


def test_tubo_parametrico_bate_com_formula():
    s = M.secao_parametrica("t", "Pipe", "A36", 100, tw=10)
    assert s["Area"] == pytest.approx(np.pi / 4 * (100 ** 2 - 80 ** 2))
    assert s["Z33"] == pytest.approx((100 ** 3 - 80 ** 3) / 6)


def test_dividir_barra_reparte_carga():
    m, f2 = _portico()
    novas = M.dividir_barra(m, f2, 4)
    assert len(novas) == 4 and m.barras[novas[-1]]["rel_j"] == ("M2J", "M3J") and m.barras[f2]["rel_j"] == ()
    tot = 0.0
    for c in m.padroes["LIVE"].barras:
        for a, b, qa, qb in c.trechos:
            if np.allclose(c.direcao, [1, 0, 0]):
                tot += (b - a) * (qa + qb) / 2
    assert tot == pytest.approx(2000 * 0.75)                           # resultante da carga trapezoidal em X


def test_modelo_novo_roda_e_verifica(tmp_path):
    m, _ = _portico()
    p = Projeto.novo(tmp_path)
    p.sap = m
    p.salvar(tmp_path / "portico novo.$2k")
    p2 = Projeto.abrir(tmp_path / "portico novo.$2k", tmp_path / "trab")
    rod = p2.rodar("C1", "1a", "interno")
    reac = p2.reacoes(rod)
    soma_z = sum(r["F3"] for r in reac)
    peso = sum(m.materiais["A36"]["gama"] * m.secoes[b["secao"]]["Area"] *
               np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]) for b in m.barras.values())
    assert soma_z * 1e3 == pytest.approx(peso + 2.0 * 4000, rel=1e-3)   # reações em kN
    aisc = p2.verificar_aisc("1a", motor="interno")
    assert set(aisc) == set(m.barras) and all(0 < r["razao"] < 5 for r in aisc.values())


def test_material_sem_fy_nao_usado_nao_bloqueia():
    """Regressão (08/dez): o .$2k do caso de validação tem concreto 4000Psi e cabo A416Gr270 sem dados de aço, sem barra
    nenhuma — validar() acusava 'sem Fy' e a janela não deixava rodar."""
    m, _ = _portico()
    m.materiais["4000Psi"] = dict(E=24855.6, nu=0.2, gama=2.356e-5)
    assert M.validar(m) == []
    m.secoes["W150X29.8"]["Material"] = "4000Psi"
    assert "material 4000Psi: sem Fy" in M.validar(m)


@pytest.mark.parametrize("forma,d,bf,tf,tw,J,Cw", [
    ("I", 157, 153, 9.3, 6.6, 91767.27490200002, 30276592103.527874),          # W150X29.8 do SAP2000
    ("I", 399, 140, 8.8, 6.4, 94060.25181866669, 153189877045.3333),           # W410X38.8 do SAP2000
    ("C", 152.4, 54.8, 8.7, 11.1, 80006.58677699999, 1929571512.7172246)])     # C150X75X6.5 do SAP2000
def test_torcao_e_empenamento_como_o_sap(forma, d, bf, tf, tw, J, Cw):
    """Regressão (08/dez, caso de validação modelado na tela): J saía 4–12 % acima do SAP2000 e Cw do I 0,2 % acima."""
    s = M.secao_parametrica("x", forma, "A36", d, bf, tf, tw)
    assert s["TorsConst"] == pytest.approx(J, rel=1e-6)
    assert s["Cw"] == pytest.approx(Cw, rel=1e-6 if forma == "I" else 5e-3)


def test_trecho_arredondado_passa_da_ponta():
    """Regressão (08/dez, teste B): b colado do Excel com 2 casas passava 0,004 mm do fim da barra e a colagem
    inteira era recusada. Até 1 mm é cortado na ponta; além disso continua erro."""
    import pytest
    m = M.novo_modelo()
    m.secoes["W"] = M.secao_catalogo("W150X29.8", "A36")
    f = M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 1000.004, 0, 0), "W")
    M.carga_distribuida(m, "DEAD", f, "Gravity", 1.0, a=-0.3, b=1000.01)
    assert m.padroes["DEAD"].barras[-1].trechos[0][:2] == (0.0, pytest.approx(1000.004))
    with pytest.raises(ValueError):
        M.carga_distribuida(m, "DEAD", f, "Gravity", 1.0, a=0, b=1002)


def test_secao_para_cria_perfil_no_material_pedido():
    """Pedido (09/dez): escolher o material do perfil. Seção = perfil + material (como no SAP2000)."""
    from nucleo import modelador as M
    m = M.novo_modelo()
    assert M.secao_para(m, "W250X32.7") == "W250X32.7" and m.secoes["W250X32.7"]["Material"] == "A36"
    assert M.secao_para(m, "W250X32.7", "A36") == "W250X32.7"                    # já existe: reaproveita
    n = M.secao_para(m, "W250X32.7", "A572Gr50")                                # mesmo perfil, outro aço
    assert n == "W250X32.7-A572Gr50" and m.secoes[n]["Material"] == "A572Gr50"
    assert m.materiais["A572Gr50"]["Fy"] == 345.0                               # material entrou no modelo
    assert m.secoes[n]["I33"] == m.secoes["W250X32.7"]["I33"]
    assert M.secao_para(m, "W150X29.8", "A992Fy50") == "W150X29.8"               # perfil novo já no aço pedido
    with pytest.raises(ValueError):
        M.secao_para(m, "W250X32.7", "AçoInventado")
    with pytest.raises(ValueError):
        M.secao_para(m, "NAOEXISTE", "A36")
