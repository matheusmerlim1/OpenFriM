"""OpenSees em lote (17/dez, rodada 2 de tempo — nucleo/opensees_lote): combinações de 1ª ordem com a mesma malha num
processo só. Resultado, avisos e erros iguais aos de um processo por combinação; menos processos."""
import numpy as np
import pytest

from nucleo import opensees as O, opensees_lote as OL
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG

sem_opensees = pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")


def _projetos(tmp_path, m):
    return Projeto(tmp_path / "a.$2k", tmp_path / "ta", m), Projeto(tmp_path / "b.$2k", tmp_path / "tb", m)


def test_padrao_dos_arrays_igual_ao_do_script(tmp_path):
    """O padrão de cargas gerado dos arrays da malha leve é, linha a linha, o de opensees.tcl (Modelo completo)."""
    for m in (MG.andaime_grande(3, 1, 2, 4, cabos=True), MG.andaime_solto(3, 1, 2, 4)):
        p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
        for c in p.combos:
            leve, _ = p._entrada(c)
            _, pad, _ = OL.partes(O.tcl(leve.modelo(), "1a", tmp_path / "x.out"))
            assert OL.leve_padrao(leve) == pad, c


@sem_opensees
@pytest.mark.parametrize("modelo", ["cabos", "cintas"])
def test_lote_igual_a_um_processo_por_combinacao(modelo, tmp_path, monkeypatch):
    m = MG.andaime_grande(3, 1, 2, 4, cabos=True) if modelo == "cabos" else MG.andaime_solto(3, 1, 2, 4)
    a, b = _projetos(tmp_path, m)
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")                 # 1 trabalhador: 1 processo por grupo
    grupos = []
    orig = OL.rodar_grupo
    monkeypatch.setattr(OL, "rodar_grupo", lambda g, *x, **k: grupos.append(len(g)) or orig(g, *x, **k))
    ra = a.rodar_varias(a.combos, "1a", "opensees")
    assert grupos == [len(a.combos)] and len(a.combos) > 1          # um processo para todas
    for c, r in zip(a.combos, ra):
        assert not isinstance(r, Exception), r
        rb = b.rodar(c, "1a", "opensees")
        for k in ("desloc", "reacoes", "esforcos"):
            assert np.array_equal(getattr(r.final, k), getattr(rb.final, k)), (c, k)
        assert r.avisos == rb.avisos and len(r.passos) == len(rb.passos)
        assert a.rodadas[(c, "1a")] is r


@sem_opensees
def test_combinacao_que_o_lote_nao_rodou_vai_sozinha(tmp_path, monkeypatch):
    m = MG.andaime_grande(3, 1, 2, 3)
    a, b = _projetos(tmp_path, m)
    orig = OL.rodar_grupo
    monkeypatch.setattr(OL, "rodar_grupo", lambda g, n, *x, **k: [None] + orig(g[1:], n[1:], *x, **k))
    ra = a.rodar_varias(a.combos, "1a", "opensees")
    for c, r in zip(a.combos, ra):
        assert np.array_equal(r.final.desloc, b.rodar(c, "1a", "opensees").final.desloc), c


def test_atrito_fica_fora_do_lote(tmp_path):
    m = MG.andaime_grande(3, 1, 2, 3)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    assert all(OL._elegivel(p, c) is not None for c in p.combos)
    j = next(j for j, r in m.restricoes.items() if any(r))
    m.atrito = {j: 0.3}
    p.atualizar()
    assert all(OL._elegivel(p, c) is None for c in p.combos)


@sem_opensees
def test_lote_em_fluxo_roda_antes_de_montar_tudo(tmp_path, monkeypatch):
    """18/dez (rodada 6): o OpenSees do 1º pedaço começa enquanto as malhas das outras combinações ainda são montadas;
    resultados iguais, bit a bit, aos de um processo por combinação."""
    import threading

    from nucleo import paralelo as PA
    m = MG.andaime_grande(3, 1, 2, 6)
    a, b = _projetos(tmp_path, m)
    monkeypatch.setattr(PA, "trabalhadores", lambda *x: 2)
    rodando = threading.Event()
    sobreposto = []
    orig_g, orig_e = OL.rodar_grupo, OL._elegivel

    def grupo(g, *x, **k):
        rodando.set()
        return orig_g(g, *x, **k)

    def eleg(proj, c):
        if c == proj.combos[-1]:                   # a última malha só é montada depois que um pedaço já rodou
            sobreposto.append(rodando.wait(30))
        return orig_e(proj, c)
    monkeypatch.setattr(OL, "rodar_grupo", grupo)
    monkeypatch.setattr(OL, "_elegivel", eleg)
    ra = a.rodar_varias(a.combos, "1a", "opensees")
    assert sobreposto == [True] and len(a.combos) >= 4
    for c, r in zip(a.combos, ra):
        assert not isinstance(r, Exception), r
        rb = b.rodar(c, "1a", "opensees")
        for k in ("desloc", "reacoes", "esforcos"):
            assert np.array_equal(getattr(r.final, k), getattr(rb.final, k)), (c, k)
