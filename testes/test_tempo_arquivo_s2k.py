"""Abrir e salvar .$2k/.ofm mais rápido (rodada 7 de tempo, 18/dez; modelo grande: abrir 2,1 → 1,4 s, salvar
2,3 → 1,6 s) com o MESMO resultado:
- leitor_s2k._campos (linha sem aspas: separa por espaço e pelo 1º "=") = a expressão _PAR em todas as linhas;
- leitura.modelo_de_tabelas: cargas nodais em lote = a conta de antes (cada carga num array próprio);
- exportar_rapido.linhas_cargas_nos = exportar_sap._linha de cada carga (texto igual, byte a byte)."""
import time

import numpy as np

from nucleo import leitor_s2k as L
from nucleo import modelador as M
from nucleo.edicao.exportar_rapido import linhas_cargas_nos
from nucleo.edicao.exportar_sap import _linha
from nucleo.sap.leitura import ler_sap


def _modelo():
    m = M.novo_modelo()
    m.secoes["S"] = M.secao_parametrica("S", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, 1000.0 * k, 0, 0) for k in range(40)]
    for a, b in zip(n[:-1], n[1:]):
        M.adicionar_barra(m, a, b, "S")
    M.definir_apoio(m, n[0], M.APOIOS["Engaste"])
    rng = np.random.default_rng(5)
    for nome in ("VENTO +X", "P"):
        m.padroes[nome] = M.Padrao(nome, 0.0)
        for k in range(1, 40):
            F = rng.normal(size=6) * 10.0 ** rng.integers(-3, 9)
            m.padroes[nome].nos.append((n[k], F if k % 3 else list(F)))
    m.padroes["P"].nos += [(n[2], np.array([0.0, -0.0, 1e-300, 1.2345678901234e15, 1 / 3, -7.0])),
                           (n[3], [1, 2, 3, 4, 5, 6])]
    M.definir_combinacao(m, "C", [("P", 1.0), ("VENTO +X", 0.5)])
    return m


def _linhas_antigas(m):
    J = m.nome_junta
    return [_linha(Joint=J(j), LoadPat=p.nome, CoordSys="GLOBAL",
                   **dict(zip(("F1", "F2", "F3", "M1", "M2", "M3"), map(float, F_))))
            for p in m.padroes.values() for j, F_ in p.nos]


def test_linhas_das_cargas_nodais_iguais_as_de_antes():
    m = _modelo()
    m.padroes["P"].nos.append((next(iter(m.juntas)), [1.0, 2.0, 3.0]))            # vetor curto: zip corta
    assert linhas_cargas_nos(m, m.nome_junta) == _linhas_antigas(m)


def test_leitura_por_espaco_igual_a_expressao(tmp_path, monkeypatch):
    m = _modelo()
    arq = tmp_path / "m.$2k"
    from nucleo.edicao.exportar_sap import escrever_s2k
    escrever_s2k(m, arq)
    with open(arq, "a", encoding="utf-8") as fh:                  # linhas estranhas, como as de arquivos à mão
        fh.write('\nTABLE:  "X"\n   a=1 b=2\n   =x=1 y=2\n   a-b=3 c=4\n   a= b=5\n   a==b\n   x=1=2\n'
                 '   k=v k=w\n   é=1\n   a=1\tb=2\n   1a=3\n   n="com espaço" q=1\n   v=1,5 w=abc _\n   z=2\n')
    novo = L.ler_tabelas(arq)
    monkeypatch.setattr(L, "_campos", lambda s, memo: None)      # só a expressão, como antes
    ref = L.ler_tabelas(arq)
    assert novo == ref and [list(r) for r in novo["X"]] == [list(r) for r in ref["X"]]
    assert novo["X"][2] == {"b": 3.0, "c": 4.0} and novo["X"][1] == {"x": 1.0, "y": 2.0}


def test_cargas_nodais_lidas_iguais_as_de_antes(tmp_path):
    m = _modelo()
    arq = tmp_path / "m.$2k"
    from nucleo.edicao.exportar_sap import escrever_s2k
    escrever_s2k(m, arq)
    T = L.ler_tabelas(arq)
    lido = ler_sap(arq)
    fF = fL = 1.0                                                 # N, mm
    esperado: dict = {}
    for r in T["JOINT LOADS - FORCE"]:                            # a conta de antes, carga a carga
        F = np.array([float(r.get(k, 0.0)) for k in ("F1", "F2", "F3", "M1", "M2", "M3")])
        F[:3] *= fF
        F[3:] *= fF * fL
        esperado.setdefault(r["LoadPat"], []).append(F)
    for nome, p in lido.padroes.items():
        fs = [F for _, F in p.nos]
        assert len(fs) == len(esperado.get(nome, []))
        for a, b in zip(fs, esperado.get(nome, [])):
            assert a.dtype == b.dtype and a.tobytes() == b.tobytes() and a.flags.owndata
    escrever_s2k(lido, tmp_path / "n.$2k")                        # ida e volta: o mesmo texto
    escrever_s2k(ler_sap(tmp_path / "n.$2k"), tmp_path / "o.$2k")
    assert (tmp_path / "n.$2k").read_text(encoding="utf-8").splitlines()[1:] == \
        (tmp_path / "o.$2k").read_text(encoding="utf-8").splitlines()[1:]


def test_cargas_nodais_rapidas():
    m = _modelo()
    F = np.arange(6.0) * 1.5
    m.padroes["G"] = M.Padrao("G", 0.0)
    m.padroes["G"].nos = [(j, F) for j in list(m.juntas)] * 2500             # 100 mil
    t0 = time.perf_counter()
    linhas = linhas_cargas_nos(m, m.nome_junta)
    assert time.perf_counter() - t0 < 3.0 and len(linhas) == 100000 + 80
