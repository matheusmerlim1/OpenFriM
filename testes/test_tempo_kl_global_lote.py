"""Rodada 29 de tempo — KL pela flambagem global em lote (nucleo.normas.kl_global_lote): a combinação que governa
cada barra é escolhida pelas razões numpy e a verificar_barra roda só nela, em vez de uma chamada por barra ×
combinação. Resultado (razão, equação, combinação, estação, detalhes, kl_global) igual ao do laço de antes em
perfis I, U e tubo, AISC 360 (com a sobrecarga alternada), NBR 8800 e ASD 1989 (linha por chave da combinação),
Lz fixo e partes independentes. Galpão de 1 913 barras, 7 combinações: verificar_aisc 0,54 → 0,25 s."""
import pytest

from nucleo import modelador as M
from nucleo.normas import NORMAS
from nucleo.normas import kl_global as KG
from nucleo.normas import kl_global_lote as KL
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao
from testes.test_kl_global_partes import A, B, _modelo


def _galpao(tmp_path, norma, lz=None):
    m = galpao(3, 8, n_combos=5, n_strength=5)
    m.secoes["C150X12.2"] = dict(M.secao_catalogo("C150X12.2", "A36"), SectionName="C150X12.2")
    for f, b in m.barras.items():                    # algumas terças e diagonais em U
        if b["secao"] in ("W150X22.5", "Pipe65XS") and f % 3 == 0:
            b["secao"] = "C150X12.2"
    m.verificacao = {"Norma": norma, "KLGlobal": "Yes", **({"Lz": str(lz)} if lz else {})}
    d = tmp_path / norma[:4].strip()
    d.mkdir()
    return Projeto.abrir(str(M.escrever_s2k(m, d / "g.$2k")), d / "trab")


def _comparar(proj, monkeypatch, **kw):
    chamadas = []
    orig = KL.escolher
    monkeypatch.setattr(KL, "escolher", lambda *a, **k: (chamadas.append(1), orig(*a, **k))[1])
    novo = proj.verificar_aisc("1a", motor="interno", **kw)
    assert chamadas, "o lote não foi usado"
    monkeypatch.setattr(KL, "escolher", lambda *a, **k: chamadas.append(0))
    velho = proj.verificar_aisc("1a", motor="interno", **kw)
    assert 0 in chamadas, "a 2ª verificação não foi calculada (cache?)"
    assert novo.keys() == velho.keys() and novo
    for f in velho:
        assert repr(novo[f]) == repr(velho[f]), f
    return novo


@pytest.mark.parametrize("norma", ["AISC 360-16", "NBR 8800:2008", "AISC ASD 1989"])
def test_lote_igual_ao_laco(tmp_path, monkeypatch, norma):
    proj = _galpao(tmp_path, norma)
    res = _comparar(proj, monkeypatch)
    assert sum("kl_global" in (r["detalhes"] or {}) for r in res.values()) > len(res) // 4
    assert {r["secao"] for r in res.values()} >= {"C150X12.2", "W310X52", "Pipe80XS"}


def test_lote_igual_com_lz_fixo(tmp_path, monkeypatch):
    proj = _galpao(tmp_path, "AISC 360-16", lz=1500.0)
    assert _comparar(proj, monkeypatch)


def test_lote_igual_com_partes(tmp_path, monkeypatch):
    proj, _ = _modelo(tmp_path, [A, B], "ab")
    res = _comparar(proj, monkeypatch)
    assert {r["detalhes"]["kl_global"].get("parte") for r in res.values() if "kl_global" in r["detalhes"]} == {1, 2}


def test_barra_sem_lote_vai_pelo_laco(tmp_path, monkeypatch):
    """preparar None (cantoneira, composto…) ou levantando erro → a barra pela verificar_barra em todas as
    combinações, as demais pelo lote."""
    prep, raz = NORMAS["AISC 360-16"]["lote"]

    def preparar(sec, *a, **k):
        if sec.forma == "Channel":
            return None
        if sec.forma == "I/Wide Flange":
            raise ZeroDivisionError
        return prep(sec, *a, **k)
    monkeypatch.setitem(NORMAS["AISC 360-16"], "lote", (preparar, raz))
    proj = _galpao(tmp_path, "AISC 360-16")
    laco = []
    orig = KG._laco
    monkeypatch.setattr(KG, "_laco", lambda func, it, *a: (laco.append(it[0].forma), orig(func, it, *a))[1])
    _comparar(proj, monkeypatch)
    assert {"Channel", "I/Wide Flange"} <= set(laco[: len(laco) // 2]) and "Pipe" in laco
