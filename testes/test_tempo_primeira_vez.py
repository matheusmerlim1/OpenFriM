"""Rodada 8 de tempo (18/dez): a 1ª tela e a 1ª abertura de modelo.

- o catálogo de perfis (~25 MB) era lido numa thread já ao criar a janela; a thread disputava o GIL com a 1ª pintura
  e a janela levava ~0,75 s a mais para aparecer → a leitura começa depois da 1ª pintura (interface.aquecer);
- a leitura é feita entrada a entrada (nucleo.json_pedacos): mesmo dicionário do json.loads, e a janela responde
  durante ela;
- abrir um modelo logo ao iniciar lia o catálogo inteiro para o contorno de meia dúzia de perfis → índice gravado na
  leitura completa (nucleo.perfis_sw_indice) e cada perfil lido sozinho, com o mesmo valor.
"""
import json
import os
import threading

import numpy as np
import pytest

from nucleo import json_pedacos as JP
from nucleo import modelador as M
from nucleo import perfis_sw as P
from nucleo import perfis_sw_indice as PI
from nucleo.edicao import secoes as SE

TEXTOS = ['{}', ' { } ', '{"a": 1}', '{"a":1,"b":[1,2.5,{"c":null}],"d":"é ✓ \\u00e9"}',
          '{\n "x" : {"y": [true, false]},\r\n "x": 2 }\n', '{"a": 1e-3, "b": -0.0, "c": 12345678901234567890}',
          '[1, 2]', '"texto"', '3', ' {"k": "v"} ']
INVALIDOS = ['', '{', '{"a": }', '{"a": 1,}', '{"a" 1}', '{"a": 1} x', '﻿{"a": 1}', '{a: 1}', '{"a": 1}}']


@pytest.mark.parametrize("txt", TEXTOS)
def test_json_pedacos_igual_ao_json(txt):
    a, b = json.loads(txt), JP.loads(txt)
    assert a == b and type(a) is type(b)
    if isinstance(a, dict):
        assert list(a) == list(b)
        obj, pos = JP.loads_posicoes(txt)
        assert obj == a and set(pos) == set(a)
        assert all(json.loads(txt[i:f]) == a[k] for k, (i, f) in pos.items())     # o texto de cada valor


@pytest.mark.parametrize("txt", INVALIDOS)
def test_json_pedacos_mesmo_erro(txt):
    with pytest.raises(ValueError) as e1:
        json.loads(txt)
    with pytest.raises(ValueError) as e2:
        JP.loads(txt)
    assert type(e1.value) is type(e2.value)


def test_json_pedacos_solta_o_gil_entre_entradas():
    """Outra thread roda enquanto um objeto grande é lido (com json.loads ela esperava a leitura inteira)."""
    txt = json.dumps({f"p{k}": {"contorno": [[[float(i), float(i) / 3] for i in range(60)]]} for k in range(3000)})
    vez = []
    pare = threading.Event()

    def outra():
        while not pare.is_set():
            vez.append(1)
    t = threading.Thread(target=outra)
    import sys
    antes = sys.getswitchinterval()
    sys.setswitchinterval(1e-4)
    try:
        t.start()
        n0 = len(vez)
        JP.loads(txt)
        n1 = len(vez)
    finally:
        pare.set()
        t.join()
        sys.setswitchinterval(antes)
    assert n1 > n0


@pytest.fixture
def cat_sw(tmp_path, monkeypatch):
    """Catálogo do SOLIDWORKS falso, com nomes e textos fora do ASCII (posições em byte ≠ em caractere)."""
    cat = {f"P{k}_ç✓": {"familia": f"família {k} — ã", "d": 100.0 + k, "bf": 50.0 + k, "forma": "I",
                         "contorno": [[[0.0, 0.0], [50.0 + k, 0.0], [50.0 + k, 100.0 + k / 3]]]} for k in range(40)}
    cat["W150X29.8"] = {"familia": "sw", "d": 1.0, "bf": 1.0, "contorno": [[[0.0, 0.0], [1.0, 0.0], [1.0, 1.0]]]}
    arq = tmp_path / "perfis_solidworks.json"
    arq.write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(P, "ARQ_CATALOGO", arq)
    P.carregar.cache_clear()
    M.catalogo.cache_clear()
    PI._CACHE.clear()
    yield cat
    P.carregar.cache_clear()
    M.catalogo.cache_clear()
    PI._CACHE.clear()


def _sem_contorno(cat):
    return {n: {k: v for k, v in e.items() if k != "contorno"} for n, e in cat.items()}


def _contar_leituras(monkeypatch):
    n = {"leituras": 0}
    orig = PI.ler_e_indexar

    def ler(*a, **k):
        n["leituras"] += 1
        return orig(*a, **k)
    monkeypatch.setattr(PI, "ler_e_indexar", ler)
    return n


def test_sem_indice_le_o_catalogo_inteiro_e_grava_o_indice(cat_sw, monkeypatch):
    n = _contar_leituras(monkeypatch)
    assert SE.entrada("P3_ç✓") == cat_sw["P3_ç✓"] and n["leituras"] == 1           # 1ª vez: como antes
    assert PI.arquivo_indice(P.ARQ_CATALOGO).exists()
    assert P.carregar() == _sem_contorno(cat_sw)                     # o de sempre, sem o contorno (r47)
    assert all(P.completo(k) == v for k, v in cat_sw.items())        # que vem pelo índice


def test_com_indice_cada_perfil_sozinho_igual_ao_catalogo(cat_sw, monkeypatch):
    P.carregar()                                                   # leitura completa de uma abertura anterior
    P.carregar.cache_clear()
    M.catalogo.cache_clear()
    n = _contar_leituras(monkeypatch)
    cheio = None
    vistos = {}
    for nome in list(cat_sw) + ["nao_existe", None, 3]:
        vistos[nome] = SE.entrada(nome)
    assert n["leituras"] == 0 and M.catalogo.cache_info().currsize == 0      # nada do catálogo inteiro
    cheio = M.catalogo()
    for nome, v in vistos.items():
        assert v == (cheio.get(nome) if isinstance(nome, (str, type(None))) else None) or v == cat_sw[nome], nome
        assert v == SE.entrada(nome), nome                         # o mesmo com o catálogo inteiro já lido
    assert vistos["W150X29.8"] == SE.catalogo_proprio()["W150X29.8"] != cat_sw["W150X29.8"]   # o próprio vale (precedência)


def test_indice_velho_nao_vale(cat_sw, monkeypatch):
    P.carregar()
    P.carregar.cache_clear()
    M.catalogo.cache_clear()
    cat_sw["P1_ç✓"]["d"] = 999.0                                   # catálogo reimportado: outro arquivo
    P.ARQ_CATALOGO.write_text(json.dumps(cat_sw, ensure_ascii=False) + "  ", encoding="utf-8")
    n = _contar_leituras(monkeypatch)
    assert SE.entrada("P1_ç✓")["d"] == 999.0 and n["leituras"] == 1


def test_meus_perfis_entram_como_no_catalogo(cat_sw, tmp_path, monkeypatch):
    from nucleo import perfis_usuario as PU
    meus = tmp_path / "meus_perfis.json"
    meus.write_text(json.dumps({"MEU1": {"d": 7.0}, "P2_ç✓": {"d": -1.0}}), encoding="utf-8")
    monkeypatch.setattr(PU, "arquivo", lambda: meus)
    P.carregar()
    P.carregar.cache_clear()
    M.catalogo.cache_clear()
    a, b = SE.entrada("MEU1"), SE.entrada("P2_ç✓")
    cheio = M.catalogo()
    assert a == cheio["MEU1"] == {"d": 7.0} and b == SE.entrada("P2_ç✓") == cat_sw["P2_ç✓"]   # SW antes de Meus perfis
    assert cheio["P2_ç✓"] == _sem_contorno(cat_sw)["P2_ç✓"]


def test_contorno_3d_igual_com_indice(cat_sw):
    """Forma real do perfil: mesmos anéis pelo índice e pelo catálogo inteiro."""
    from nucleo import perfil_3d as P3
    s = {"Perfil": "P5_ç✓", "t3": 105.0, "t2": 55.0}
    P.carregar()
    P.carregar.cache_clear()
    M.catalogo.cache_clear()
    pelo_indice = P3._contorno_catalogo(s)
    assert M.catalogo.cache_info().currsize == 0
    M.catalogo()
    pelo_cheio = P3._contorno_catalogo(s)
    assert len(pelo_indice) == len(pelo_cheio) == 1 and np.array_equal(pelo_indice[0], pelo_cheio[0])


def test_tempo_entrada_folgado(cat_sw):
    import time
    P.carregar()
    P.carregar.cache_clear()
    M.catalogo.cache_clear()
    t = time.perf_counter()
    for k in range(40):
        SE.entrada(f"P{k}_ç✓")
    assert time.perf_counter() - t < 2.0                    # medido: ~5 ms (limite folgado)


# ---- janela: o catálogo começa depois da 1ª pintura -----------------------------------------------------------
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_catalogo_so_depois_da_janela_aparecer(monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtCore import QEventLoop, QTimer
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface import aquecer
    pedidos = []
    monkeypatch.setattr(SE, "precarregar", lambda: pedidos.append(1))
    monkeypatch.setenv("OPENFRIM_SEM_ATUALIZACAO", "1")
    from interface.app import Janela
    j = Janela()
    try:
        assert pedidos == []                                          # criar a janela não começa a leitura
        j.show()
        app.processEvents()
        assert pedidos == []                                          # nem a 1ª pintura
        laco = QEventLoop()
        QTimer.singleShot(aquecer.ATRASO_MS + 300, laco.quit)
        laco.exec()
        assert pedidos == [1]                                         # depois, uma vez
        j.hide()
        j.show()
        laco = QEventLoop()
        QTimer.singleShot(aquecer.ATRASO_MS + 300, laco.quit)
        laco.exec()
        assert pedidos == [1]
    finally:
        j.modificado = False
        j.close()
    assert app is not None


def test_janela_fora_da_tela_nao_aquece(monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    pedidos = []
    monkeypatch.setattr(SE, "precarregar", lambda: pedidos.append(1))
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    try:
        j.show()
        app.processEvents()
        assert not j._aquecer and pedidos == []
    finally:
        j.modificado = False
        j.close()
