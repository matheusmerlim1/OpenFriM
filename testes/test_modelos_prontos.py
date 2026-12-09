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
    assert not validar(m) and m.barras and m.restricoes and "COMB1" in m.combos
    rod, = analisar(j, ["COMB1"])
    R = j.proj.reacoes(rod)
    F = resultantes_padrao(m, "DEAD") + (resultantes_padrao(m, "LIVE") if "LIVE" in m.padroes else 0)
    assert sum(r["F3"] for r in R) == pytest.approx(-F[2], rel=1e-6)
    assert sum(r["F1"] for r in R) == pytest.approx(-F[0], abs=1e-6)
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
    assert len(j.proj.sap.barras) == 32 and j.cfg.value("novo/ultimo") == "galpao"


def test_escada_degraus_e_cargas():
    """3,0 m com espelho máx. 0,19 → 16 degraus (espelho 0,1875 m); piso = 4,2/16. LIVE = q × largura × (projeção −
    meio piso no chão + patamar); guarda-corpo como peso nas longarinas, sem barra própria."""
    m = MP.gerar("escada", {"altura": 3.0, "projecao": 4.2, "espelho_max": 0.19, "largura": 0.9, "patamar": 0,
                            "q": 3.0, "piso": 0, "guarda_corpo": 0})
    degraus = [b for b in m.barras.values() if b["secao"] == "C100X6.7"]
    assert len(degraus) == 16
    zs = sorted({round(m.juntas[b["i"]][2], 3) for b in degraus})
    assert np.diff(zs) == pytest.approx(187.5) and max(zs) == pytest.approx(3000)
    piso = 4200 / 16
    assert resultantes_padrao(m, "LIVE")[2] == pytest.approx(-3.0 * 0.9 * (4200 - piso / 2) / 1e3)
    com = MP.gerar("escada", {"patamar": 1.2, "q": 3.0, "piso": 0, "guarda_corpo": 0.3})
    assert resultantes_padrao(com, "LIVE")[2] - resultantes_padrao(m, "LIVE")[2] == pytest.approx(-3 * 0.9 * 1.2, rel=1e-6)
    longs = [f for f, b in com.barras.items() if b["secao"] == "C200X17.1"]
    gc = sum(c.trechos[0][1] - c.trechos[0][0] for c in com.padroes["DEAD"].barras) / 1e3
    assert len({c.barra for c in com.padroes["DEAD"].barras}) == len(longs) and gc > 2 * 5.1


def test_plataforma_secundarias_e_area():
    m = MP.gerar("plataforma", {"comprimento": 6, "largura": 4, "vaos_x": 2, "vaos_y": 1, "espacamento": 1.0,
                                "q": 5.0, "piso": 0.5, "guarda_corpo": 0, "contraventamento": False})
    sec = [b for b in m.barras.values() if b["secao"] == "W150X13"]
    assert len(sec) == 4 and all(b["rel_i"] and b["rel_j"] for b in sec)   # 3 m por vão em vigas a 1 m: 2 por vão
    assert resultantes_padrao(m, "LIVE")[2] == pytest.approx(-5.0 * 24)
    pp = MP.gerar("plataforma", {"comprimento": 6, "largura": 4, "vaos_x": 2, "vaos_y": 1, "espacamento": 1.0,
                                 "q": 5.0, "piso": 0.0, "guarda_corpo": 0, "contraventamento": False})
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
