"""Malha reaproveitada entre combinações (17/dez, nucleo.sap.mastan_cargas): a 1ª combinação monta a malha e guarda
um molde; as combinações com os mesmos pontos de carga copiam o molde e recebem só as cargas. A malha de cada
combinação tem de sair IGUAL, bit a bit, à da montagem completa (montar_mastan) — abraçadeiras que giram, cintas,
cabos, rótulas, links, inserção, trecho parcial, pontual, recalque, deformação imposta e área de carga."""
import numpy as np
import pytest

from nucleo import abracadeira_giro as AG
from nucleo.modelo import Barra, Modelo, No
from nucleo.projeto import Projeto
from nucleo.sap import mastan as MS
from nucleo.sap import mastan_cargas as MC
from nucleo.sap.mastan import montar_mastan
from nucleo.solver import eixos_locais
from testes import modelos_grandes as MG

MODELOS = {"solto": lambda: MG.andaime_solto(3, 1, 2, 4), "rotulas": lambda: MG.andaime_grande(3, 1, 2, 3, rotulas=True),
           "cabos": lambda: MG.andaime_grande(3, 1, 2, 3, cabos=True), "misto": MG.portico_misto}


def _dados(mod: Modelo, mapa: dict) -> tuple:
    """Tudo o que a análise lê da malha, como números (comparação bit a bit) e texto."""
    nos = np.array([[n.x, n.y, n.z, *n.carga, *n.recalque, *n.restricao] for n in mod.nos], float)
    bs = np.array([[b.ni, b.nj, b.secao, b.material, b.beta, *b.carga_unif, *b.temperatura, b.lig_i.kz, b.lig_i.ky,
                    b.lig_j.kz, b.lig_j.ky] for b in mod.barras], float)
    return (nos, bs, repr([vars(s) for s in mod.secoes]), repr(mod.vinculos), mod.titulo, repr(mod.restricoes_lin),
            repr(sorted(mapa.items(), key=str)))


def _iguais(a: tuple, b: tuple) -> bool:
    return all(np.array_equal(x, y) if isinstance(x, np.ndarray) else x == y for x, y in zip(a, b))


def _contar(monkeypatch) -> list:
    """Conta as montagens completas (montar_mastan) feitas pela malha reaproveitada."""
    feitas = []
    orig = MS.montar_mastan

    def conta(*a, **k):
        feitas.append(a[1])
        return orig(*a, **k)
    monkeypatch.setattr(MS, "montar_mastan", conta)
    return feitas


@pytest.mark.parametrize("nome", MODELOS)
def test_malha_do_molde_igual_a_montagem_completa(nome, tmp_path):
    m = MODELOS[nome]()
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    assert len(p.combos) >= 3
    for c in p.combos:
        assert _iguais(_dados(*p.malha(c)), _dados(*montar_mastan(m, c))), c
    assert p._moldes


def test_uma_montagem_por_assinatura(tmp_path, monkeypatch):
    """Andaime (todas as combinações com os mesmos pontos de carga): uma montagem só. Pórtico misto: K1, K4 e K6
    juntos; o trecho parcial (K2, K5) e a pontual (K3) cortam as barras em outros pontos."""
    feitas = _contar(monkeypatch)
    p = Projeto(tmp_path / "a.$2k", tmp_path / "t", MG.andaime_solto(3, 1, 2, 5))
    for c in p.combos:
        p.malha(c)
    assert feitas == ["C1"]
    feitas.clear()
    p = Projeto(tmp_path / "b.$2k", tmp_path / "t", MG.portico_misto())
    for c in p.combos:
        p.malha(c)
    assert feitas == ["K1", "K2", "K3", "K5"]


def test_casca_com_molde(tmp_path, monkeypatch):
    """Malha com cascas (r53): uma montagem completa por assinatura (cortes das barras); as outras combinações saem
    do molde com as cargas das cascas (nucleo/sap/malha_leve_casca) — tudo igual ao de montar_mastan. Até a r52
    era montagem completa a cada combinação. (Regressão: a chave rápida das cargas leves, sem as das cascas, não
    pode levar ao molde.)"""
    feitas = _contar(monkeypatch)
    m = MG.portico_misto(casca=True)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    for c in p.combos:
        assert _iguais(_dados(*p.malha(c)), _dados(*montar_mastan(m, c))), c
    assert feitas == ["K1", "K2", "K3", "K5"] and len(p._moldes) == 4 and len(p.combos) == 6


def test_resultados_iguais_com_e_sem_molde(tmp_path):
    """1ª e 2ª ordem do solver interno: mesmos deslocamentos, reações e esforços (iguais, não só perto)."""
    m = MG.andaime_solto(3, 1, 2, 3)
    a = Projeto(tmp_path / "a.$2k", tmp_path / "t", m)
    b = Projeto(tmp_path / "b.$2k", tmp_path / "t", m)
    for an in ("1a", "2a"):
        ra = a.rodar_varias(a.combos, an, "interno")
        for c, r in zip(a.combos, ra):
            b._malhas.clear()                           # b: montagem completa em toda combinação
            rb = b.rodar(c, an, "interno")
            for x, y in ((r.final.desloc, rb.final.desloc), (r.final.reacoes, rb.final.reacoes),
                         (r.final.esforcos, rb.final.esforcos)):
                assert np.array_equal(x, y), (an, c)


def test_moldes_saem_ao_editar_ou_trocar_o_modelo(tmp_path, monkeypatch):
    feitas = _contar(monkeypatch)
    m = MG.andaime_grande(2, 1, 2, 3)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    p.malha("C1")
    m.juntas[max(m.juntas)] = m.juntas[max(m.juntas)] + np.array([0.0, 0.0, 300.0])   # edição
    p.atualizar()
    velhos = [mo for _, _, mo in p._moldes]             # r28: conferidos na próxima malha (a estrutura mudou: saem)
    assert _iguais(_dados(*p.malha("C2")), _dados(*montar_mastan(m, "C2")))
    assert not any(mo is v for _, _, mo in p._moldes for v in velhos)
    p._malhas.clear()                                   # quem edita e só esvazia as malhas: moldes também saem
    assert _iguais(_dados(*p.malha("C3")), _dados(*montar_mastan(m, "C3")))
    assert feitas == ["C1", "C2", "C3"]
    p.sap = MG.andaime_grande(2, 1, 3, 3)               # outro objeto de modelo (interface relê a origem)
    assert _iguais(_dados(*p.malha("C1")), _dados(*montar_mastan(p.sap, "C1")))
    assert feitas[-1] == "C1"


def test_malha_da_combinacao_independente_do_molde(tmp_path):
    """Mexer na malha de uma combinação (iterações de cabos, atrito) não muda o molde nem as outras."""
    m = MG.andaime_solto(3, 1, 2, 3)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    mod, _ = p.malha("C2")
    ref = _dados(*montar_mastan(m, "C3"))
    for n in mod.nos:
        n.carga = (1e9,) * 6
    for b in mod.barras:
        b.carga_unif, b.lig_i.kz = (1e9,) * 3, 0.0
    mod.secoes[0].A = -1.0
    assert _iguais(_dados(*p.malha("C3")), ref)


def test_assinatura_pelos_pontos_de_carga():
    cg = {"barra": {1: [(None, [(0.0, 10.0, 1.0, 1.0)]), (None, [(2.0, 5.0, 1.0, 3.0)])]},
          "pontuais": {1: [(5.0, None)], 2: [(1.0, None)]}}
    assert MC.assinatura(cg) == {1: frozenset({0.0, 10.0, 2.0, 5.0, ("P", 5.0)}), 2: frozenset({("P", 1.0)})}
    outra = {"barra": {1: [(None, [(0.0, 10.0, 7.0, 7.0)]), (None, [(2.0, 5.0, 9.0, 9.0)])]},
             "pontuais": {1: [(5.0, None)], 2: [(1.0, None)]}}
    assert MC.assinatura(outra) == MC.assinatura(cg)    # valores não entram, só os pontos


def test_girar_carga_igual_a_conta_de_antes():
    """abracadeira_giro._orientar: a carga girada pelo registro (eixos guardados) é a de antes."""
    rng = np.random.default_rng(3)
    for _ in range(20):
        xi, xj = rng.normal(size=3) * 1000, rng.normal(size=3) * 1000
        b0, b1, w = rng.uniform(-3, 3), rng.uniform(-3, 3), rng.normal(size=3)
        q = eixos_locais(xi, xj, b0).T @ w
        antes = tuple(float(v) for v in eixos_locais(xi, xj, b1) @ q)
        assert AG.girar_carga(eixos_locais(xi, xj, b0), eixos_locais(xi, xj, b1), tuple(w)) == antes


def test_orientar_registra_os_eixos():
    mod = Modelo(nos=[No(1, 0.0, 0.0, 0.0), No(2, 1000.0, 200.0, 50.0)],
                 barras=[Barra(1, 1, 2, 1, 1, beta=0.3, carga_unif=(1.0, -2.0, 0.5))])
    reg = []
    AG._orientar(mod, mod.barras[0], np.array([0.0, 0.0, 1.0]), reg)
    (e, Ra, Rd), = reg
    xi, xj = np.zeros(3), np.array([1000.0, 200.0, 50.0])
    assert e == 1 and np.array_equal(Ra, eixos_locais(xi, xj, 0.3)) and np.array_equal(Rd, eixos_locais(xi, xj, mod.barras[0].beta))
    assert mod.barras[0].carga_unif == AG.girar_carga(Ra, Rd, (1.0, -2.0, 0.5))


def test_copia_rasa_igual_ao_copy_copy():
    import copy
    b = Barra(3, 1, 2, 1, 1, beta=0.2, carga_unif=(1.0, 2.0, 3.0))
    mod = Modelo(nos=[No(1, 0.0, 0.0, 0.0), No(2, 1.0, 0.0, 0.0)], barras=[b])
    c = mod.copia()
    assert vars(c.barras[0]) == vars(copy.copy(b)) and type(c.barras[0]) is Barra
    assert c.barras[0] is not b and c.barras[0].lig_i is not b.lig_i and c.nos[0] is not mod.nos[0]
    c.barras[0].carga_unif = (0.0, 0.0, 0.0)
    assert b.carga_unif == (1.0, 2.0, 3.0)
