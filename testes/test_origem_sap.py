"""Modelo do SAP2000 como documento de origem (pedido de 16/dez): abrir um .$2k exportado pelo SAP2000 guarda o
vínculo; ao abrir o projeto salvo, se o SAP2000 mudou, pergunta e atualiza mantendo perfil, fatores e cargas das
barras iguais. "Não" só volta a perguntar quando o arquivo mudar outra vez."""
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QLabel

from nucleo import modelador as M
from nucleo import origem as O
from testes.test_interface_solidworks import app, j  # noqa: F401


def _sap(nos, barras) -> str:
    """Texto do SAP2000 (N, mm) como o próprio SAP2000 exporta — sem a marca do OpenFriM."""
    t = ['File modelo.$2k was saved on m/d/yy at h:mm:ss', '', 'TABLE:  "PROGRAM CONTROL"',
         '   ProgramName=SAP2000   Version=26.3.0   CurrUnits="N, mm, C"', '', 'TABLE:  "JOINT COORDINATES"']
    t += [f"   Joint={k}   CoordSys=GLOBAL   CoordType=Cartesian   XorR={x}   Y={y}   Z={z}"
          for k, (x, y, z) in nos.items()]
    t += ['', 'TABLE:  "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"',
          '   Material=A36   UnitWeight=7,7E-05   E1=200000   U12=0,3', '',
          'TABLE:  "MATERIAL PROPERTIES 03A - STEEL DATA"', '   Material=A36   Fy=250   Fu=400', '',
          'TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"',
          '   SectionName=TUBO   Material=A36   Shape=Pipe   t3=48,3   tw=3,2   Area=453   I33=116000   I22=116000 _',
          '        TorsConst=232000   AS2=227   AS3=227', '', 'TABLE:  "CONNECTIVITY - FRAME"']
    t += [f"   Frame={f}   JointI={a}   JointJ={b}   IsCurved=No" for f, (a, b) in barras.items()]
    t += ['', 'TABLE:  "FRAME SECTION ASSIGNMENTS"'] + [f"   Frame={f}   AnalSect=TUBO" for f in barras]
    t += ['', 'TABLE:  "LOAD PATTERN DEFINITIONS"', '   LoadPat=DEAD   DesignType=Dead   SelfWtMult=1', '',
          'END TABLE DATA']
    return "\n".join(t) + "\n"


NOS = {1: (0, 0, 0), 2: (0, 0, 3000), 3: (4000, 0, 3000), 4: (4000, 0, 0)}
BARRAS = {1: (1, 2), 2: (2, 3), 3: (4, 3)}


def _sincrono(j, monkeypatch):
    monkeypatch.setattr(j, "_em_segundo_plano", lambda func, fim, *a, **k: fim(func(*a, **k)))


def test_sap2000_externo_vira_origem_e_atualiza_mantendo_o_do_usuario(j, tmp_path, monkeypatch):
    sap = tmp_path / "modelo.$2k"
    sap.write_text(_sap(NOS, BARRAS), encoding="utf-8")
    j.abrir(str(sap))
    m = j.proj.sap
    assert m.origem["tipo"] == "sap2000" and O.principal(m) == str(sap.resolve())
    assert j.proj.arquivo.name == "modelo - OpenFriM.$2k" and j.modificado          # o .$2k do SAP2000 fica intacto
    viga = next(f for f, b in m.barras.items() if {b["i"], b["j"]} == {2, 3})
    m.secoes["W"] = M.secao_catalogo("W150X29.8", "A36")
    m.secoes["W"]["SectionName"] = "W"
    m.barras[viga].update(secao="W", ang=90.0, mod={"I2Mod": 0.8})
    for n, c in m.juntas.items():
        if c[2] == 0:
            M.definir_apoio(m, n, M.APOIOS["Engaste"])
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    M.carga_distribuida(m, "LIVE", viga, "Gravity", 2.0)
    M.definir_combinacao(m, "C1", [("DEAD", 1.2), ("LIVE", 1.6)])
    arq = j.salvar()
    assert arq.name == "modelo - OpenFriM.$2k" and "Joint=1" in sap.read_text(encoding="utf-8")
    j.abrir(str(arq))
    assert j.proj.sap.origem["tipo"] == "sap2000" and not j.modificado        # projeto salvo: sem vínculo novo
    sap.write_text(_sap({**NOS, 5: (8000, 0, 3000)}, {**BARRAS, 4: (3, 5)}), encoding="utf-8")    # balanço novo
    _sincrono(j, monkeypatch)
    perguntas = []
    j.responder_origem = lambda mud: (perguntas.append(mud), True)[1]
    j.abrir(str(arq))
    m2 = j.proj.sap
    assert len(perguntas) == 1 and len(m2.barras) == 4 and O.alterados(m2) == []
    v2 = next(f for f, b in m2.barras.items() if {b["i"], b["j"]} == {2, 3})
    assert m2.barras[v2]["secao"] == "W" and m2.barras[v2]["ang"] == 90.0 and m2.barras[v2]["mod"] == {"I2Mod": 0.8}
    assert "W" in m2.secoes and len(m2.restricoes) == 2 and "C1" in m2.combos
    assert [c.barra for c in m2.padroes["LIVE"].barras] == [v2]
    nova = next(f for f, b in m2.barras.items() if m2.juntas[b["j"]][0] == 8000 or m2.juntas[b["i"]][0] == 8000)
    assert m2.barras[nova]["secao"] == "TUBO"                                # barra nova: perfil do documento
    txt = j._aviso_origem.text()
    assert "3 barra(s) iguais" in txt and "1 barra(s) nova(s)" in txt and "0 barra(s) removida(s)" in txt


def test_nao_so_pergunta_de_novo_quando_o_arquivo_mudar_e_menu_atualiza(j, tmp_path, monkeypatch):
    sap = tmp_path / "modelo.$2k"
    sap.write_text(_sap(NOS, BARRAS), encoding="utf-8")
    j.abrir(str(sap))
    arq = j.salvar()
    sap.write_text(_sap({**NOS, 5: (8000, 0, 3000)}, {**BARRAS, 4: (3, 5)}), encoding="utf-8")
    perguntas = []
    j.responder_origem = lambda mud: (perguntas.append(mud), False)[1]
    j.abrir(str(arq))
    j.abrir(str(arq))
    assert len(perguntas) == 1 and len(j.proj.sap.barras) == 3                 # "não" guardado: abriu sem perguntar
    sap.write_text(_sap({**NOS, 5: (8000, 0, 3500)}, {**BARRAS, 4: (3, 5)}), encoding="utf-8")
    j.abrir(str(arq))
    assert len(perguntas) == 2                                                 # mudou de novo: pergunta
    _sincrono(j, monkeypatch)
    j.atualizar_origem_manual()                                                # Arquivo › Atualizar do arquivo de origem
    assert len(j.proj.sap.barras) == 4 and O.alterados(j.proj.sap) == []
    acoes = [a.text() for a in j.menuBar().actions()[0].menu().actions()]
    assert any(t.startswith("Atualizar do arquivo de origem") for t in acoes)


def test_sdb_sem_sap2000_avisa_e_nao_quebra(j, tmp_path, monkeypatch):
    from nucleo import sap_api
    monkeypatch.setattr(sap_api, "disponivel", lambda: False)
    sdb = tmp_path / "modelo.sdb"
    sdb.write_bytes(b"binario 1")
    O.registrar(j.proj.sap, sdb, "sap2000")
    arq = j.proj.salvar(tmp_path / "proj.$2k")
    sdb.write_bytes(b"binario 2 - outro modelo")
    perguntas = []
    j.responder_origem = lambda mud: (perguntas.append(mud), True)[1]
    j.abrir(str(arq))
    assert perguntas == [] and "SAP2000 não está instalado" in j._aviso_origem.text()
    assert j.proj.sap.origem["tipo"] == "sap2000"


def test_projeto_do_openfrim_aberto_nao_cria_vinculo(j, tmp_path):
    m = j.proj.sap
    M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 1000),
                      next(iter(m.secoes)) if m.secoes else _tubo(m))
    arq = j.proj.salvar(tmp_path / "proj.$2k")
    j.abrir(str(arq))
    assert j.proj.sap.origem is None and j.proj.arquivo.name == "proj.$2k" and not j.modificado


def _tubo(m):
    m.secoes["T"] = M.secao_parametrica("T", "Pipe", "A36", 48.3, tw=3.2)
    return "T"


def test_pergunta_ao_abrir_tem_texto_inteiro_e_opcao_de_nao_atualizar(j, tmp_path):
    mud = [(str(tmp_path / "Um nome de arquivo de origem bem comprido para conferir a quebra.SLDASM"),
            "alterado em 16/12/2026 10:30")]
    cx = j.caixa_origem(mud)
    cx.show()
    QApplication.processEvents()
    assert cx.sim.text() == "Atualizar o modelo" and cx.nao.text() == "Manter o modelo salvo"
    assert "perfil, o material, os fatores" in cx.informativeText() and "não é perguntada de novo" in cx.informativeText()
    for lb in cx.findChildren(QLabel):
        if lb.text():
            assert lb.wordWrap() and lb.width() >= min(lb.sizeHint().width(), lb.maximumWidth()) - 1
            assert lb.heightForWidth(lb.width()) <= lb.height() + 1 or lb.heightForWidth(lb.width()) == -1
    cx.close()
    assert np.isclose(1, 1) and pytest is not None


def test_usar_perfis_do_arquivo_atualiza_com_o_perfil_do_sap2000(j, tmp_path, monkeypatch):
    """3º botão (16/dez): atualiza a geometria e fica com os perfis do arquivo; fatores e cargas do modelo ficam."""
    sap = tmp_path / "modelo.$2k"
    sap.write_text(_sap(NOS, BARRAS), encoding="utf-8")
    j.abrir(str(sap))
    m = j.proj.sap
    viga = next(f for f, b in m.barras.items() if {b["i"], b["j"]} == {2, 3})
    m.secoes["W"] = M.secao_catalogo("W150X29.8", "A36")
    m.secoes["W"]["SectionName"] = "W"
    m.barras[viga].update(secao="W", ang=90.0)
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    M.carga_distribuida(m, "LIVE", viga, "Gravity", 2.0)
    arq = j.salvar()
    sap.write_text(_sap({**NOS, 5: (8000, 0, 3000)}, {**BARRAS, 4: (3, 5)}), encoding="utf-8")
    _sincrono(j, monkeypatch)
    j.responder_origem = lambda mud: "perfis"
    j.abrir(str(arq))
    m2 = j.proj.sap
    v2 = next(f for f, b in m2.barras.items() if {b["i"], b["j"]} == {2, 3})
    assert len(m2.barras) == 4 and m2.barras[v2]["secao"] == "TUBO" and m2.barras[v2]["ang"] == 90.0
    assert [c.barra for c in m2.padroes["LIVE"].barras] == [v2] and O.alterados(m2) == []
    assert "perfil do arquivo" in j._aviso_origem.text()
    m2.secoes["W"] = dict(M.secao_catalogo("W150X29.8", "A36"), SectionName="W")
    m2.barras[v2]["secao"] = "W"
    j.atualizar_origem_manual()                                             # "Sim": fica o perfil do modelo
    v3 = next(f for f, b in j.proj.sap.barras.items() if {b["i"], b["j"]} == {2, 3})
    assert j.proj.sap.barras[v3]["secao"] == "W"
    j.atualizar_origem_perfis_manual()                                      # Arquivo › … usando os perfis do arquivo
    v4 = next(f for f, b in j.proj.sap.barras.items() if {b["i"], b["j"]} == {2, 3})
    assert j.proj.sap.barras[v4]["secao"] == "TUBO" and j.proj.sap.barras[v4]["ang"] == 90.0
    acoes = [a.text() for a in j.menuBar().actions()[0].menu().actions()]
    assert "Atualizar do arquivo de origem usando os perfis do arquivo…" in acoes


def test_pergunta_tem_tres_botoes_sem_texto_cortado(j, tmp_path):
    from PySide6.QtGui import QFontMetrics
    cx = j.caixa_origem([(str(tmp_path / "modelo.$2k"), "alterado em 16/12/2026 10:30")])
    cx.show()
    QApplication.processEvents()
    assert [b.text() for b in (cx.sim, cx.perfis, cx.nao)] == ["Atualizar o modelo", "Usar perfis do arquivo",
                                                               "Manter o modelo salvo"]
    for b in (cx.sim, cx.perfis, cx.nao):
        assert b.isVisible() and b.width() >= QFontMetrics(b.font()).horizontalAdvance(b.text()) + 8, b.text()
    assert "Usar perfis do arquivo:" in cx.informativeText()
    cx.close()
