"""Abrir peça/montagem do SOLIDWORKS sem o SOLIDWORKS (nucleo.sldprt.sem_sw + interface SemSolidworksMixin):
arquivo lido direto → barras no modelo; montagem com peças achadas pelo nome, suprimidas fora, submontagem."""
import os

import numpy as np
import pytest

from nucleo.sldprt import container as C
from nucleo.sldprt import sem_sw
from nucleo.sldprt import sintetico as S

TEE = [(-50, 0), (-50, -10), (-5, -10), (-5, -100), (5, -100), (5, -10), (50, -10), (50, 0)]


def _peca(p):
    p.write_bytes(S.sldprt([S.xt_prisma([TEE], 1000, corpo=3)],
                           [{"nome": "Item1", "comprimento": 1000, "descricao": "PERFIL T 100x100", "quantidade": 1}],
                           {"Material": "ASTM A36"}))
    return p


def _ref(nome, modelo, transf, suprimido="NO"):
    return (f'<swReference swComponentName="{nome}" swReferenceNumber="1" swSuppressed="{suprimido}" '
            f'swModelRef="{modelo}" swTransform="{transf}"/>')


def _montagem(tmp_path):
    xml = ('<?xml version="1.0" encoding="UTF-8"?><swSolidWorks><swHeader>'
           '<swFile id="3" swDocType="ASSEMBLY" swPath="conj.sldasm"/>'
           '<swFile id="6" swDocType="PART" swPath="C:\\outra\\maquina\\viga.SLDPRT"/>'
           '<swFile id="8" swDocType="ASSEMBLY" swPath="C:\\outra\\maquina\\sub.SLDASM"/>'
           '<swFile id="10" swDocType="PART" swPath="C:\\outra\\maquina\\falta.SLDPRT"/></swHeader><swModelList>'
           '<swModel id="5" swFileRef="6"/><swModel id="11" swFileRef="10"/>'
           '<swModel id="9" swFileRef="8">' + _ref("viga-9", 5, "1 0 0 0 1 0 0 0 1 0 0 0 1 0 0 1") + '</swModel>'
           '<swModel id="2" swFileRef="3">'
           + _ref("viga-1", 5, "0 0 1 0 0 1 0 0 -1 0 0 0 0.5 0 2 1")              # eixo x da peça → z
           + _ref("viga-2", 5, "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1", "YES")           # suprimida: fora
           + _ref("sub-1", 9, "1 0 0 0 0 1 0 0 0 0 1 0 0 5 0 1")                   # submontagem em y = 5 m
           + _ref("falta-1", 11, "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1")
           + '</swModel></swModelList></swSolidWorks>')
    _peca(tmp_path / "viga.SLDPRT")
    p = tmp_path / "conj.SLDASM"
    p.write_bytes(C.montar({"swXmlContents/COMPINSTANCETREE": xml.encode("utf-8")}))
    return p


def test_peca_sem_solidworks(tmp_path):
    d = sem_sw.ler(_peca(tmp_path / "p.SLDPRT"))
    assert len(d["membros"]) == 1 and d["membros"][0]["perfil"] == "PERFIL T 100x100"
    assert d["membros"][0]["material"] == "ASTM A36" and d["avisos"] == []
    b = d["membros"][0]["barras"][0]
    assert np.linalg.norm(np.subtract(b["b"], b["a"])) == pytest.approx(1000, abs=0.5)


def test_montagem_sem_solidworks(tmp_path):
    d = sem_sw.ler(_montagem(tmp_path))
    bs = [b for mb in d["membros"] for b in mb["barras"]]
    assert len(bs) == 2                                            # viga-1 + viga dentro da submontagem
    eixos = sorted((np.round(np.abs(np.subtract(b["b"], b["a"]))).tolist(), b) for b in bs)
    (vz, b1), (vx, b2) = sorted(eixos, key=lambda e: e[0][0])
    assert vz == [0, 0, 1000] and min(b1["a"][2], b1["b"][2]) == pytest.approx(2000, abs=0.5)
    assert vx == [1000, 0, 0] and b2["a"][1] == pytest.approx(5000, abs=101)     # y da submontagem
    assert len(b1["corte"]) and abs(np.mean(b1["corte"], axis=0)[2] - 2500) < 1    # corte no meio, também movido
    assert any("falta.SLDPRT" in a for a in d["avisos"])


def test_achar_peca_pelo_nome_na_pasta(tmp_path):
    _peca(tmp_path / "viga.SLDPRT")
    assert sem_sw.achar_peca("C:\\x\\viga.SLDPRT", tmp_path) == tmp_path / "viga.SLDPRT"
    assert sem_sw.achar_peca("C:\\x\\nada.SLDPRT", tmp_path) is None and sem_sw.achar_peca("", tmp_path) is None


def test_abrir_sldprt_sem_solidworks_na_janela(tmp_path, monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    monkeypatch.setattr("nucleo.sw_com.disponivel", lambda: False)
    avisos = []
    monkeypatch.setattr("interface.janela.sem_solidworks.QMessageBox.warning", lambda *a: avisos.append(a[-1]))
    j = Janela(fora_da_tela=True)
    monkeypatch.setattr(j, "_em_segundo_plano", lambda f, fim, *a, **k: fim(f(*a, **k)))
    j.importar_sw(str(_peca(tmp_path / "Viga.SLDPRT")), novo=True, vertical="Z")
    assert len(j.proj.sap.barras) == 1 and not avisos
    assert j.proj.arquivo.name == "Viga.$2k"
    vazio = tmp_path / "vazio.SLDPRT"
    vazio.write_bytes(C.montar({"Header2": b"x"}))
    j.importar_sw(str(vazio))                                      # nada lido: avisa, não quebra
    assert avisos and "IGES" in avisos[0]
    j.modificado = False
    j.close()


def test_reler_origem_sem_solidworks(tmp_path, monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    monkeypatch.setattr("nucleo.sw_com.disponivel", lambda: False)
    j = Janela(fora_da_tela=True)
    monkeypatch.setattr(j, "_em_segundo_plano", lambda f, fim, *a, **k: fim(f(*a, **k)))
    j.importar_sw(str(_peca(tmp_path / "Viga.SLDPRT")), novo=True, vertical="Z")
    lidos = []
    monkeypatch.setattr(j, "_em_segundo_plano", lambda f, fim, *a, **k: lidos.append((f.__name__, a)))
    j.atualizar_da_origem()                                        # antes: "não dá para reler o documento"
    assert lidos and lidos[-1][0] == "ler" and os.path.basename(lidos[-1][1][0]) == "Viga.SLDPRT"
    j.modificado = False
    j.close()


def test_montagem_com_varias_configuracoes_nao_repete_pecas(tmp_path):
    """Teste com arquivos reais (16/dez): o COMPINSTANCETREE lista os componentes uma vez por configuração da
    montagem — com 9 configurações, cada peça entrava 9 vezes no mesmo lugar. Usa só a configuração ativa."""
    def raiz(id_, nome, flags):
        return (f'<swModel id="{id_}" swFileRef="3" swConfigurationName="{nome}" swConfigurationFlags="{flags}">'
                + _ref("viga-1", 5, "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1")
                + _ref("viga-2", 5, "1 0 0 0 0 1 0 0 0 0 1 0 0 1 0 1") + '</swModel>')
    xml = ('<?xml version="1.0" encoding="UTF-8"?><swSolidWorks><swHeader>'
           '<swFile id="3" swDocType="ASSEMBLY" swPath="conj.sldasm"/>'
           '<swFile id="6" swDocType="PART" swPath="viga.SLDPRT"/></swHeader><swModelList>'
           '<swModel id="5" swFileRef="6"/>' + raiz(2, "Default", 262144) + raiz(7, "Outra", 262272)
           + raiz(9, "Mais uma", 262272) + '</swModelList></swSolidWorks>')
    _peca(tmp_path / "viga.SLDPRT")
    p = tmp_path / "conj.SLDASM"
    p.write_bytes(C.montar({"swXmlContents/COMPINSTANCETREE": xml.encode("utf-8")}))
    d = sem_sw.ler(p)
    assert sum(len(mb["barras"]) for mb in d["membros"]) == 2                 # antes: 6
    assert any("3 configurações" in a and "'Default'" in a for a in d["avisos"])


def test_caminho_de_rede_inexistente_nao_quebra(monkeypatch, tmp_path):
    """Teste com arquivos reais: Path.exists de \\\\outra-maquina\\... dava OSError (WinError 1396)."""
    from pathlib import Path
    from nucleo.sldprt import montagem as MO

    def explode(self):
        raise OSError(1396, "Nome da conta de destino incorreto")
    monkeypatch.setattr(Path, "exists", explode)
    assert MO.existe(r"\\outra\pasta\viga.SLDPRT") is False
    assert sem_sw.achar_peca(r"\\outra\pasta\viga.SLDPRT", tmp_path) is None


def test_arruela_e_porca_ficam_fora_do_modelo(tmp_path):
    """Teste com arquivos reais: arruelas (tubo de 3 mm de comprimento) viravam centenas de barras minúsculas."""
    anel = [("C", 0, 0, 12.0), ("C", 0, 0, 6.5)]
    p = tmp_path / "p.SLDPRT"
    p.write_bytes(S.sldprt([S.xt_prisma([TEE], 1000, corpo=3, base_indice=10),
                            S.xt_prisma(anel, 3, origem=(0, 500, 0), corpo=4, base_indice=3000)]))
    d = sem_sw.ler(p)
    assert sum(len(mb["barras"]) for mb in d["membros"]) == 1
    assert any("mais curto" in a for a in d["avisos"])


def test_tubo_em_boca_de_lobo_sem_vertices():
    """Teste com arquivos reais: tubo com as pontas cortadas por outros tubos não tem vértices (arestas de
    interseção) e dava ValueError; agora vira barra entre os eixos dos tubos vizinhos."""
    from nucleo.sldprt import membros as M
    d = np.array([1.0, 0, 0])

    def cil(pos, eixo, r):
        return {"sup": {"tipo": "cilindro", "pos": np.array(pos, float), "eixo": np.array(eixo, float), "raio": r,
                        "eixo_x": np.array([0, 0, 1.0])}}
    corpo = {"vertices": {}, "arestas": {k: {"curva": None, "a": None, "b": None} for k in range(4)},
             "faces": {1: cil((0, 0, 0), d, 161.9), 2: cil((0, 0, 0), d, 155.55),
                       3: cil((-1200, 0, 0), (0, 0.8, 0.6), 203.2), 4: cil((1200, 0, 0), (0, 0.8, 0.6), 203.2)}}
    r = M.membro(corpo, {})
    assert r["prismatico"] and r["comprimento"] == pytest.approx(2400)
    assert r["secao"]["D"] == pytest.approx(323.8) and r["secao"]["t"] == pytest.approx(6.35)
    assert r["a"][0] == pytest.approx(-1200) and r["b"][0] == pytest.approx(1200) and r["corte"]
