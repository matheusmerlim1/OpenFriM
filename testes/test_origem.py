"""Documento de origem (pedido de 15/dez): o modelo gerado do SOLIDWORKS guarda o documento; ao abrir, se ele mudou,
pergunta se atualiza a análise e refaz as barras levando apoios, cargas e combinações."""
import os

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo import origem as O
from nucleo.conversor_sap import ler_sap
from testes.test_interface_solidworks import app, j  # noqa: F401


def _doc(tmp_path, nome="Portico.SLDPRT", txt=b"versao 1"):
    p = tmp_path / nome
    p.write_bytes(txt)
    return p


def test_carimbo_alteracao_e_ida_e_volta_no_s2k(tmp_path):
    doc, peca = _doc(tmp_path, "Conjunto.SLDASM"), _doc(tmp_path, "TUBOS.SLDPRT", b"p1")
    m = M.novo_modelo()
    M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 1000), next(iter(m.secoes)) if m.secoes
                      else _sec(m))
    O.registrar(m, doc, "solidworks", [peca, doc], {"tol": 1.0, "ligar": True})
    assert len(m.origem["arquivos"]) == 2 and O.alterados(m) == []
    st = doc.stat()
    os.utime(doc, (st.st_atime, st.st_mtime + 100))                     # salvo sem mudar nada: não avisa
    assert O.alterados(m) == []
    m2 = ler_sap(M.escrever_s2k(m, tmp_path / "a.$2k"))                  # vai e volta no .$2k
    assert m2.origem["tipo"] == "solidworks" and m2.origem["opcoes"] == {"tol": 1.0, "ligar": 1.0}
    assert [c["arquivo"] for c in m2.origem["arquivos"]] == [str(doc.resolve()), str(peca.resolve())]
    peca.write_bytes(b"p2 maior")                                       # mudou só a peça da montagem
    (alt,) = O.alterados(m2)
    assert alt[0].endswith("TUBOS.SLDPRT") and alt[1].startswith("alterado em")
    doc.unlink()
    assert ("não encontrado" in [x[1] for x in O.alterados(m2)])


def _sec(m):
    m.secoes["T"] = M.secao_parametrica("T", "Pipe", "A36", 48.3, tw=3.2)
    return "T"


def _portico(inverter=False, sem_viga=False):
    m = M.novo_modelo()
    s = _sec(m)
    n = [M.adicionar_no(m, *p) for p in [(0, 0, 0), (0, 0, 3000), (4000, 0, 3000), (4000, 0, 0)]]
    M.adicionar_barra(m, n[0], n[1], s)
    if not sem_viga:
        M.adicionar_barra(m, *((n[2], n[1]) if inverter else (n[1], n[2])), s)
    M.adicionar_barra(m, n[2], n[3], s)
    return m, n


def test_atualizar_leva_apoios_cargas_e_combinacoes():
    velho, n = _portico()
    viga = next(f for f, b in velho.barras.items() if b["i"] == n[1] and b["j"] == n[2])
    M.definir_apoio(velho, n[0], M.APOIOS["Engaste"])
    velho.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    M.carga_nodal(velho, "LIVE", n[1], (1000, 0, 0, 0, 0, 0))
    M.carga_distribuida(velho, "LIVE", viga, "Gravity", 1.0, 3.0, 0, 4000)          # trapezoidal
    M.definir_rotulas(velho, viga, fim=("M2J", "M3J"))
    M.definir_combinacao(velho, "C1", [("DEAD", 1.0), ("LIVE", 1.5)])
    novo, m = _portico(inverter=True)                                   # documento novo: viga desenhada ao contrário
    av = O.atualizar(velho, novo)
    assert av == [] and novo.restricoes == {m[0]: velho.restricoes[n[0]]}
    assert novo.combos == velho.combos and novo.padroes["LIVE"].nos[0][0] == m[1]
    v2 = next(f for f, b in novo.barras.items() if {b["i"], b["j"]} == {m[1], m[2]})
    (c,) = novo.padroes["LIVE"].barras                                 # a barra volta ao sentido do modelo (16/dez):
    b2 = novo.barras[v2]                                                # q = 3 e rótulas na ponta sobre o nó m[2]
    assert c.barra == v2 and (b2["i"], b2["j"]) == (m[1], m[2])
    assert c.trechos[0][2:] == (1.0, 3.0) and b2["rel_j"] == ("M2J", "M3J") and b2["rel_i"] == ()
    sem, _ = _portico(sem_viga=True)                                    # a viga saiu do documento
    av = O.atualizar(velho, sem)
    assert any("carga na barra" in a for a in av) and sem.padroes["LIVE"].barras == []


def test_ao_abrir_pergunta_e_atualiza(j, tmp_path, monkeypatch):
    from testes.test_leitor_sw import I, _corte
    doc = _doc(tmp_path)

    def dados(h):
        pts = [([0, 0, 0], [0, 0, h]), ([4000, 0, 0], [4000, 0, h]), ([0, 0, h], [4000, 0, h])]
        return {"arquivo": str(doc), "material": "", "membros": [
            {"recurso": "M1", "perfil": "I200", "segs": I, "barras": [{"a": a, "b": b, "corte": _corte(I, a, b, 0.0)}
                                                                      for a, b in pts]}]}
    j.importar_sw(str(doc), novo=True, dados=dados(3000))
    m = j.proj.sap
    assert O.principal(m) == str(doc.resolve())
    for n, c in m.juntas.items():
        if c[2] == 0:
            M.definir_apoio(m, n, M.APOIOS["Engaste"])
    M.definir_combinacao(m, "D", [("DEAD", 1.0)])
    arq = j.salvar()
    j.abrir(str(arq))
    assert len(j.proj.sap.restricoes) == 2                              # nada mudou: abriu sem perguntar
    doc.write_bytes(b"versao 2 - pilares de 3,5 m")
    perguntas = []
    j.responder_origem = lambda mud: (perguntas.append(mud), False)[1]
    j.abrir(str(arq))
    assert len(perguntas) == 1 and j.proj.sap.juntas and max(c[2] for c in j.proj.sap.juntas.values()) == 3000
    j.abrir(str(arq))                                                   # "não": só pergunta se o arquivo mudar de novo
    assert len(perguntas) == 1
    doc.write_bytes(b"versao 3 - pilares de 3,5 m")
    from nucleo import sw_com
    monkeypatch.setattr(sw_com, "disponivel", lambda: True)
    monkeypatch.setattr(sw_com, "ler_peca", lambda a, pid=None, log=None: dados(3500))
    monkeypatch.setattr(j, "_em_segundo_plano", lambda func, fim, *a, **k: fim(func(*a, **k)))
    j.responder_origem = lambda mud: True
    j.abrir(str(arq))
    m2 = j.proj.sap
    assert max(c[2] for c in m2.juntas.values()) == pytest.approx(3500)  # barras refeitas do documento
    assert len(m2.restricoes) == 2 and "D" in m2.combos and O.alterados(m2) == [] and j.modificado
    assert np.isclose(len(m2.barras), 3)
