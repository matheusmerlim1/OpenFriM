"""Tabela de esforços em lote (17/dez, rodada 2 de tempo — nucleo.saida_sap.esforcos_colunas): as mesmas linhas, com
os mesmos números bit a bit, da versão elemento a elemento de antes (guardada aqui como referência) — também com
abraçadeiras que giram (ângulo por elemento) e estações repetidas."""
import numpy as np
import pytest

from nucleo import saida_sap as SS
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG


def tabela_antiga(msap, mapa, res, caso):
    lin = []
    for f in sorted(msap.barras):
        info = mapa["barras"][f]
        est = info["estacoes"]
        ths = SS.theta_elementos(info)
        for k, e in enumerate(info["elementos"]):
            F = np.array(res.esforcos[e - 1], float)
            th = ths[k]
            c, sn = np.cos(th), np.sin(th)
            if th:
                for a, b in ((1, 2), (4, 5), (7, 8), (10, 11)):
                    F[a], F[b] = c * F[a] - sn * F[b], sn * F[a] + c * F[b]
            for x, P, V2, V3, T, M2, M3 in ((est[k], -F[0], -F[1], -F[2], -F[3], F[4], -F[5]),
                                            (est[k + 1], F[6], F[7], F[8], F[9], -F[10], F[11])):
                if lin and lin[-1]["Frame"] == f and abs(lin[-1]["Station"] - x) < 1e-6 and \
                        not any(abs(x - y) < 1e-6 for y in info.get("saltos") or ()):    # 2 lados da força (23/dez)
                    continue
                lin.append(dict(Frame=f, Station=x, OutputCase=caso, P=P / 1e3, V2=V2 / 1e3, V3=V3 / 1e3,
                                T=T / 1e6, M2=M2 / 1e6, M3=M3 / 1e6))
    return lin


def _bits(v):
    return np.float64(v).tobytes()


@pytest.mark.parametrize("modelo", ["solto", "misto", "rotulas"])
def test_tabela_igual_a_de_antes(modelo, tmp_path, monkeypatch):
    monkeypatch.setattr(SS, "MEIO", False)          # só as pontas dos elementos (as estações de saída: erros-14)
    SS.limpar()
    m = {"solto": lambda: MG.andaime_solto(3, 1, 2, 3), "misto": MG.portico_misto,
         "rotulas": lambda: MG.andaime_grande(3, 1, 2, 3, rotulas=True)}[modelo]()
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", m)
    for c, rod in zip(p.combos, p.rodar_varias(p.combos, "1a", "interno")):
        mapa = p.mapa(c)
        novo, ref = SS.tabela_esforcos(p.sap, mapa, rod.final, c), tabela_antiga(p.sap, mapa, rod.final, c)
        assert len(novo) == len(ref)
        for a, b in zip(novo, ref):
            assert a.keys() == b.keys() and a["Frame"] == b["Frame"] and a["OutputCase"] == b["OutputCase"]
            assert all(_bits(a[k]) == _bits(b[k]) for k in ("Station",) + SS.COLS), (a, b)
            assert all(type(a[k]) is type(b[k]) for k in a), (a, b)       # np.float64 como antes


def test_estrutura_guardada_por_malha(tmp_path, monkeypatch):
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", MG.andaime_grande(3, 1, 2, 4))
    rods = p.rodar_varias(p.combos, "1a", "interno")
    feitas = []
    orig = SS.theta_elementos
    monkeypatch.setattr(SS, "theta_elementos", lambda info: feitas.append(1) or orig(info))
    SS._ESTR.clear()
    for r in rods:
        SS.tabela_esforcos(p.sap, p.mapa(r.combo), r.final, r.combo)
    assert len(feitas) == len(p.sap.barras)                          # uma vez por barra, não por combinação


def test_estacoes_de_muitas_malhas_ficam_guardadas(tmp_path, monkeypatch):
    """Rodada 14: 8 malhas (cortes diferentes por combinação) — antes eram guardadas 4, FIFO, e cada passada pelas
    combinações refazia todas. Agora LRU em MB: a 2ª passada não refaz nenhuma, com os mesmos números bit a bit."""
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", MG.andaime_malhas(8))
    rods = p.rodar_varias(p.combos, "1a", "interno")
    assert len({id(p.mapa(r.combo)["barras"]) for r in rods}) == 8
    SS._ESTR.clear()
    primeira = [SS.esforcos_colunas(p.sap, p.mapa(r.combo), r.final)[1] for r in rods]
    feitas = []
    orig = SS.theta_elementos
    monkeypatch.setattr(SS, "theta_elementos", lambda info: feitas.append(1) or orig(info))
    segunda = [SS.esforcos_colunas(p.sap, p.mapa(r.combo), r.final)[1] for r in rods]
    assert not feitas and len(SS._ESTR) == 8
    assert all(a[k].tobytes() == b[k].tobytes() for a, b in zip(primeira, segunda) for k in SS.COLS)
    monkeypatch.setattr(SS, "MAX_MB_ESTR", 0)                        # sem espaço: fica só a última montada
    SS._ESTR.pop(id(p.mapa(rods[1].combo)["barras"]))
    SS.esforcos_colunas(p.sap, p.mapa(rods[1].combo), rods[1].final)
    assert next(iter(SS._ESTR.values()))[0] is p.mapa(rods[1].combo)["barras"]
    assert len(SS._ESTR) == 1
    p.atualizar()                                                    # malhas velhas não ficam presas
    assert not SS._ESTR
