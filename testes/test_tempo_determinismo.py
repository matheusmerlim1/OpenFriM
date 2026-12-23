"""Rodada 14 de tempo (23/dez), continuação da 13 (proj.rodadas na ordem do modelo): as tabelas de resultados
(tabelas_sap.todas), a verificação pela norma, o Comparar normas e o resumo da Análise otimizada saem iguais com as
threads terminando em outra ordem e com outra semente de hash do Python (texto em set muda de ordem entre
execuções) — e a verificação que volta do cache em disco deixa proj.rodadas na mesma ordem de quando é refeita."""
import copy
import hashlib
import os
import subprocess
import sys
from pathlib import Path

from nucleo import cache_disco as CD, comparacao, paralelo as PA, superposicao as SP, tabelas_sap
from nucleo import modelador as M
from nucleo.otimizacao.rodar import rodar_variante
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG
from testes.test_diagnostico import _balanco

RAIZ = Path(__file__).resolve().parents[1]
NORMAS = ["AISC 360-16", "NBR 8800:2008"]


def _resultados(pasta: Path, analise: str = "1a") -> dict:
    p = Projeto(pasta / "m.$2k", pasta / "t", MG.andaime_solto(2, 1, 2, 4))
    p.rodar_varias(p.combos, analise, "interno")
    a = p.verificar_aisc(analise, motor="interno")
    ot = rodar_variante(p, [], {}, NORMAS, 0.8)
    ot.pop("segundos")
    return {"rodadas": list(p.rodadas), "aisc": a, "tabelas": tabelas_sap.todas(p, aisc=a),
            "comparacao": comparacao.verificar_normas(p, NORMAS, motor="interno"), "otimizada": ot}


def _digest(d: dict) -> dict:
    return {k: hashlib.md5(repr(v).encode()).hexdigest() for k, v in d.items()}


def _ao_contrario(func, itens, n, progresso=None):
    out = {k: func(itens[k]) for k in reversed(range(len(itens)))}
    return [out[k] for k in range(len(itens))]


def test_threads_fora_de_ordem_mesmos_resultados(tmp_path, monkeypatch):
    monkeypatch.setattr(SP, "rodar", lambda *a, **k: {})                # cada combinação pelo motor, em threads
    monkeypatch.setattr(PA, "trabalhadores", lambda n, mb: 3)
    ref = _digest(_resultados(tmp_path / "a", "2a"))
    monkeypatch.setattr(PA, "mapear", _ao_contrario)
    assert _digest(_resultados(tmp_path / "b", "2a")) == ref


def test_outra_semente_de_hash_mesmos_resultados(tmp_path):
    script = ("import sys; from pathlib import Path; from testes.test_tempo_determinismo import _resultados, _digest; "
              "print(_digest(_resultados(Path(sys.argv[1]))))")
    saidas = []
    for semente in ("1", "2"):
        r = subprocess.run([sys.executable, "-P", "-c", script, str(tmp_path / semente)], cwd=RAIZ, text=True,
                           capture_output=True, timeout=300,
                           env={**os.environ, "PYTHONHASHSEED": semente, "PYTHONPATH": str(RAIZ),
                                "QT_QPA_PLATFORM": "offscreen"})
        assert r.returncode == 0, r.stderr[-2000:]
        saidas.append(r.stdout.strip().splitlines()[-1])
    assert saidas[0] == saidas[1]


def test_verificacao_do_cache_deixa_as_rodadas_na_ordem_de_refeita(tmp_path):
    p = _balanco(tmp_path)
    for k in (3, 2):
        M.definir_combinacao(p.sap, f"C{k}", [("CARGA", float(k))])
    args = dict(analise="1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C3", "C1", "C2"])
    CD.ativar(p, tmp_path / "cache")
    a1 = p.verificar_aisc(**args)
    q = Projeto(p.arquivo, tmp_path / "trab", copy.deepcopy(p.sap))
    CD.ativar(q, tmp_path / "cache")
    assert q.verificar_aisc(**args) == a1 and CD.uso(q) == {"verificacao": 1}
    assert list(q.rodadas) == list(p.rodadas) == [("C1", "1a"), ("C3", "1a"), ("C2", "1a")]   # ordem do modelo
