"""Resultante do padrão na árvore (rodada 8 de tempo, 23/dez): peso próprio com área e γ uma vez por seção e a
subtração em sequência por np.cumsum, cargas nos nós montadas inteiras e cortadas em 3 colunas — o mesmo número,
bit a bit, das contas de antes (copiadas aqui)."""
import numpy as np

from nucleo import modelador as M
from nucleo.memoria_calculo.calculos import _soma_em_ordem, resultantes_padrao
from testes.modelos_grandes import andaime_grande


def _antigo(m, p) -> np.ndarray:
    pad = m.padroes[p]
    F = np.zeros(3)
    if pad.peso_proprio:
        for b in m.barras.values():
            s = m.secoes[b["secao"]]
            g = m.materiais.get(s.get("Material"), {}).get("gama", 0.0)
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            F[2] -= pad.peso_proprio * float(s.get("Area", 0.0)) * L * g
    for _, v in pad.nos:
        F += np.asarray(v[:3], float)
    for c in pad.barras:
        for a, b, qa, qb in c.trechos:
            F += np.asarray(c.direcao, float) * (b - a) * (qa + qb) / 2
    for c in pad.pontos:
        F += np.asarray(c.direcao, float) * float(c.P)
    return F / 1e3


def test_peso_proprio_e_nodais_iguais_bit_a_bit():
    m = andaime_grande(nx=5, ny=2, nz=4, n_combos=2)
    rng = np.random.default_rng(5)
    for j in m.juntas:
        m.juntas[j] = m.juntas[j] + rng.normal(size=3) * 7.3
    s2 = dict(m.secoes[next(iter(m.secoes))], Area=1234.567)
    s3 = dict(s2, Material="sem_material")                   # material que não existe: γ = 0
    m.secoes["S2"], m.secoes["S3"] = s2, s3
    for k, b in enumerate(m.barras.values()):
        b["secao"] = (list(m.secoes)[0], "S2", "S3")[k % 3]
    m.padroes["DEAD"].peso_proprio = 1.37
    m.padroes["LIVE"].nos += [(1, (1e16, -1.0, 3.0, 0, 0, 0)), (2, [1.0, 1e-17, -1e16, 0.0, 0.0, 0.0])]
    for p in m.padroes:
        assert resultantes_padrao(m, p).tobytes() == _antigo(m, p).tobytes(), p
    m.materiais[s2["Material"]] = dict(m.materiais[s2["Material"]], gama=0)      # γ inteiro (0): −0,0 também
    assert resultantes_padrao(m, "DEAD").tobytes() == _antigo(m, "DEAD").tobytes()


def test_nodais_de_tamanhos_diferentes_vao_pelo_laco():
    F0 = np.array([1.0, -0.0, 2.5])
    nos = [(0, (1.0, 2.0, 3.0)), (1, np.array([4.0, 5.0, 6.0, 7.0, 8.0, 9.0])), (2, [0.1, 0.2, 0.3, 0.4])]
    esperado = F0.copy()
    for _, v in nos:
        esperado += np.asarray(v[:3], float)
    assert _soma_em_ordem(F0.copy(), nos).tobytes() == esperado.tobytes()


def test_modelo_sem_barras_com_peso_proprio():
    m = M.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 1.0
    assert resultantes_padrao(m, "DEAD").tolist() == [0.0, 0.0, 0.0]
