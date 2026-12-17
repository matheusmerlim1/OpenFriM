"""Malha leve das combinações (17/dez, rodada 2 de tempo — nucleo.sap.malha_leve e nucleo.sap.nodais): as cargas de
cada combinação em arrays, sem copiar o Modelo, e a 1ª ordem do solver interno direto nesses arrays. Tudo tem de
sair IGUAL, bit a bit, ao caminho de antes (cópia do molde + cargas objeto a objeto, guardado aqui como referência),
e o caminho rápido não pode copiar a malha nem refazer o hash da estrutura a cada combinação."""
import numpy as np
import pytest

from nucleo import solver_lote as SL, solver_rapido as SR
from nucleo.abracadeira_giro import girar_carga
from nucleo.modelo import Modelo
from nucleo.projeto import Projeto
from nucleo.sap import mastan_cargas as MC
from nucleo.sap.malha_leve import MalhaLeve
from nucleo.sap.modelo_sap import expandir
from nucleo.sap.nodais import Nodais
from testes import modelos_grandes as MG

MODELOS = {"solto": lambda: MG.andaime_solto(3, 1, 2, 4), "rotulas": lambda: MG.andaime_grande(3, 1, 2, 3, rotulas=True),
           "cabos": lambda: MG.andaime_grande(3, 1, 2, 3, cabos=True), "misto": MG.portico_misto}


def com_molde_antigo(molde: dict, cg: dict, titulo: str) -> tuple:
    """com_molde de antes da malha leve (cópia do molde + aplicar_nodais/aplicar_barra/girar_carga) — referência."""
    mod = molde["modelo"].copia()
    mod.titulo = titulo
    for n in mod.nos:
        n.carga = n.recalque = (0.0,) * 6
    mapa = dict(molde["mapa"])
    perdida = MC.aplicar_nodais(mod, mapa["juntas"], molde["ligados"], cg)
    mapa["recalques"] = len(cg["recalques"])
    for f, (ids, R, cortes, nos_b) in molde["barras"].items():
        MC.aplicar_barra(mod, f, ids, R, cortes, nos_b, cg)
    giros = molde["giros"]
    antes = {fonte: mod.barras[fonte - 1].carga_unif for _, fonte, *_ in giros}
    for e, fonte, R0, R1 in giros:
        mod.barras[e - 1].carga_unif = girar_carga(R0, R1, antes[fonte])
    mapa["carga_perdida"] = perdida.tolist()
    return mod, mapa


def _cargas(mod: Modelo) -> tuple:
    return (np.array([n.carga for n in mod.nos], float), np.array([n.recalque for n in mod.nos], float),
            np.array([b.carga_unif for b in mod.barras], float), np.array([b.temperatura for b in mod.barras], float))


def _iguais(a, b) -> bool:
    """Iguais bit a bit (também o sinal do zero)."""
    return a.shape == b.shape and np.array_equal(a, b) and bool((np.signbit(a) == np.signbit(b)).all())


def _moldes(m, tmp_path):
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    for c in p.combos:
        p.mapa(c)
    return p


@pytest.mark.parametrize("nome", MODELOS)
def test_cargas_da_malha_leve_iguais_as_de_antes(nome, tmp_path):
    m = MODELOS[nome]()
    p = _moldes(m, tmp_path)
    usou = 0
    for c in p.combos:
        cg = MC.cargas_da_combinacao(m, expandir(m, c))
        ass = MC.assinatura(cg)
        for a, _, molde in p._moldes:
            if a != ass:
                continue
            usou += 1
            ref, mapa_ref = com_molde_antigo(molde, cg, "t")
            leve = MalhaLeve(molde, cg, dict(molde["mapa"]), "t")
            F, P, w, T = _cargas(ref)
            assert _iguais(leve.F, F) and _iguais(leve.pres, P) and _iguais(leve.w, w) and _iguais(leve.temp, T), c
            assert leve.mapa == mapa_ref
            r1, r2 = SR.resolver_1a(ref), leve.resolver_1a()
            for k in ("desloc", "reacoes", "esforcos"):
                assert _iguais(getattr(r1, k), getattr(r2, k)), (c, k)
            assert all(_iguais(x, y) for x, y in zip(_cargas(leve.modelo()), (F, P, w, T)))
    assert usou >= 1


def test_rodar_varias_sem_copiar_a_malha_nem_refazer_o_hash(tmp_path, monkeypatch):
    """1ª ordem do interno em várias combinações: nenhuma cópia do Modelo e um hash da estrutura por molde."""
    m = MG.andaime_grande(3, 1, 2, 6)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    ref = Projeto(tmp_path / "r.$2k", tmp_path / "t", m)
    copias, chaves = [], []
    orig_copia, orig_chave = Modelo.copia, SL.chave
    monkeypatch.setattr(Modelo, "copia", lambda self: copias.append(1) or orig_copia(self))
    monkeypatch.setattr(SL, "chave", lambda *a: chaves.append(1) or orig_chave(*a))
    rods = p.rodar_varias(p.combos, "1a", "interno")
    assert len(p._moldes) == 1 and copias == []                      # nem a do molde: a 1ª malha vira o molde
    assert len(chaves) <= 2 * len(p._moldes)                         # montagem do molde + chave da malha leve
    assert all(isinstance(e[0], MalhaLeve) for e in p._malhas.values())
    for c, r in zip(p.combos, rods):
        ref._malhas.clear()                                          # referência: montagem completa
        rr = ref.rodar(c, "1a", "interno")
        for k in ("desloc", "reacoes", "esforcos"):
            assert _iguais(getattr(r.final, k), getattr(rr.final, k)), (c, k)


def test_mapa_e_geometria_sem_montar_o_modelo(tmp_path, monkeypatch):
    m = MG.andaime_solto(3, 1, 2, 4)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    p.rodar_varias(p.combos, "1a", "interno")
    c = p.combos[-1]
    copias = []
    orig = Modelo.copia
    monkeypatch.setattr(Modelo, "copia", lambda self: copias.append(1) or orig(self))
    mapa = p.mapa(c)
    g = p.geometria(c)
    p.esforcos(p.rodadas[(c, "1a")])
    p.reacoes(p.rodadas[(c, "1a")])
    assert copias == []
    mod, mapa2 = p.malha(c)                                          # pedido explícito: monta (uma vez)
    assert mapa2 is mapa and len(copias) == 1 and p.malha(c)[0] is mod
    assert len(g["pontos"]) == len(mod.nos) and np.array_equal(g["elementos"], [[b.ni - 1, b.nj - 1] for b in mod.barras])


@pytest.mark.parametrize("analise", ["2a", "flamb"])
def test_outra_analise_monta_o_modelo(analise, tmp_path):
    m = MG.andaime_solto(3, 1, 2, 3)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    ref = Projeto(tmp_path / "r.$2k", tmp_path / "t", m)
    p.rodar_varias(p.combos, "1a", "interno")
    c = p.combos[-1]
    a = p.rodar(c, analise, "interno").final
    ref._malhas.clear()
    b = ref.rodar(c, analise, "interno").final
    assert np.array_equal(a.desloc, b.desloc)


def test_cabos_na_malha_leve(tmp_path):
    """Cabos (só tração): a iteração começa na malha leve; cabo frouxo monta o Modelo. Igual ao caminho completo."""
    m = MG.andaime_grande(3, 1, 2, 4, cabos=True)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    ref = Projeto(tmp_path / "r.$2k", tmp_path / "t", m)
    for c, r in zip(p.combos, p.rodar_varias(p.combos, "1a", "interno")):
        ref._malhas.clear()
        rr = ref.rodar(c, "1a", "interno")
        assert np.array_equal(r.final.esforcos, rr.final.esforcos) and r.avisos == rr.avisos, c


def _nodais_antigo(entradas):
    d = {}
    for j, fc, F in entradas:
        d[j] = d.get(j, np.zeros(6)) + fc * np.asarray(F, float)
    return d


def test_nodais_igual_ao_dict_de_antes():
    rng = np.random.default_rng(5)
    casos = [(rng.integers(1, 60, 300), rng.normal(size=(300, 6)) * 10 ** rng.uniform(-3, 3, (300, 1)), fc)
             for fc in (1.2, -0.7, 1.0)]
    nd = Nodais()
    for J, V, fc in casos:
        nd.somar(J, fc * V)
    ref = _nodais_antigo([(int(j), fc, v) for J, V, fc in casos for j, v in zip(J, V)])
    assert list(nd) == list(ref) and len(nd) == len(ref)
    for j in ref:
        assert _iguais(nd[j], ref[j]) and j in nd
    nd[7] = nd.get(7, np.zeros(6)) + 1.0                             # quem soma depois (áreas, acessórios)
    nd[999] = nd.get(999, np.zeros(6)) + 2.0
    assert nd[999][0] == 2.0 and list(nd)[-1] == 999
    texto = Nodais()                                                  # junta que não é inteira: caminho do dict
    texto.somar(np.array(["a", "b", "a"]), np.ones((3, 6)))
    assert texto["a"][0] == 2.0 and list(texto) == ["a", "b"]


def test_chave_rapida_sem_listas_por_barra(tmp_path, monkeypatch):
    """Combinação com os mesmos casos de carga em barra de uma já feita: usa o molde dela sem a assinatura (nem as
    listas por barra); resultado igual ao da montagem completa."""
    m = MG.andaime_solto(3, 1, 2, 6)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    ref = Projeto(tmp_path / "r.$2k", tmp_path / "t", m)
    n_ass = []
    orig = MC.assinatura
    monkeypatch.setattr(MC, "assinatura", lambda cg: n_ass.append(1) or orig(cg))
    rods = p.rodar_varias(p.combos, "1a", "interno")
    chaves = {MC.chave_rapida(m, expandir(m, c), None) for c in p.combos}
    assert None not in chaves and len(n_ass) == len(chaves) < len(p.combos)
    for c, r in zip(p.combos, rods):
        ref._malhas.clear()
        rr = ref.rodar(c, "1a", "interno")
        assert _iguais(r.final.esforcos, rr.final.esforcos) and _iguais(r.final.desloc, rr.final.desloc), c


def test_area_de_carga_fica_no_caminho_completo(tmp_path):
    m = MG.portico_misto()
    assert any(MC.chave_rapida(m, expandir(m, c), None) is None for c in m.combos)
