"""Superposição dos padrões de carga na 1ª ordem (19/dez, nucleo/superposicao): cada padrão resolvido uma vez e cada
combinação = Σ fator × padrão. Iguais à análise direta (combinação inteira) a menos do arredondamento — tolerância
relativa TOL do maior valor de cada campo (deslocamento, reação, esforço) —, no solver interno e no OpenSees; os casos
que não são lineares (cabos, atrito, 2ª ordem) rodam inteiros, como antes."""
import numpy as np
import pytest

from nucleo import opensees as O, opensees_lote as OL, solver_lote as SL, superposicao as SP
from nucleo.edicao.combinacoes import definir_combinacao
from nucleo.edicao.links_cargas import definir_atrito
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG

TOL = 1e-9
# Andaime de tubos soltos (abraçadeiras que giram: estabilizadores com EPS = 1e-6 da seção) no OpenSees: a própria
# análise direta já tem ruído de ~4e-10 (mesma combinação com as cargas × 3, dividida por 3); somando 6 padrões o
# ruído chega a ~3e-9. Arredondamento, não diferença física.
TOL_MAL_CONDICIONADO = 1e-8
sem_opensees = pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")


def _dif(a, b) -> float:
    """Maior diferença relativa ao maior valor de cada campo (deslocamento, reação, esforço)."""
    out = 0.0
    for x, y in ((a.desloc, b.desloc), (a.reacoes, b.reacoes), (a.esforcos, b.esforcos)):
        out = max(out, float(np.abs(x - y).max() / max(np.abs(y).max(), 1e-30)))
    return out


def _superposta(rod) -> bool:
    return rod.log.startswith("Superposição")


def _direto(tmp_path, m, combos, analise, motor, monkeypatch, nome="direto"):
    """Rodadas de referência: superposição desligada (cada combinação inteira)."""
    with monkeypatch.context() as mp:
        mp.setattr(SP, "ATIVA", False)
        SL.limpar()
        p = Projeto(tmp_path / f"{nome}.$2k", tmp_path / nome, m)
        return dict(zip(combos, p.rodar_varias(combos, analise, motor)))


def _comparar(tmp_path, m, motor, monkeypatch, tol=TOL, analise="1a"):
    SL.limpar()
    p = Projeto(tmp_path / "s.$2k", tmp_path / "s", m)
    rods = p.rodar_varias(p.combos, analise, motor)
    ref = _direto(tmp_path, m, p.combos, analise, motor, monkeypatch)
    for c, r in zip(p.combos, rods):
        assert not isinstance(r, Exception), r
        assert r.combo == c and r.analise == analise and r.motor == motor
        assert r.final.desloc.shape == ref[c].final.desloc.shape
        assert r.final.esforcos.shape == ref[c].final.esforcos.shape
        assert _dif(r.final, ref[c].final) < tol, c
        assert r.avisos == ref[c].avisos
    return p, rods, ref


def test_ligada_por_padrao_e_desligavel(monkeypatch):
    assert SP.ATIVA and SP.ativa()
    monkeypatch.setenv("OPENFRIM_SEM_SUPERPOSICAO", "1")
    assert not SP.ativa()


@pytest.mark.parametrize("modelo", ["grade", "rotulas", "solto"])
def test_interno_igual_a_analise_direta(modelo, tmp_path, monkeypatch):
    """Solver interno: uma fatoração e UM resolver com os padrões como lados direitos; cada combinação igual (TOL)
    à análise inteira. "solto" = abraçadeiras que giram (liberações lineares na malha) e feixes, sem cintas."""
    m = {"grade": lambda: MG.andaime_grande(3, 1, 2, 8), "rotulas": lambda: MG.andaime_grande(3, 1, 2, 8, rotulas=True),
         "solto": lambda: MG.andaime_solto(3, 1, 2, 8, cintas=False)}[modelo]()
    chamadas = []
    orig = SP.resolver_interno
    monkeypatch.setattr(SP, "resolver_interno", lambda mo, pats, pl: chamadas.append(len(pats)) or orig(mo, pats, pl))
    _, rods, _ = _comparar(tmp_path, m, "interno", monkeypatch)
    assert all(_superposta(r) for r in rods)
    assert chamadas == [6]                                # DEAD + 5 padrões, para 8 combinações


@sem_opensees
@pytest.mark.parametrize("modelo", ["grade", "solto"])
def test_opensees_igual_a_analise_direta(modelo, tmp_path, monkeypatch):
    """OpenSees: uma análise por PADRÃO (6) em vez de uma por combinação (8); iguais à análise inteira."""
    m = MG.andaime_grande(3, 1, 2, 8) if modelo == "grade" else MG.andaime_solto(3, 1, 2, 8, cintas=False)
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")      # 1 trabalhador: um processo para os padrões
    grupos = []
    orig = OL.rodar_grupo
    monkeypatch.setattr(OL, "rodar_grupo", lambda g, *a, **k: grupos.append(len(g)) or orig(g, *a, **k))
    p, rods, _ = _comparar(tmp_path, m, "opensees", monkeypatch,
                           TOL if modelo == "grade" else TOL_MAL_CONDICIONADO)
    assert all(_superposta(r) for r in rods)
    assert grupos[0] == 6                                 # o 1º lote é o dos padrões (o resto é a referência direta)
    assert not list(p.pasta_calculo.glob("superposicao*"))   # nada de arquivo de trabalho dos padrões


def test_combinacao_de_combinacoes(tmp_path, monkeypatch):
    """Combinação que usa outras combinações (SAP2000): expandida em padrões e superposta."""
    m = MG.andaime_grande(3, 1, 2, 6)
    definir_combinacao(m, "CC1", [("C1", 1.0), ("C2", -0.5)])
    definir_combinacao(m, "CC2", [("CC1", 2.0), ("LIVE", 1.0)])
    p, rods, ref = _comparar(tmp_path, m, "interno", monkeypatch)
    por = dict(zip(p.combos, rods))
    assert {"CC1", "CC2"} <= set(por) and _superposta(por["CC2"])
    assert "CC2 = " in por["CC2"].log


def test_porticos_planos_e_espaciais_separados(tmp_path, monkeypatch):
    """Pórtico plano (o interno trava UZ/RX/RY): a combinação sem carga fora do plano roda inteira (hipótese diferente
    da dos padrões com carga fora do plano); as outras superpostas."""
    m = MG.portico(6)
    _, rods, _ = _comparar(tmp_path, m, "interno", monkeypatch)
    sup = {r.combo: _superposta(r) for r in rods}
    assert not sup["P3"] and sum(sup.values()) == 5       # P3: fator 0 no padrão H (único com carga fora do plano)


def test_tabelas_e_verificacao_iguais(tmp_path, monkeypatch):
    """Quem lê a rodada recebe o mesmo formato: tabela de esforços (com os pontos intermediários), reações e razões
    da norma iguais às da análise direta (TOL)."""
    m = MG.andaime_grande(3, 1, 2, 8)
    SL.limpar()
    p = Projeto(tmp_path / "s.$2k", tmp_path / "s", m)
    ver = p.verificar_aisc("1a", True, "interno")
    assert all(_superposta(p.rodadas[(c, "1a")]) for c in p.combos_aco())
    with monkeypatch.context() as mp:
        mp.setattr(SP, "ATIVA", False)
        SL.limpar()
        q = Projeto(tmp_path / "d.$2k", tmp_path / "d", m)
        ver_ref = q.verificar_aisc("1a", True, "interno")
    assert set(ver) == set(ver_ref)
    for f in ver:
        assert ver[f]["razao"] == pytest.approx(ver_ref[f]["razao"], rel=1e-8, abs=1e-12), f
        assert ver[f]["eq"] == ver_ref[f]["eq"] and ver[f]["combo"] == ver_ref[f]["combo"], f
    c = p.combos[0]
    ea, eb = p.esforcos(p.rodadas[(c, "1a")]), q.esforcos(q.rodadas[(c, "1a")])
    assert len(ea) == len(eb) and [r["Frame"] for r in ea] == [r["Frame"] for r in eb]
    escala = max(abs(r["M3"]) for r in eb)
    assert max(abs(x["M3"] - y["M3"]) for x, y in zip(ea, eb)) < TOL * escala
    assert len(p.reacoes(p.rodadas[(c, "1a")])) == len(q.reacoes(q.rodadas[(c, "1a")]))


def test_cabos_rodam_inteiros(tmp_path, monkeypatch):
    """Cabos (só tração, iterados): nenhuma combinação superposta; resultados idênticos aos de antes."""
    m = MG.andaime_grande(3, 1, 2, 8, cabos=True)
    SL.limpar()
    p = Projeto(tmp_path / "s.$2k", tmp_path / "s", m)
    rods = p.rodar_varias(p.combos, "1a", "interno")
    ref = _direto(tmp_path, m, p.combos, "1a", "interno", monkeypatch)
    for r in rods:
        assert not _superposta(r)
        assert np.array_equal(r.final.desloc, ref[r.combo].final.desloc)
        assert np.array_equal(r.final.esforcos, ref[r.combo].final.esforcos)


def test_atrito_roda_inteiro(tmp_path, monkeypatch):
    """Apoio com atrito (contato iterado por fora do motor): a combinação roda inteira."""
    m = MG.andaime_grande(3, 1, 2, 8)
    pe = min(m.juntas, key=lambda j: tuple(m.juntas[j][::-1]))
    definir_atrito(m, pe, 0.3)
    SL.limpar()
    p = Projeto(tmp_path / "s.$2k", tmp_path / "s", m)
    assert not any(_superposta(r) for r in p.rodar_varias(p.combos, "1a", "interno"))


def test_segunda_ordem_e_flambagem_rodam_inteiras(tmp_path):
    m = MG.andaime_grande(2, 1, 2, 5)
    SL.limpar()
    p = Projeto(tmp_path / "s.$2k", tmp_path / "s", m)
    for an in ("2a", "flamb"):
        rods = p.rodar_varias(p.combos, an, "interno")
        assert not any(isinstance(r, Exception) or _superposta(r) for r in rods), an


def test_sem_ganho_nao_superpoe(tmp_path):
    """Padrões ≥ combinações (pórtico: DEAD, H, Q em 3 combinações): nada a ganhar, todas inteiras."""
    p = Projeto(tmp_path / "s.$2k", tmp_path / "s", MG.portico(3))
    assert not any(_superposta(r) for r in p.rodar_varias(p.combos, "1a", "interno"))


def test_desligada_roda_inteiras(tmp_path, monkeypatch):
    monkeypatch.setattr(SP, "ATIVA", False)
    p = Projeto(tmp_path / "s.$2k", tmp_path / "s", MG.andaime_grande(2, 1, 2, 8))
    assert not any(_superposta(r) for r in p.rodar_varias(p.combos, "1a", "interno"))


def test_abracadeiras_desligaveis(tmp_path, monkeypatch):
    """GIRO_ABRACADEIRAS = False: o modelo com abraçadeiras que giram roda inteiro."""
    monkeypatch.setattr(SP, "GIRO_ABRACADEIRAS", False)
    p = Projeto(tmp_path / "s.$2k", tmp_path / "s", MG.andaime_solto(3, 1, 2, 8, cintas=False))
    assert not any(_superposta(r) for r in p.rodar_varias(p.combos, "1a", "interno"))


def test_cargas_que_nao_somam_rodam_inteiras(tmp_path):
    """Guarda: se as cargas da combinação nos arrays da malha não são Σ fator × padrão (montagem que não soma), a
    combinação não é superposta."""
    p = Projeto(tmp_path / "s.$2k", tmp_path / "s", MG.andaime_grande(2, 1, 2, 4))
    leve, casos = SP.elegivel(p, p.combos[0], "interno")
    pats = [SP.leve_padrao(p, leve.molde, n) for n, _ in casos]
    fcs = [fc for _, fc in casos]
    assert SP.soma_linear(leve, pats, fcs)
    leve.F = leve.F.copy()
    leve.F[np.unravel_index(np.abs(leve.F).argmax(), leve.F.shape)] *= 1.001
    assert not SP.soma_linear(leve, pats, fcs)
