"""Salvar também como peça soldada do SOLIDWORKS (.sldprt) e como arquivo só do SAP2000 (.s2k sem as tabelas do
OpenFriM). O teste com o SOLIDWORKS de verdade roda só com OPENFRIM_SW_PID (PID de um SOLIDWORKS de teste)."""
import copy
import os

import numpy as np
import pytest

from nucleo import modelos_prontos as MP
from nucleo import perfil_3d as P3
from nucleo import sw_gravar as G


def _galpao():
    m = MP.gerar("galpao", {"porticos": 2})
    fs = sorted(m.barras)
    m.barras[fs[0]]["ang"] = 30.0                                   # pilar girado
    m.barras[fs[3]]["cardinal"] = 8                                 # inserção no topo da mesa
    return m


def test_perfil_no_solidworks_fica_igual_ao_solido_do_programa():
    """Contorno gravado (x = local 2, y = local 3) + ângulo do grupo pela regra do SOLIDWORKS (esboço 3D) + linha
    deslocada pelo ponto de inserção = o sólido da vista 3D (perfil_3d.solido) — em todas as barras, com U, tubo, I,
    barra girada e inserção fora do centro."""
    m = _galpao()
    pl = G.planejar(m)
    assert sum(len(v) for v in pl["membros"].values()) == len(m.barras)
    erro = 0.0
    for mb, L in pl["membros"].items():
        for f, (p1, p2, ang) in zip(pl["barras"][mb], L):
            assert pl["secao_de"][mb] == m.barras[f]["secao"]
            for esperado, anel in zip(P3.solido(m, f)[0], pl["perfis"][pl["perfil_de"][mb]]):
                erro = max(erro, float(np.abs(esperado - G.vertices_previstos(p1, p2, anel, ang)).max()))
    assert erro < 1e-6
    for mb, L in pl["membros"].items():                             # a linha do esboço fica no nó (18/dez)
        for f, (p1, p2, _) in zip(pl["barras"][mb], L):
            assert np.allclose(p1, m.juntas[m.barras[f]["i"]]) and np.allclose(p2, m.juntas[m.barras[f]["j"]])


def test_base_do_perfil_tem_a_mao_do_solidworks():
    for u in ([1, 0, 0], [0, 1, 0], [0, 0, 1], [0, 0, -1], [1, 2, -3]):
        e0, f0 = G.base_perfil(u)
        n = np.asarray(u, float) / np.linalg.norm(u)
        assert np.allclose(np.cross(e0, f0), n) and abs(e0 @ n) < 1e-12


def test_material_e_nome_de_arquivo():
    assert G.material_sw("A36") == ("solidworks materials", "ASTM A36 Steel")
    assert G.nome_arquivo('W 8"x31/2') == "W 8_x31_2"


def test_sap2000_limpo_sem_tabelas_do_openfrim(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.modelador import escrever_s2k, exportar_sap
    m = _galpao()
    m.verificacao = {"Norma": "AISC 360-16"}
    completo = escrever_s2k(copy.deepcopy(m), tmp_path / "proj.$2k").read_text(encoding="utf-8")
    assert "OPENSEES INTERFACE" in completo
    m2 = copy.deepcopy(m)
    antes = m2.arquivo
    p = exportar_sap(m2, tmp_path / "so_sap.s2k")
    txt = p.read_text(encoding="utf-8")
    assert "OPENSEES INTERFACE" not in txt and 'TABLE:  "CONNECTIVITY - FRAME"' in txt
    assert m2.arquivo == antes                                      # cópia: o arquivo do projeto não muda
    lido = ler_sap(p)
    assert len(lido.barras) == len(m.barras) and set(lido.secoes) == set(m.secoes)


def test_salvar_como_s2k_e_sldprt_gera_copias(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QFileDialog
    from interface.app import Janela
    from nucleo import sw_com, sw_gravar
    QApplication.instance() or QApplication([])
    j = Janela(fora_da_tela=True)
    j.novo("galpao", {"porticos": 2})
    proj = j.proj.arquivo
    escolha = {}
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (escolha["arq"], "")))
    escolha["arq"] = str(tmp_path / "copia.s2k")
    p = j.salvar(como=True)
    assert p.exists() and "OPENSEES INTERFACE" not in p.read_text(encoding="utf-8")
    assert j.proj.arquivo == proj
    chamadas = []
    monkeypatch.setattr(sw_com, "disponivel", lambda: True)
    monkeypatch.setattr(sw_gravar, "gravar_sldprt", lambda m, arq, log=None, pid=None: chamadas.append(arq) or {
        "arquivo": str(arq), "barras": len(m.barras), "membros": 4, "perfis": ["W"], "material": "ASTM A36 Steel"})
    monkeypatch.setattr(j, "_em_segundo_plano", lambda f, fim, *a, **k: fim(f(*a, **k)))
    escolha["arq"] = str(tmp_path / "peca.SLDPRT")
    j.salvar(como=True)
    assert chamadas == [str(tmp_path / "peca.SLDPRT")] and j.proj.arquivo == proj
    assert "Peça soldada do SOLIDWORKS salva" in j.txt_log.toPlainText()
    j.close()


@pytest.mark.skipif(not os.environ.get("OPENFRIM_SW_PID"), reason="defina OPENFRIM_SW_PID (SOLIDWORKS de teste)")
def test_sldprt_no_solidworks_volta_igual(tmp_path):
    """Grava no SOLIDWORKS de teste e lê de volta pelo leitor do programa: mesmos perfis, mesmo nº de barras e o
    sólido de cada membro a menos de 0,5 mm do sólido do programa."""
    from nucleo import leitor_sw, sw_com
    pid = int(os.environ["OPENFRIM_SW_PID"])
    m = _galpao()
    r = G.gravar_sldprt(m, tmp_path / "galpao.SLDPRT", pid=pid)
    assert r["barras"] == len(m.barras) and r["material"] == "ASTM A36 Steel"
    d = sw_com.ler_peca(tmp_path / "galpao.SLDPRT", pid)
    m2, _ = leitor_sw.modelo_de_sw(d)
    assert len(m2.barras) == len(m.barras) and set(m2.secoes) == set(m.secoes)
    for mb in d["membros"]:
        for br in mb["barras"]:
            a, b = np.asarray(br["a"]), np.asarray(br["b"])
            f = min(m2.barras, key=lambda k: np.linalg.norm(m2.juntas[m2.barras[k]["i"]] - a)
                    + np.linalg.norm(m2.juntas[m2.barras[k]["j"]] - b))
            assert min(leitor_sw.erro_barra(m2, f, c) for c in br["cortes"]) < 0.5


def test_nome_do_perfil_com_deslocamento_vira_nome_aceito():
    """Regressão (19/dez): "TUBO 4 x 2mm @-1.228,-0.059.sldlfp" — o SOLIDWORKS recusava gravar (erro 8)."""
    n = G.nome_arquivo("TUBO 4 x 2mm @-1.228,-0.059")
    assert n == "TUBO 4 x 2mm desl -1p228_-0p059"
    assert not any(c in n for c in '@,."/\\')


def test_2lu_contornos_que_se_tocam_viram_um_so_contorno():
    """Regressão (19/dez): 2LU = 2 cantoneiras ponta com ponta → dois contornos com a aresta das pontas em comum; o
    SOLIDWORKS criava o membro sem corpo. A aresta comum sai e o esboço fica com o contorno externo do U."""
    from nucleo import trelica_perfis as TP
    s = TP.secao_parametrica("2LU 38.1 x 3.175", "A36")
    aneis = P3.contorno_secao(s) if hasattr(P3, "contorno_secao") else None
    if not aneis or len(aneis) < 2:
        aneis = [np.array([[-38.1, -10.7], [-38.1, 27.4], [-34.925, 27.4], [-34.925, -7.525], [0, -7.525], [0, -10.7]]),
                 np.array([[0, -10.7], [0, -7.525], [34.925, -7.525], [34.925, 27.4], [38.1, 27.4], [38.1, -10.7]])]
    linhas, circ = G.segmentos_perfil(aneis)
    assert not circ and len(linhas) == sum(len(a) for a in aneis) - 2      # só a aresta comum (nos 2 anéis) saiu
    pontas = {}
    for a, b in linhas:                                                  # contorno fechado: cada vértice com grau 2
        for q in (tuple(np.round(a, 3)), tuple(np.round(b, 3))):
            pontas[q] = pontas.get(q, 0) + 1
    assert all(v == 2 for v in pontas.values())


def test_tubo_continua_com_circulos():
    t = np.linspace(0, 2 * np.pi, 49)[:-1]
    ext = np.c_[30 * np.cos(t), 30 * np.sin(t)]
    linhas, circ = G.segmentos_perfil([ext, ext * 0.8])
    assert not linhas and len(circ) == 2 and abs(circ[0][1] - 30) < 0.1


def test_nome_com_deslocamento_volta_a_ser_a_secao():
    from nucleo import leitor_sw as LS
    for nome in ("U 76.2x38.1x3.175 @0,8.353", "TUBO 4 x 2mm @-1.228,-0.059"):
        arq = "c:/x/" + G.nome_arquivo(nome) + ".sldlfp"
        assert LS.nome_secao("", arq) == nome.split(" @")[0]
