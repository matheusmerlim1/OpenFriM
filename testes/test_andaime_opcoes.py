"""Opções a mais do Andaime (Retângulo) de 17/dez: pontas das longarinas/travessas além do montante, montantes acima
do último nível, diagonais também nas linhas internas, feixes (nº de tubos) das longarinas/travessas do topo e dos
demais níveis, travessa do topo por baixo da longarina (deck) — com os padrões o andaime continua igual."""
import numpy as np
import pytest

from nucleo import andaime as A
from nucleo import esboco as S
from nucleo import trelica3d as T3
from nucleo.modelador import escrever_s2k, novo_modelo
from nucleo.conversor_sap import ler_sap

CANTOS = [(0, 0, 0), (3000, 0, 0), (3000, 1500, 0), (0, 1500, 0)]


def _contar(segs, papel):
    return sum(1 for *_, p in segs if p == papel)


def test_padrao_igual_ao_de_antes():
    novo = A.grade(CANTOS, 4000, 2000, 1500, 1500)
    assert len(novo) == len(A.grade(CANTOS, 4000, 2000, 1500, 1500, ponta=0.0, mont_topo=0.0))
    assert max(np.asarray(b)[2] for _, b, p in novo if p == "montante") == pytest.approx(4000)


def test_pontas_e_montantes_acima():
    segs = A.grade(CANTOS, 4000, 2000, 1500, 1500, ponta=120.0, mont_topo=800.0)
    xs = [q[0] for a, b, p in segs if p == "longarina" for q in (a, b)]
    assert min(xs) == pytest.approx(-120) and max(xs) == pytest.approx(3120)
    ys = [q[1] for a, b, p in segs if p == "travessa" for q in (a, b)]
    assert min(ys) == pytest.approx(-120) and max(ys) == pytest.approx(1620)
    assert max(q[2] for a, b, p in segs if p == "montante" for q in (a, b)) == pytest.approx(4800)
    assert len(A.pes(segs)) == 3 * 2                          # os pés não mudam
    with pytest.raises(ValueError):
        A.grade(CANTOS, 4000, 2000, 1500, 1500, ponta=-1.0)


@pytest.mark.parametrize("faces, esperado", [("todas", 2 * 2 + 2 * 1), ("grade", 2 * 2 + 3 * 1),
                                             ("linhas_pontas", 3 * 1), ("linhas_longas", 2 * 2)])
def test_diagonais_nas_linhas_internas(faces, esperado):
    """Grade 2 × 1 vãos, 1 nível: externas = 6 painéis; "grade" = todas as linhas (2 longas × 2 vãos + 3 curtas)."""
    segs = A.grade(CANTOS, 2000, 2000, 1500, 1500, diagonais="zigue", faces=faces)
    assert _contar(segs, "diagonal") == esperado


def _andaime(**par):
    m = novo_modelo()
    e = S.esboco_do_modelo(m)
    ids = [S.nova_linha(e, CANTOS[k], CANTOS[(k + 1) % 4])["id"] for k in range(4)]
    return m, T3.nova(m, "andaime", ids, altura=1800, nivel=900, vao_c=1500, vao_l=1500, **par)


def _secoes(m, t, papel_dir):
    """{z arredondado: {seções}} das barras horizontais da feature numa direção (0 = X, 1 = Y)."""
    out: dict = {}
    for f in t["barras"]:
        b = m.barras[f]
        if str(b["secao"]).startswith("ABRAC"):
            continue
        a, c = (np.asarray(m.juntas[b[q]], float) for q in "ij")
        d = np.abs(c - a) / np.linalg.norm(c - a)
        if d[papel_dir] > 0.99:
            out.setdefault(round((a[2] + c[2]) / 2), set()).add(b["secao"])
    return out


def test_feixes_do_topo_e_dos_demais_niveis():
    m, t = _andaime(n_long=2, n_trav=1, n_long_topo=4, n_trav_topo=3)
    lon, tra = _secoes(m, t, 0), _secoes(m, t, 1)
    ztop = max(lon)
    assert any("x4" in s for s in lon[ztop]) and all("x2" in s for z, ss in lon.items() if z < ztop - 100 for s in ss)
    zt = max(tra)
    assert all("x3" in s for s in tra[zt]) and all(" x" not in s for z, ss in tra.items() if z < zt - 100 for s in ss)


def test_travessa_do_topo_por_baixo_da_longarina():
    m, t = _andaime(trav_topo="baixo")
    lon, tra = _secoes(m, t, 0), _secoes(m, t, 1)
    assert max(tra) < max(lon)                                 # no topo a travessa fica embaixo
    assert min(tra) > min(lon)                                 # no pé continua por cima
    m2, t2 = _andaime()
    assert max(_secoes(m2, t2, 1)) > max(_secoes(m2, t2, 0))


def test_opcoes_gravadas_no_s2k(tmp_path):
    m, t = _andaime(ponta=150, mont_topo=500, faces="grade", n_trav=2, n_long_topo=3, trav_topo="baixo")
    arq = tmp_path / "a.$2k"
    escrever_s2k(m, arq)
    t2 = S.esboco_do_modelo(ler_sap(arq))["trelicas"][0]
    assert (t2["ponta"], t2["mont_topo"], t2["faces"], t2["n_trav"], t2["n_long_topo"], t2["trav_topo"]) == \
        (150, 500, "grade", 2, 3, "baixo")
