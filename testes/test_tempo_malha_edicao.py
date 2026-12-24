"""Rodada 28 de tempo — mudar só carga não remonta a malha: Projeto.atualizar descartava os moldes da malha
reaproveitada (nucleo/sap/mastan_cargas) a cada edição; agora eles ficam quando o modelo, fora das cargas (padrões,
combinações, casos), é o mesmo de quando foram feitos (mastan_cargas.assinatura_estrutural). Com a rigidez guardada
(solver_lote.aparar) o ciclo "muda a carga → analisa" do andaime de 9 084 barras cai de 2,67 para ~0,6 s.
Resultados bit a bit iguais aos de um projeto novo; mudou seção, nó ou ponto de carga: malha nova."""
import numpy as np
import pytest

from nucleo import modelador as M
from nucleo import solver_lote as SL
from nucleo.projeto import Projeto
from nucleo.sap import mastan as MA
from testes import modelos_grandes as MG


def _rodar(p):
    return {c: p.rodar(c, "1a", "interno").final for c in p.combos}


def _iguais(a, b):
    for c in a:
        for x, y in ((a[c].desloc, b[c].desloc), (a[c].reacoes, b[c].reacoes), (a[c].esforcos, b[c].esforcos)):
            assert np.array_equal(x, y), c


@pytest.fixture()
def contar(monkeypatch):
    n = []
    orig = MA.montar_mastan
    monkeypatch.setattr(MA, "montar_mastan", lambda *a, **k: (n.append(1), orig(*a, **k))[1])
    return n


def _do_zero(tmp_path, m):
    SL.limpar()
    return _rodar(Projeto(tmp_path / "z.$2k", tmp_path / "trab_z", m))


def test_carga_mudada_no_mesmo_ponto_usa_a_malha(tmp_path, contar):
    m = MG.andaime_grande(3, 1, 3, n_combos=3)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", m)
    _rodar(p)
    feitas = len(contar)
    assert feitas >= 1
    no = next(iter(m.juntas))
    m.padroes["LIVE"].nos.append((no, np.array([300.0, 0.0, -900.0, 0, 0, 0])))   # nó: não corta barra
    m.padroes["VX"].barras[0].trechos[0] = (0.0, m.padroes["VX"].barras[0].trechos[0][1], 0.4, 0.4)
    p.atualizar()
    depois = _rodar(p)
    assert len(contar) == feitas                                   # nenhuma malha montada de novo
    _iguais(depois, _do_zero(tmp_path, m))


@pytest.mark.parametrize("edicao", ["secao", "no", "ponto_de_carga", "apoio"])
def test_estrutura_ou_ponto_novo_monta_outra(tmp_path, contar, edicao):
    m = MG.andaime_grande(3, 1, 2, n_combos=2)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", m)
    _rodar(p)
    feitas = len(contar)
    f = next(iter(m.barras))
    if edicao == "secao":
        m.secoes["NOVA"] = M.secao_parametrica("NOVA", "I", "A36", 300.0, bf=150.0, tf=10.0, tw=6.0)
        m.barras[f]["secao"] = "NOVA"
    elif edicao == "no":
        j = max(m.juntas)
        m.juntas[j] = m.juntas[j] + np.array([0.0, 0.0, 15.0])
    elif edicao == "ponto_de_carga":                               # carga parcial: corta a barra num ponto novo
        m.padroes["LIVE"].barras.append(M.CargaBarra(f, M.DIRECOES["Z"], [(0.0, 700.0, -0.3, -0.3)]))
    else:
        m.restricoes[next(iter(m.restricoes))] = (True,) * 6
    p.atualizar()
    depois = _rodar(p)
    assert len(contar) > feitas
    _iguais(depois, _do_zero(tmp_path, m))


def test_malhas_esvaziadas_sem_atualizar_descartam_os_moldes(tmp_path, contar):
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", MG.portico())
    _rodar(p)
    feitas = len(contar)
    p._malhas.clear()                                              # como antes da r28: sem atualizar, sem conferir
    _rodar(p)
    assert len(contar) > feitas


def _escalar(m, f=1.3):
    """Todas as cargas × f, nos mesmos pontos (nós, trechos, distâncias, áreas)."""
    for pd in m.padroes.values():
        pd.peso_proprio *= f
        pd.nos[:] = [(j, np.asarray(F) * f) for j, F in pd.nos]
        for cb in pd.barras:
            cb.trechos = [(a, b, qa * f, qb * f) for a, b, qa, qb in cb.trechos]
        for cp in pd.pontos:
            cp.P *= f
        pd.recalques[:] = [(j, np.asarray(U) * f) for j, U in pd.recalques]
        pd.deformacoes[:] = [(b, e * f) for b, e in pd.deformacoes]
        for ca in pd.areas:
            ca.q *= f


MODELOS = {"cabos": lambda: MG.andaime_grande(3, 1, 2, 3, cabos=True),
           "rotulas": lambda: MG.andaime_grande(3, 1, 2, 3, rotulas=True),
           "solto": lambda: MG.andaime_solto(2, 1, 2, n_combos=3),
           "misto": lambda: MG.portico_misto(),
           "casca": lambda: MG.portico_misto(casca=True),
           "malhas": lambda: MG.andaime_malhas(3)}


@pytest.mark.parametrize("nome", MODELOS)
def test_todas_as_cargas_mudadas_igual_ao_projeto_novo(tmp_path, nome):
    """Cada tipo de malha (cabos, rótulas, abraçadeiras que giram, feixes, cintas, carga parcial/pontual, recalque,
    deformação imposta, link, área de carga, casca, uma malha por combinação): mudar o valor de TODAS as cargas e
    analisar de novo dá bit a bit o mesmo que um projeto novo."""
    m = MODELOS[nome]()
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", m)
    _rodar(p)
    _escalar(m)
    p.atualizar()
    depois = _rodar(p)
    _iguais(depois, _do_zero(tmp_path, m))


@pytest.mark.parametrize("nome", ["rotulas", "solto", "misto"])
@pytest.mark.parametrize("analise", ["1a", "2a", "flamb"])
def test_lote_e_outras_analises_iguais_ao_projeto_novo(tmp_path, nome, analise):
    """Pelo rodar_varias (superposição dos padrões na 1ª ordem, paralelo), 2ª ordem e flambagem."""
    def varias(p):
        return {c: r for c, r in zip(p.combos, p.rodar_varias(list(p.combos), analise, "interno"))}
    m = MODELOS[nome]()
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", m)
    varias(p)
    _escalar(m, 0.7)
    p.atualizar()
    novo = varias(p)
    SL.limpar()
    zero = varias(Projeto(tmp_path / "z.$2k", tmp_path / "trab_z", m))
    for c in novo:
        a, b = novo[c], zero[c]
        if analise == "flamb":
            assert [x for x, _ in a.modos] == [x for x, _ in b.modos], c
            assert all(np.array_equal(x, y) for (_, x), (_, y) in zip(a.modos, b.modos)), c
        else:
            _iguais({c: a.final}, {c: b.final})
