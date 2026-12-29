"""Tempo r62 (9): ao ler o .$2k, o aviso das combinações não analisáveis chamava combos_analisaveis(m) UMA VEZ POR
COMBINAÇÃO (modelo real de 1 248 barras e 672 combinações de combinações: 8 s dos 10,5 s da leitura em texto). Agora
uma vez só — o mesmo modelo e o mesmo aviso."""
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.sap import leitura_casos as LC
from nucleo.sap.leitura import ler_sap
from testes.modelos_galpao import galpao


def _modelo(tmp_path):
    m = galpao(2, 3, n_combos=60, n_strength=2)
    nomes = list(m.combos)
    for k in range(60):                                   # combinações de combinações, como no modelo real
        m.combos[f"ENV{k}"] = {"tipo": "Linear Add", "aco": None, "casos": [(nomes[k], 1.0), (nomes[k - 1], 0.5)]}
    m.combos["ABS1"] = {"tipo": "Envelope", "aco": None, "casos": [(nomes[0], 1.0)]}
    m.combos["FALTA"] = {"tipo": "Linear Add", "aco": None, "casos": [("NAO_EXISTE", 1.0)]}
    return escrever_s2k(m, tmp_path / "m.$2k")


def test_aviso_com_uma_chamada(tmp_path, monkeypatch):
    arq = _modelo(tmp_path)
    chamadas = []
    orig = LC.combos_analisaveis
    monkeypatch.setattr(LC, "combos_analisaveis", lambda m: (chamadas.append(1), orig(m))[1])
    m = ler_sap(arq)
    assert len(chamadas) == 1
    ok = orig(m)
    fora = [c for c in m.combos if c not in ok]           # a conta de antes
    assert fora == ["ABS1", "FALTA"]
    av = [a for a in m.avisos if "ficam só para gravar" in a]
    assert len(av) == 1 and av[0].startswith(f"{len(fora)} combinação(ões)") and av[0].endswith(", ".join(fora))
    assert len(ok) == len(m.combos) - 2
