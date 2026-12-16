"""Atualizar o modelo com o documento de origem relido (pedido de 16/dez: "se sim, já considerar os perfis igual e já
atribuir os mesmos fatores, material e carregamento") — núcleo: nucleo/origem_atualizar.py e nucleo/origem.py."""
import time

import numpy as np

from nucleo import modelador as M
from nucleo import origem as O
from nucleo.sap.modelo_sap import CargaPonto


def _sec(m, nome="T", mat="A36", d=48.3):
    if mat not in m.materiais:
        m.materiais[mat] = dict(m.materiais["A36"], Fy=345.0, Fu=450.0)
    m.secoes[nome] = M.secao_parametrica(nome, "Pipe", mat, d, tw=3.2)
    return nome


def _modelo(pontos, barras, sec="T", ordem=None):
    """Modelo com nós nas posições dadas (ids na ordem `ordem`, para os números não baterem com o outro modelo)."""
    m = M.novo_modelo()
    _sec(m, sec)
    ids = {}
    for k in (ordem if ordem is not None else range(len(pontos))):
        ids[k] = M.adicionar_no(m, *pontos[k])
    fs = [M.adicionar_barra(m, ids[a], ids[b], sec) for a, b in barras]
    return m, ids, fs


PTS = [(0, 0, 0), (0, 0, 3000), (4000, 0, 3000), (4000, 0, 0), (8000, 0, 3000)]


def test_barras_iguais_ficam_com_perfil_material_e_fatores_do_modelo():
    velho, n, (p1, viga, p2, bal) = _modelo(PTS, [(0, 1), (1, 2), (3, 2), (2, 4)])
    _sec(velho, "U", "A572", 60.3)                                      # o usuário trocou o perfil da viga
    b = velho.barras[viga]
    b.update(secao="U", ang=30.0, cardinal=8, mod={"I3Mod": 0.5}, malha_nos=False, cabo=True, exc_j=[1.0, 2.0, 0.0],
             jt_off={"sis": "GLOBAL", "i": [0, 0, 10.0], "j": [0, 0, 20.0]})
    velho.barras[p2]["rel_j"] = ("M2J", "M3J")
    velho.grupos["PILARES"] = [p1, p2]
    velho.fadiga = {"blocos": [], "categoria": "E", "barras": {viga: "C"}}
    novo, m, fs = _modelo(PTS[:4] + [(4000, 0, 6000)], [(1, 2), (2, 3), (0, 1), (2, 4)], ordem=[4, 3, 2, 1, 0])
    vn = fs[0]                                                          # viga do documento (perfil T)
    novo.esboco["linhas"].append({"id": 99, "a": np.array(PTS[1], float), "b": np.array(PTS[2], float),
                                  "plano": "SOLIDWORKS", "perfil": "T", "construcao": False, "centro": False})
    r = {}
    av = O.atualizar(velho, novo, resumo=r)
    bv = novo.barras[vn]
    assert bv["secao"] == "U" and bv["ang"] == 30.0 and bv["cardinal"] == 8 and bv["mod"] == {"I3Mod": 0.5}
    assert bv["malha_nos"] is False and bv["cabo"] and bv["exc_j"] == [1.0, 2.0, 0.0] and bv["jt_off"]["j"][2] == 20
    assert novo.secoes["U"]["Material"] == "A572" and novo.materiais["A572"]["Fy"] == 345.0
    assert novo.esboco["linhas"][-1]["perfil"] == "U"                   # o esboço acompanha o perfil mantido
    pn = next(f for f, c in novo.barras.items() if {c["i"], c["j"]} == {m[3], m[2]})
    assert novo.barras[pn]["rel_j"] == ("M2J", "M3J") and novo.barras[pn]["j"] == m[2]
    assert sorted(novo.grupos["PILARES"]) == sorted([fs[2], pn]) and novo.fadiga["barras"] == {vn: "C"}
    assert novo.barras[fs[3]]["secao"] == "T"                           # barra nova: perfil do documento
    assert r == {"iguais": 3, "perfil_do_modelo": 1, "novas": 1, "removidas": 1, "cargas_nao_levadas": 0}
    assert any("1 barra(s) do modelo não existem mais" in a for a in av)
    assert "3 barra(s) iguais" in O.texto_resumo(r) and "outro perfil" in O.texto_resumo(r)


def test_recalques_deformacoes_pontuais_links_e_atrito_vao_pelos_numeros_novos():
    """Regressão: recalques e deformações eram copiados com os números de nó/barra do modelo velho."""
    velho, n, (p1, viga, p2, _) = _modelo(PTS, [(0, 1), (1, 2), (3, 2), (2, 4)])
    M.definir_apoio(velho, n[0], M.APOIOS["Engaste"])
    velho.padroes["R"] = M.Padrao("R", 0.0)
    velho.padroes["R"].recalques.append((n[0], np.array([0, 0, -5.0, 0, 0, 0])))
    velho.padroes["R"].deformacoes.append((viga, 1e-4))
    velho.padroes["R"].pontos.append(CargaPonto(viga, np.array([0, 0, -1.0]), 1000.0, 500.0))
    velho.atrito = {n[3]: 0.3}
    velho.props_link["RIG"] = {"tipo": "Linear", "gdl": [True] * 6}
    velho.links[1] = {"i": n[0], "j": n[3], "prop": "RIG", "ang": 0.0}
    novo, m, fs = _modelo(PTS, [(1, 2), (0, 1), (3, 2)], ordem=[4, 2, 0, 3, 1])
    av = O.atualizar(velho, novo)
    (rj, U), = novo.padroes["R"].recalques
    assert rj == m[0] and U[2] == -5.0 and novo.padroes["R"].deformacoes == [(fs[0], 1e-4)]
    (c,) = novo.padroes["R"].pontos
    assert c.barra == fs[0] and c.dist == 1000.0
    assert novo.atrito == {m[3]: 0.3} and novo.links[1]["i"] == m[0] and novo.links[1]["j"] == m[3]
    assert novo.props_link["RIG"]["tipo"] == "Linear" and not any("carga" in a for a in av)


def test_combinacoes_e_casos_do_documento_ficam_e_os_do_modelo_ganham():
    velho, *_ = _modelo(PTS[:2], [(0, 1)])
    novo, *_ = _modelo(PTS[:2], [(0, 1)])
    M.definir_combinacao(velho, "C1", [("DEAD", 1.4)])
    novo.combos["C1"] = {"tipo": "Linear Add", "aco": None, "casos": [("DEAD", 1.0)]}
    novo.combos["SAP"] = {"tipo": "Linear Add", "aco": None, "casos": [("DEAD", 2.0)]}
    O.atualizar(velho, novo)
    assert novo.combos["C1"]["casos"] == [("DEAD", 1.4)] and "SAP" in novo.combos


def _grade(nx, ny, nz, passo=1500.0):
    pts = [(i * passo, j * passo, k * passo) for k in range(nz) for j in range(ny) for i in range(nx)]
    idx = {p: k for k, p in enumerate(pts)}
    bars = []
    for (x, y, z), k in idx.items():
        for d in ((passo, 0, 0), (0, passo, 0), (0, 0, passo)):
            q = (x + d[0], y + d[1], z + d[2])
            if q in idx:
                bars.append((k, idx[q]))
    return pts, bars


def _rapido(pts, bars, ordem, inverter=False):
    """Modelo grande montado direto nos dicionários (adicionar_no procura vizinho a cada nó)."""
    m = M.novo_modelo()
    _sec(m)
    ids = {k: n + 1 for n, k in enumerate(ordem)}
    m.juntas = {ids[k]: np.array(pts[k], float) for k in ordem}
    for f, (a, b) in enumerate(bars, 1):
        if inverter and f % 2:
            a, b = b, a
        m.barras[f] = dict(i=ids[a], j=ids[b], rel_i=(), rel_j=(), cardinal=10, secao="T")
    return m, ids


def test_desempenho_grade_de_3000_barras_atualiza_em_segundos():
    pts, bars = _grade(12, 12, 8)
    assert len(bars) >= 3000
    velho, iv = _rapido(pts, bars, list(range(len(pts))))
    velho.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    for f in velho.barras:
        velho.barras[f]["ang"] = 15.0
        M.carga_distribuida(velho, "LIVE", f, "Gravity", 1.0, 2.0)
        velho.padroes["LIVE"].pontos.append(CargaPonto(f, np.array([0, 0, -1.0]), 500.0, 100.0))
    for k, p in enumerate(pts):
        if p[2] == 0:
            velho.restricoes[iv[k]] = (True,) * 6
    rng = np.random.default_rng(1)
    novo, ino = _rapido(pts, bars, list(rng.permutation(len(pts))), inverter=True)
    t0 = time.perf_counter()
    r = {}
    av = O.atualizar(velho, novo, resumo=r)
    dt = time.perf_counter() - t0
    assert dt < 10.0, f"atualização levou {dt:.1f} s"
    assert av == [] and r["iguais"] == len(bars) and r["novas"] == r["removidas"] == r["cargas_nao_levadas"] == 0
    assert all(b["ang"] == 15.0 for b in novo.barras.values())
    assert len(novo.padroes["LIVE"].barras) == len(novo.padroes["LIVE"].pontos) == len(bars)
    assert len(novo.restricoes) == 144


def test_sap2000_marca_arquivo_de_projeto_e_vinculo_consigo(tmp_path):
    ext = tmp_path / "modelo.$2k"
    ext.write_text("File modelo.$2k was saved on m/d/yy at h:mm:ss\n\nEND TABLE DATA\n", encoding="utf-8")
    assert not O.e_projeto_openfrim(ext) and not O.e_projeto_openfrim(tmp_path / "nao_existe.$2k")
    assert O.arquivo_projeto(ext).name == "modelo - OpenFriM.$2k"
    m, *_ = _modelo(PTS[:2], [(0, 1)])
    O.registrar(m, ext, "sap2000")
    proj = M.escrever_s2k(m, O.arquivo_projeto(ext))
    assert O.e_projeto_openfrim(proj) and m.origem["tipo"] == "sap2000"
    assert O.arquivo_projeto(ext).name == "modelo - OpenFriM (2).$2k"      # já existe: não sobrescreve
    a1 = O.assinatura([(str(ext), "alterado")])
    ext.write_text("outro", encoding="utf-8")
    assert O.assinatura([(str(ext), "alterado")]) != a1
    M.escrever_s2k(m, ext)                                              # gravado por cima do documento: sem vínculo
    assert m.origem is None


def test_usar_perfis_do_arquivo_troca_o_perfil_e_mantem_material_fatores_e_cargas():
    """Botão "Usar perfis do arquivo" (16/dez): barras iguais ficam com o perfil do documento; o material da barra,
    os fatores (ângulo, modificadores, rótulas) e as cargas continuam os do modelo."""
    velho, n, (p1, viga, p2) = _modelo(PTS[:4], [(0, 1), (1, 2), (3, 2)])
    _sec(velho, "U", "A572", 60.3)                                      # o usuário trocou perfil e material da viga
    velho.barras[viga].update(secao="U", ang=30.0, mod={"I3Mod": 0.5})
    velho.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    M.carga_distribuida(velho, "LIVE", viga, "Gravity", 2.0)
    velho.titulos_vista = {("Modelo", ""): "Pórtico"}
    novo, m, fs = _modelo(PTS[:4], [(1, 2), (0, 1), (3, 2)], sec="D", ordem=[3, 2, 1, 0])
    vn = fs[0]
    r = {}
    O.atualizar(velho, novo, resumo=r, perfis_do_arquivo=True)
    bv = novo.barras[vn]
    assert bv["secao"] == "D" and bv["ang"] == 30.0 and bv["mod"] == {"I3Mod": 0.5}      # perfil do arquivo
    assert novo.secoes["D"]["Material"] == "A36" and "U" not in novo.secoes               # 2 barras A36 × 1 A572
    assert [c.barra for c in novo.padroes["LIVE"].barras] == [vn]
    assert r["perfil_do_arquivo"] and r["perfil_do_modelo"] == 3 and r["iguais"] == 3
    assert "perfil do arquivo" in O.texto_resumo(r) and novo.titulos_vista == {("Modelo", ""): "Pórtico"}
    sem = {}
    velho2, _, _ = _modelo(PTS[:4], [(0, 1), (1, 2), (3, 2)])
    _sec(velho2, "U", "A572", 60.3)
    for f in velho2.barras:
        velho2.barras[f]["secao"] = "U"                                 # todas A572 no modelo
    novo2, _, _ = _modelo(PTS[:4], [(1, 2), (0, 1), (3, 2)], sec="D")
    O.atualizar(velho2, novo2, resumo=sem, perfis_do_arquivo=True)
    assert sem["perfil_do_arquivo"] and novo2.secoes["D"]["Material"] == "A572" and novo2.materiais["A572"]["Fy"] == 345.0
