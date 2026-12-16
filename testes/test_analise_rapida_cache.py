"""Análise rápida, 2ª rodada (16/dez): o que era por combinação mas só depende do modelo fica guardado (tubos soltos
das abraçadeiras que giram, eixos das barras na verificação das abraçadeiras, tabela de esforços de cada rodada),
flechas e deslocamentos vetorizados, cópia da malha objeto a objeto nas iterações de cabos/cintas/atrito. Cada
mudança confere com a conta de antes (cópia aqui da implementação antiga) — resultados iguais."""
import copy

import numpy as np
import pytest

from nucleo import abracadeira_giro as AG
from nucleo import abracadeiras as AB
from nucleo import cabos as CB
from nucleo import tubos_soltos as TS
from nucleo.memoria_calculo.calculos import flechas
from nucleo.modelo import Modelo
from nucleo.projeto import Projeto
from nucleo.sap.constantes import cruz
from nucleo.saida_sap import mastan_para_sap6, tabela_esforcos
from nucleo.solver import eixos_locais
from testes import modelos_grandes as MG


# ---- implementações de antes (referência) ----------------------------------------------------------------------
def _tubos_soltos_antes(m, usadas):
    fs = [f for f, b in m.barras.items() if f not in usadas and AB.eh_tubo(m, f)
          and str(m.secoes.get(b["secao"], {}).get("Shape", "")) == "Pipe"]
    pai = {f: f for f in fs}

    def raiz(f):
        while pai[f] != f:
            pai[f] = pai[pai[f]]
            f = pai[f]
        return f

    def direcao(f):
        a, b = (np.asarray(m.juntas[m.barras[f][k]], float) for k in ("i", "j"))
        return a, (b - a) / np.linalg.norm(b - a)
    por_no = {}
    for f in fs:
        for q in ("i", "j"):
            por_no.setdefault(m.barras[f][q], []).append(f)
    for lst in por_no.values():
        for x in range(len(lst)):
            for y in range(x + 1, len(lst)):
                if np.linalg.norm(np.cross(direcao(lst[x])[1], direcao(lst[y])[1])) < 1e-3:
                    pai[raiz(lst[x])] = raiz(lst[y])
    grupos = {}
    for f in fs:
        grupos.setdefault(raiz(f), []).append(f)
    out = []
    for g in grupos.values():
        a0, u = direcao(g[0])
        s_ = [float((np.asarray(m.juntas[m.barras[f][k]], float) - a0) @ u) for f in g for k in ("i", "j")]
        uz = abs(float(u[2]))
        out.append(((a0 + min(s_) * u, a0 + max(s_) * u,
                     "montante" if uz > 0.99 else "travessa" if uz < 0.01 else "diagonal"), g))
    return out


def _flechas_antes(proj, rod, passo=-1):
    g = proj.geometria(rod.combo)
    D = np.array([mastan_para_sap6(v) for v in rod.passos[passo].desloc])[:, :3]
    P = np.asarray(g["pontos"], float)
    m = proj.sap
    out = {}
    for f, b in m.barras.items():
        els = [e for e in range(len(g["barra"])) if int(g["barra"][e]) == f]
        if not els:
            continue
        nos = sorted({int(n) for e in els for n in g["elementos"][e]})
        pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
        L = float(np.linalg.norm(pj - pi))
        if L < 1e-6:
            continue
        u = (pj - pi) / L
        ini = min(nos, key=lambda n: np.linalg.norm(P[n] - P[nos[0]]))
        t_de = {n: float(np.clip((P[n] - P[ini]) @ u / L, 0, 1)) for n in nos}
        ni, nj = min(nos, key=lambda n: t_de[n]), max(nos, key=lambda n: t_de[n])
        melhor = (0.0, L, 0.0)
        for n in nos:
            t = t_de[n]
            rel = D[n] - ((1 - t) * D[ni] + t * D[nj])
            rel = rel - (rel @ u) * u
            d = float(np.linalg.norm(rel))
            if d > melhor[0]:
                melhor = (d, L, t * L)
        out[f] = melhor
    return out


def _iguais_tubos(a, b):
    assert len(a) == len(b)
    for ((a1, b1, p1), g1), ((a2, b2, p2), g2) in zip(a, b):
        assert g1 == g2 and p1 == p2
        assert np.allclose(a1, a2, rtol=0, atol=1e-9) and np.allclose(b1, b2, rtol=0, atol=1e-9)


@pytest.fixture
def solto():
    TS.limpar()
    return MG.andaime_solto(3, 1, 2, 3)


# ---- tubos soltos -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome", ["grade", "solto"])
def test_tubos_soltos_iguais_aos_de_antes(nome):
    TS.limpar()
    m = MG.andaime_grande(3, 2, 2, 1) if nome == "grade" else MG.andaime_solto(3, 1, 2, 1)
    _iguais_tubos(AB._tubos_soltos(m, set()), _tubos_soltos_antes(m, set()))
    usadas = set(list(m.barras)[:7])
    _iguais_tubos(AB._tubos_soltos(m, usadas), _tubos_soltos_antes(m, usadas))


def test_tubos_soltos_uma_busca_por_modelo_e_refeita_ao_editar(solto, monkeypatch):
    """preparar (montar_mastan) roda a cada combinação: a busca é feita uma vez; editar o modelo (nó movido, seção
    trocada, barra nova) refaz a busca; mexer no resultado devolvido não estraga o guardado."""
    m = solto
    vezes = []
    buscar = TS._buscar
    monkeypatch.setattr(TS, "_buscar", lambda *a: vezes.append(1) or buscar(*a))
    g1 = AG.preparar(m)
    for _ in range(3):
        assert AG.preparar(m)["giram"] == g1["giram"]
    assert len(vezes) == 1
    r = AB._tubos_soltos(m, set())
    r[0][0][0][:] = 1e9
    r[0][1].clear()
    _iguais_tubos(AB._tubos_soltos(m, set()), _tubos_soltos_antes(m, set()))
    assert len(vezes) == 1
    n = next(iter(m.juntas))
    m.juntas[n] = m.juntas[n] + np.array([0.0, 0.0, 5.0])
    _iguais_tubos(AB._tubos_soltos(m, set()), _tubos_soltos_antes(m, set()))
    assert len(vezes) == 2
    f = next(iter(m.barras))
    m.barras[f]["cabo"] = True
    _iguais_tubos(AB._tubos_soltos(m, set()), _tubos_soltos_antes(m, set()))
    assert len(vezes) == 3


# ---- flechas, deslocamentos, eixos --------------------------------------------------------------------------------
@pytest.mark.parametrize("nome", ["solto", "rotulas"])
def test_flechas_iguais_as_de_antes(nome, tmp_path):
    TS.limpar()
    m = MG.andaime_solto(3, 1, 2, 2) if nome == "solto" else MG.andaime_grande(3, 1, 2, 2, rotulas=True)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    for c in p.combos:
        rod = p.rodar(c, "1a", "interno")
        novo, ref = flechas(p, rod), _flechas_antes(p, rod)
        assert list(novo) == list(ref) and len(ref) > 10
        for f in ref:
            assert novo[f] == pytest.approx(ref[f], rel=1e-12, abs=1e-12)
        assert np.array_equal(p.deslocamentos_sap(rod), np.array([mastan_para_sap6(v) for v in rod.final.desloc]))


def test_eixos_locais_iguais_aos_do_numpy():
    rng = np.random.default_rng(3)
    for _ in range(200):
        xi, xj, beta = rng.normal(size=3), rng.normal(size=3), float(rng.uniform(-3, 3))
        ex = (xj - xi) / np.linalg.norm(xj - xi)
        proj = np.array([0.0, 1.0, 0.0]) - ex[1] * ex
        ey = proj / np.linalg.norm(proj)
        ez = np.cross(ex, ey)
        c, s = np.cos(beta), np.sin(beta)
        ref = np.vstack([ex, c * ey + s * ez, -s * ey + c * ez])
        assert np.allclose(eixos_locais(xi, xj, beta), ref, rtol=0, atol=1e-15)
        assert np.array_equal(cruz(xi, xj), np.cross(xi, xj))         # abraçadeiras: produto vetorial sem np.cross


# ---- cópia da malha nas iterações ----------------------------------------------------------------------------------
def test_copia_da_malha_igual_ao_deepcopy_e_independente(solto):
    from nucleo.sap.mastan import montar_mastan
    mod, _ = montar_mastan(solto, "C1")
    mod.vinculos.append((1, 2, (True,) * 6))
    c, d = mod.copia(), copy.deepcopy(mod)
    assert c == d and c.nos is not mod.nos and c.vinculos is not mod.vinculos
    c.nos[0].carga = (1.0,) * 6
    c.barras[0].secao = 99
    c.barras[0].lig_i.kz = 0.0
    c.secoes[0].A = -1.0
    c.vinculos.clear()
    assert mod == d                                      # a malha base não mudou


def test_cintas_e_cabos_iguais_com_deepcopy(tmp_path, monkeypatch):
    """Iteração das cintas (só tração) e dos cabos com a cópia nova = com o deepcopy de antes, mesmas iterações."""
    TS.limpar()
    for nome, m in (("cintas", MG.andaime_solto(3, 1, 2, 2)), ("cabos", MG.andaime_grande(3, 1, 2, 2, cabos=True))):
        p = Projeto(tmp_path / f"{nome}.$2k", tmp_path / f"t{nome}", m)
        novos = {c: p.rodar(c, "1a", "interno") for c in p.combos}
        with monkeypatch.context() as mp:
            mp.setattr(Modelo, "copia", lambda self: copy.deepcopy(self))
            p.rodadas.clear()
            for c in p.combos:
                ref = p.rodar(c, "1a", "interno")
                assert np.array_equal(novos[c].final.desloc, ref.final.desloc)
                assert np.array_equal(novos[c].final.esforcos, ref.final.esforcos)
                assert novos[c].avisos == ref.avisos and any("iteração" in a for a in ref.avisos)
    assert CB.FATOR_FROUXO < 1


# ---- tabela de esforços guardada e eixos na verificação das abraçadeiras ------------------------------------------
def test_tabela_de_esforcos_guardada_na_rodada(solto, tmp_path):
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", solto)
    rod = p.rodar("C1", "1a", "interno")
    _, mapa = p.malha("C1")
    ref = tabela_esforcos(p.sap, mapa, rod.final, "C1")
    a = p.esforcos(rod)
    assert a == ref
    a[0]["P"] = 1e9                                     # quem chama mexe na cópia, não na guardada
    a.pop()
    assert p.esforcos(rod) == ref
    p._malhas.clear()                                   # malha nova (outro objeto): a tabela é refeita
    assert p.esforcos(rod) == ref and rod._esforcos[-1][0] is p.malha("C1")[1]


def test_abracadeiras_com_eixos_guardados_iguais(solto, tmp_path):
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", solto)
    rod = p.rodar("C2", "1a", "interno")
    pontas = AB._pontas(p.esforcos(rod))
    eix = AB.Eixos(solto)
    lst = AB.abracadeiras(solto)
    assert lst
    for ab in lst:
        for mom in (True, False):
            assert AB.esforcos(solto, ab, pontas, mom, eixos=eix) == AB.esforcos(solto, ab, pontas, mom)
    res = AB.verificar(p, list(p.combos))
    assert len(res["abracadeiras"]) >= len(lst) and all(np.isfinite(x["razao"]) for x in res["abracadeiras"])


def test_tabelas_da_janela_com_flechas_vetorizadas(tmp_path):
    """Interface (Tabelas, Ctrl+T): Deflection Checks do andaime de tubos soltos com as flechas de antes; aço e
    abraçadeiras usam a mesma tabela de esforços guardada na rodada."""
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    TS.limpar()
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", MG.andaime_solto(3, 1, 2, 2))
    rods = p.rodar_varias(p.combos, "1a", "interno")
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(p)
        j.cb_combo.setCurrentText(rods[0].combo)
        j._rodou(rods[0])
        j.aisc = p.verificar_aisc("1a", True, "interno")
        tabs = {t[0]: t for t in j.tabelas_resultados()}
        nome = next(n for n in tabs if n.startswith("Steel Design 10"))
        _, cols, lin = tabs[nome]
        ref = {}
        for rod in rods:
            for f, (d, L, x) in _flechas_antes(p, rod).items():
                if f not in ref or abs(d) > abs(ref[f][0]):
                    ref[f] = (d, L, x)
        assert [r[0] for r in lin] == sorted(ref)
        for r in lin:
            assert r[cols.index("Deflection (mm)")] == pytest.approx(abs(ref[r[0]][0]), rel=1e-12, abs=1e-12)
        assert all("_esforcos" in vars(r) for r in rods)            # a tabela de esforços ficou guardada
    finally:
        j.modificado = False
        j.close()


def test_liberados_rotula_rigida_e_semirrigida():
    """solver_lote._liberados com math.isfinite: rótula (k = 0) libera, rígida (inf) não, semirrígida recusa."""
    from nucleo import solver_lote as SL
    from nucleo.modelo import Barra, Ligacao
    mod = Modelo(barras=[Barra(1, 1, 2, 1, 1, lig_i=Ligacao(kz=0.0), lig_j=Ligacao(ky=0.0)), Barra(2, 2, 3, 1, 1)])
    assert SL._liberados(mod) == [(5, 10), ()]
    mod.barras[1].lig_j = Ligacao(kz=np.float64(1e6))
    with pytest.raises(NotImplementedError, match="semirrígida"):
        SL._liberados(mod)
