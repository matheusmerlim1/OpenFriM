"""Erros-36: rigidez geométrica das cascas (nucleo/casca_kg) com modificadores de membrana e temperatura na área.

As forças de membrana da KG saíam de N = D·ε com a D sem modificador e sem a deformação térmica: a placa 4 × 4
comprimida (bateria_sap_erros36.placa_flamb, Shell-Thin, apoiada) com f11 0,5, f22 0,7, f12 0,3 flambava com
λ1 = 360 (a metade do de sem modificador, 768 — a tensão é a mesma: isostática no plano) e com ΔT = 50 °C (dilatação
livre, tensão nula) a tração falsa de ~1 700 N/mm tirava toda a compressão ("nenhuma casca comprimida"). Agora
N = D_mod·(ε − α·ΔT·[1, 1, 0]) — λ1 dos três casos igual e igual ao do SAP2000 26 (erros36_sap.json)."""
import json
from pathlib import Path

import pytest

SAP = json.loads(Path(__file__).with_name("erros36_sap.json").read_text(encoding="utf-8"))


def _lam(nome, tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros36 import placa_flamb
    m, _ = placa_flamb(nome)
    tmp_path.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    return [x[0] for x in pj.rodar("C1", "flamb", "interno").final.modos[:3]]


@pytest.mark.parametrize("nome", ["flamb_mod", "flamb_temp"])
def test_flambagem_igual_a_sem_modificador_nem_temperatura(nome, tmp_path):
    base = _lam("flamb", tmp_path / "a")
    assert _lam(nome, tmp_path / "b") == pytest.approx(base, rel=1e-9)


@pytest.mark.parametrize("nome", ["flamb", "flamb_mod", "flamb_temp"])
def test_flambagem_como_o_sap2000(nome, tmp_path):
    """Os 3 primeiros λ = os do SAP2000 26 nos 9 algarismos que ele imprime (DKQ + KG Q4 de casca-3)."""
    assert _lam(nome, tmp_path) == pytest.approx(SAP[nome]["lam"], rel=1e-8)
