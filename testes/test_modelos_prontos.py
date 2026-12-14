"""Novo › modelo pronto (como o New Model do SAP2000): cada modelo gera nós, barras, apoios e cargas e roda direto —
reações somam as cargas (peso próprio + LIVE) e a geometria bate com as dimensões pedidas."""
import numpy as np
import pytest

from testes.test_simulacoes import analisar, app, j  # noqa: F401
from nucleo import modelos_prontos as MP
from nucleo.memoria_mc import resultantes_padrao
from nucleo.modelador import validar


@pytest.mark.parametrize("chave", [x.chave for x in MP.MODELOS if x.gerar])
def test_cada_modelo_pronto_roda_e_equilibra(j, chave):
    j.novo(chave)
    m = j.proj.sap
    assert not validar(m) and m.barras and m.restricoes and m.combos
    from nucleo.conversor_sap import expandir
    for c in m.combos:
        rod, = analisar(j, [c])
        R = j.proj.reacoes(rod)
        F = sum(f * resultantes_padrao(m, p) for p, f in expandir(m, c))
        for k, g in enumerate(("F1", "F2", "F3")):
            assert sum(r[g] for r in R) == pytest.approx(-F[k], rel=1e-6, abs=1e-6), (c, g)
    assert j.modificado                                               # ainda não foi salvo


def test_dimensoes_do_predio():
    m = MP.gerar("predio", {"vaos_x": 3, "vao_x": 5, "vaos_y": 2, "vao_y": 4, "pavimentos": 4, "pe_direito": 3.2,
                            "pilar": "W200X35.9"})
    P = np.array(list(m.juntas.values()))
    assert P.max(0) == pytest.approx([15000, 8000, 12800])
    assert len(m.juntas) == 4 * 3 * 5                                   # (3+1)(2+1) pilares × 5 níveis
    pil = [b for b in m.barras.values() if m.juntas[b["i"]][2] != m.juntas[b["j"]][2]]
    assert len(pil) == 12 * 4 and {b["secao"] for b in pil} == {"W200X35.9"}
    assert len(m.restricoes) == 12 and all(all(r) for r in m.restricoes.values())


def test_trelica_pratt_diagonais_e_rotulas():
    m = MP.gerar("trelica", {"tipo": "Pratt", "paineis": 4, "painel": 3, "altura": 2})
    alma = [b for b in m.barras.values() if b["rel_i"]]
    assert len(alma) == 5 + 4 and all(b["rel_j"] for b in alma)
    # Pratt: diagonais descem em direção ao centro (topo mais perto das pontas)
    for b in alma:
        a, c = m.juntas[b["i"]], m.juntas[b["j"]]
        if a[0] != c[0]:
            topo, base = (a, c) if a[2] > c[2] else (c, a)
            assert abs(topo[0] - 6000) > abs(base[0] - 6000)
    assert MP.gerar("trelica", {"tipo": "Howe"}) is not None


def test_perfil_invalido_e_branco():
    with pytest.raises(ValueError, match="catálogo"):
        MP.gerar("portico", {"pilar": "XYZ999"})
    assert MP.gerar("branco") is None


def test_dialogo_novo(j):
    from interface.novo_modelo_ui import DialogoNovo
    d = DialogoNovo(j, "portico")
    assert d.modelo().chave == "portico" and d.previa.m is not None and d.bt_ok.isEnabled()
    d.campos["vaos"].setValue(4)
    assert len(d.previa.m.barras) == 5 * 2 + 4 * 2                     # 5 pilares × 2 pav. + 4 vigas × 2
    d.campos["viga"].setText("w310x38.7")                              # minúsculas: acha no catálogo
    assert d.valores()["viga"] == "W310X38.7" and d.bt_ok.isEnabled()
    d.campos["viga"].setText("nao-existe")
    assert not d.bt_ok.isEnabled() and "catálogo" in d.lb_erro.text()
    d.lista.setCurrentRow(0)                                            # em branco
    assert d.previa.m is None and d.bt_ok.isEnabled() and d.form.rowCount() == 0
    d.lista.setCurrentRow([x.chave for x in MP.MODELOS].index("predio"))
    d.campos["contraventamento"].setChecked(True)
    assert d.valores()["diagonal"] == "HSS101.6X6.4"
    d.grab()                                                            # desenha a prévia sem erro


def test_menu_novo_abre_o_assistente(j, monkeypatch):
    from interface import novo_modelo_ui
    monkeypatch.setattr(novo_modelo_ui.DialogoNovo, "exec", lambda self: (
        self.lista.setCurrentRow([x.chave for x in MP.MODELOS].index("galpao")), 1)[1])
    j.novo_assistente()
    assert len(j.proj.sap.barras) == 48 and j.cfg.value("novo/ultimo") == "galpao"   # 32 + 16 diagonais


def test_escada_degraus_e_cargas():
    """3,0 m com espelho máx. 0,19 → 16 degraus (espelho 0,1875 m); piso = 4,2/16. LIVE = q × largura × (projeção −
    meio piso no chão + patamar); guarda-corpo como peso nas longarinas, sem barra própria."""
    m = MP.gerar("escada", {"altura": 3.0, "projecao": 4.2, "espelho_max": 0.19, "largura": 0.9, "patamar": 0,
                            "norma": MP.MANUAL, "q": 3.0, "piso": 0, "guarda_corpo": 0})
    degraus = [b for b in m.barras.values() if b["secao"] == "C100X6.7"]
    assert len(degraus) == 16
    zs = sorted({round(m.juntas[b["i"]][2], 3) for b in degraus})
    assert np.diff(zs) == pytest.approx(187.5) and max(zs) == pytest.approx(3000)
    piso = 4200 / 16
    assert resultantes_padrao(m, "LIVE")[2] == pytest.approx(-3.0 * 0.9 * (4200 - piso / 2) / 1e3)
    com = MP.gerar("escada", {"patamar": 1.2, "norma": MP.MANUAL, "q": 3.0, "piso": 0, "guarda_corpo": 0.3})
    assert resultantes_padrao(com, "LIVE")[2] - resultantes_padrao(m, "LIVE")[2] == pytest.approx(-3 * 0.9 * 1.2, rel=1e-6)
    longs = [f for f, b in com.barras.items() if b["secao"] == "C200X17.1"]
    gc = sum(c.trechos[0][1] - c.trechos[0][0] for c in com.padroes["DEAD"].barras) / 1e3
    assert len({c.barra for c in com.padroes["DEAD"].barras}) == len(longs) and gc > 2 * 5.1


def test_plataforma_secundarias_e_area():
    m = MP.gerar("plataforma", {"comprimento": 6, "largura": 4, "vaos_x": 2, "vaos_y": 1, "espacamento": 1.0,
                                "norma": MP.MANUAL, "q": 5.0, "piso": 0.5, "guarda_corpo": 0,
                                "contraventamento": False})
    sec = [b for b in m.barras.values() if b["secao"] == "W150X13"]
    assert len(sec) == 4 and all(b["rel_i"] and b["rel_j"] for b in sec)   # 3 m por vão em vigas a 1 m: 2 por vão
    assert resultantes_padrao(m, "LIVE")[2] == pytest.approx(-5.0 * 24)
    pp = MP.gerar("plataforma", {"comprimento": 6, "largura": 4, "vaos_x": 2, "vaos_y": 1, "espacamento": 1.0,
                                 "norma": MP.MANUAL, "q": 5.0, "piso": 0.0, "guarda_corpo": 0,
                                 "contraventamento": False})
    assert resultantes_padrao(m, "DEAD")[2] - resultantes_padrao(pp, "DEAD")[2] == pytest.approx(-0.5 * 24)
    assert len(m.restricoes) == 6


def test_perfis_padrao_estao_no_catalogo_proprio():
    """Regressão (09/dez): o contraventamento vinha com cantoneira L_ANGLE_… da biblioteca do SOLIDWORKS desta
    máquina — que não existe em outros computadores (nem nos testes). Os padrões têm de estar no catálogo próprio."""
    from nucleo.modelador import catalogo_proprio
    c = catalogo_proprio()
    for x in MP.MODELOS:
        for p in x.params:
            if p.tipo == "perfil":
                assert p.padrao in c, (x.chave, p.padrao)


def test_sobrecarga_pela_norma_da_nome_ao_padrao():
    """Pedido de 09/dez: modelos prontos já com a carga da norma, e o padrão de carga com o nome da norma."""
    g = MP.gerar("galpao", {"vao": 15, "altura": 6, "flecha_cobertura": 1.5, "porticos": 5, "espacamento": 6})
    assert "SC_NBR8800-B5.1" in g.padroes and g.combos["COMB1"]["casos"] == [("DEAD", 1.0), ("SC_NBR8800-B5.1", 1.0)]
    assert resultantes_padrao(g, "SC_NBR8800-B5.1")[2] == pytest.approx(-0.25 * 15 * 24)   # projeção horizontal
    p = MP.gerar("plataforma", {"norma": next(k for k in MP.NORMAS_PLATAFORMA if "Tab.1 g" in k),
                                "comprimento": 6, "largura": 4})
    assert resultantes_padrao(p, "SC_DNV-C101-g")[2] == pytest.approx(-0.8 * 9.80665 * 24)
    assert resultantes_padrao(p, "PC_DNV-C101-g")[2] == pytest.approx(-0.8 * 9.80665)
    assert set(p.combos) == {"COMB1", "COMB2"}
    e = MP.gerar("escada")
    assert {"SC_ISO14122-3-5,0", "PC_ISO14122-3"} <= set(e.padroes)
    assert resultantes_padrao(e, "PC_ISO14122-3")[2] == pytest.approx(-1.5)
    man = MP.gerar("passarela", {"norma": MP.MANUAL, "q": 3.0})
    assert "LIVE" in man.padroes and not any(k.startswith("SC_") for k in man.padroes)


def test_escada_marinheiro():
    m = MP.gerar("marinheiro", {"altura": 6.0, "passo": 0.3, "largura": 0.45, "suportes": 2.0})
    redondos = [b for b in m.barras.values() if b["secao"].startswith("RD")]
    assert len(redondos) == 20                                          # 0,3 a 6,0 m
    assert m.secoes["BC64X12.5"]["Area"] == pytest.approx(64 * 12.5)
    assert m.secoes["RD22"]["Area"] == pytest.approx(np.pi * 22 ** 2 / 4)
    assert resultantes_padrao(m, "PC_ABS-ERGO")[2] == pytest.approx(-90 * 9.80665 / 1e3)
    paredes = [j_ for j_, r in m.restricoes.items() if all(r)]
    assert len(paredes) == 2 * 3                                        # suportes a 2, 4 e 6 m, nos 2 montantes


def test_passarela_apoiada_na_estrutura_ou_em_pilares():
    a = MP.gerar("passarela", {"vaos": 2, "vao": 6, "largura": 1.2, "altura": 0, "espacamento": 1})
    assert len(a.restricoes) == 6 and sum(r[0] for r in a.restricoes.values()) == 2   # só um par fixo em X
    assert resultantes_padrao(a, "SC_ISO14122-2")[2] == pytest.approx(-2.0 * 12 * 1.2)
    b = MP.gerar("passarela", {"vaos": 2, "altura": 3})
    assert len([x for x in b.barras.values() if x["secao"] == "W150X22.5"]) == 6


def test_pipe_rack_cargas_da_n2891():
    """Categoria II (pl = 3,0·a), a = b = 6 m, 5 pórticos × 2 níveis, 8 tubos (fs = 0,5): pl = 18 kN/m,
    Pc = 0,20·pl·b = 21,6 kN, Rv = 0,2·pl·b = 21,6 kN; atrito ph = fs·0,3·pl, Ph = 0,3·Pc, Fh = fs·0,3·pl·b + 0,3·Pc,
    Rh = 0,3·Rv."""
    m = MP.gerar("piperack", {"porticos": 5, "a": 6, "b": 6, "niveis": 2, "ntubos": 8,
                              "categoria": "II — 5 a 7,5 pol (pl = 3,0·a)"})
    pl, Pc, Rv, fs = 18.0, 21.6, 21.6, 0.5
    assert MP.fs_n2891(3) == 1.0 and MP.fs_n2891(4) == 0.75 and MP.fs_n2891(8) == 0.5
    assert resultantes_padrao(m, "PO_N-2891")[2] == pytest.approx(-(10 * (pl * 6 + Pc) + 16 * Rv))
    Fx, Fy, _ = resultantes_padrao(m, "PAH_N-2891")
    assert Fx == pytest.approx(10 * (fs * 0.3 * pl * 6 + 0.3 * Pc) + 16 * 0.3 * Rv)
    assert Fy == pytest.approx(10 * (fs * 0.3 * pl * 6 + 0.3 * Pc))
    assert m.combos["N2891_1"]["casos"] == [("DEAD", 1.4), ("PO_N-2891", 1.4), ("PAH_N-2891", 1.4)]
    long_ = [b for b in m.barras.values() if b["secao"] == "W200X26.6"]
    assert len(long_) == 16 and all(b["rel_i"] for b in long_)          # rotuladas: o contraventamento trava


def test_verificacao_pula_secao_sem_norma(j):
    """Regressão (09/dez): barra chata (Shape Rectangular) quebrava a verificação (ZeroDivisionError em
    flexao_fraca). Seções fora de I/U/tubo são analisadas mas não verificadas (o aviso da leitura já dizia isso)."""
    j.novo("marinheiro")
    r = j.proj.verificar_aisc("1a", True, "interno")
    secoes = {x["secao"] for x in r.values()}
    assert "RD22" in secoes and not any(s.startswith("BC") for s in secoes)
    assert all(np.isfinite(x["razao"]) for x in r.values())
    j.novo("piperack")
    r = j.proj.verificar_aisc("1a", True, "interno")
    assert set(r) == set(j.proj.sap.barras) and max(x["razao"] for x in r.values()) > 0


def test_previa_gira_com_o_mouse(j):
    """Pedido de 09/dez: a prévia do Novo gira (arrastar), aproxima (roda) e volta à vista inicial (duplo clique);
    o ângulo fica quando os valores mudam."""
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from interface.novo_modelo_ui import DialogoNovo
    d = DialogoNovo(j, "plataforma")
    pv = d.previa
    antes = pv._proj((1000.0, 0, 0)).copy()
    ev = lambda t, x, y, b: QMouseEvent(t, QPointF(x, y), QPointF(x, y), b, b, Qt.NoModifier)  # noqa: E731
    from PySide6.QtCore import QEvent
    pv.mousePressEvent(ev(QEvent.MouseButtonPress, 100, 100, Qt.LeftButton))
    pv.mouseMoveEvent(ev(QEvent.MouseMove, 160, 120, Qt.LeftButton))
    pv.mouseReleaseEvent(ev(QEvent.MouseButtonRelease, 160, 120, Qt.LeftButton))
    assert (pv.giro - pv.GIRO0 - 30) % 360 == pytest.approx(0) and pv.incl == pytest.approx(pv.INCL0 + 10)
    assert not np.allclose(pv._proj((1000.0, 0, 0)), antes)
    pv.girar(0, 500)
    assert pv.incl == 89.0                                               # não vira de cabeça para baixo
    d.campos["comprimento"].setValue(8)                                   # mudar valor mantém o ângulo
    assert pv.incl == 89.0
    pv.grab()
    pv.mouseDoubleClickEvent(None)
    assert (pv.giro, pv.incl, pv.zoom) == (pv.GIRO0, pv.INCL0, 1.0)
    # carga manual só vale com a opção "Manual"
    assert not d.campos["q"].isEnabled()
    d.campos["norma"].marcar([MP.MANUAL])
    assert d.campos["q"].isEnabled()


def test_galpao_contraventado_nao_e_mecanismo(tmp_path):
    """Sem contraventamento (base e terças rotuladas) o galpão desliza na direção longitudinal: flambagem com fator 0
    no interno e matriz singular no Code_Aster (14/dez). Com o X nas paredes e na cobertura, a terça da cumeeira é que
    flamba (λ ≈ 1,5)."""
    from nucleo import modelador as M
    from nucleo.projeto import Projeto
    from nucleo.solver import flambagem_elastica

    def lam(**v):
        pj = Projeto.abrir(M.escrever_s2k(MP.gerar("galpao", v), tmp_path / f"g{len(v)}.$2k"), tmp_path / "t")
        return flambagem_elastica(pj.malha(pj.combos[0])[0])[0][0]
    assert lam(contraventamento=False) < 1e-6
    assert lam() == pytest.approx(1.496, rel=0.01)


def test_varios_casos_de_sobrecarga_marcados_viram_um_padrao_e_uma_combinacao_cada():
    """Pedido de 14/dez: mostrar todos os casos das normas e o usuário marcar um ou vários."""
    rot = {k: next(r for r in MP.NORMAS_PLATAFORMA if k in r) for k in ("ISO 14122-2", "N-0279 (3.1.2.2 a)", "Tab.1 a)")}
    p = MP.gerar("plataforma", {"norma": list(rot.values()), "comprimento": 6, "largura": 4})
    assert {"SC_ISO14122-2", "PC_ISO14122-2", "SC_N0279-a", "SC_DNV-C101-a", "PC_DNV-C101-a"} <= set(p.padroes)
    assert resultantes_padrao(p, "SC_N0279-a")[2] == pytest.approx(-2.5 * 24)
    assert resultantes_padrao(p, "SC_DNV-C101-a")[2] == pytest.approx(-1.2 * 9.80665 * 24)
    assert resultantes_padrao(p, "PC_DNV-C101-a")[2] == pytest.approx(-1.8 * 9.80665)
    casos = sorted(tuple(c["casos"]) for c in p.combos.values())
    assert len(casos) == 5 and all(c[0] == ("DEAD", 1.0) and len(c) == 2 for c in casos)
    vazio = MP.gerar("plataforma", {"norma": []})                       # nada marcado: só o peso próprio
    assert [c["casos"] for c in vazio.combos.values()] == [[("DEAD", 1.0)]]


def test_todo_caso_de_toda_norma_gera_e_cita_o_item():
    for mod in MP.MODELOS:
        for prm in mod.params:
            if prm.tipo != "multi":
                continue
            assert set(prm.padrao) <= set(prm.opcoes) and MP.MANUAL in prm.opcoes
            for o in prm.opcoes:
                assert o == MP.MANUAL or ("(" in o and ")" in o and "—" in o), o     # norma (item) — valor
                m = MP.gerar(mod.chave, {"norma": [o], "q": 1.0, "P": 1.0})
                assert len(m.combos) >= 1
