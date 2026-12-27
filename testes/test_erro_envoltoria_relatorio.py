"""Erros-24: relatório (Word, SMath, PowerPoint) com a envoltória marcada para o aço (erros-23, passos Max/Min).

Pórtico testes/bateria_sap_erros23.envoltoria(): ENV = envoltória de C1..C4, a única marcada para o aço; as três
barras são governadas por "ENV Min" (razões = SAP2000 26, test_erro_envoltoria_sap). Antes:
- o relatório mostrava "ENV Min" em todas as tabelas e no passo a passo sem dizer o que era — a tabela de combinações
  só listava C1..C4; agora tem a linha da envoltória e o passo a passo explica o passo (maior/menor esforço de cada
  componente entre C1..C4, não concomitantes, como o SAP2000);
- _servico_antes só via combinações LINEARES marcadas: com a envoltória as ELS do Anexo C entravam depois da
  verificação e a memória seguinte não achava a verificação no cache;
- o painel Barra selecionada caía na 1ª rodada qualquer (C5, fora da envoltória) — agora uma combinação envolvida."""
import re
import zipfile

import pytest

from testes import test_simulacoes as _sim

app = _sim.app                                       # fixture da aplicação Qt (offscreen)

MEMBROS = "C1, C2, C3, C4"


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros23 import envoltoria
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(escrever_s2k(envoltoria(), tmp_path / "m.$2k", limpo=True), tmp_path / "p"))
    j.vista.ren_win.SetSize(1000, 700)
    yield j
    j.modificado = False
    j.close()


def _rodar(j, combos):
    rods = j._rodar_varias(list(combos), "1a", "interno")
    assert not [r for r in rods if isinstance(r, tuple)]
    j._rodaram(rods)


def _texto_zip(arq, prefixo) -> str:
    with zipfile.ZipFile(arq) as z:
        x = " ".join(z.read(n).decode("utf-8") for n in z.namelist() if n.startswith(prefixo) and n.endswith(".xml"))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))


def test_do_passo_e_textos():
    from nucleo.normas import envoltoria_aco as EA
    from testes.bateria_sap_erros23 import envoltoria
    m = envoltoria()
    assert EA.do_passo(m, "ENV Min") == ("ENV", "Min", ["C1", "C2", "C3", "C4"])
    assert EA.do_passo(m, "C1") is None and EA.do_passo(m, "C1 Max") is None and EA.do_passo(m, None) is None
    assert "maior valor" in EA.texto_passo(m, "ENV Max") and "menor valor" in EA.texto_passo(m, "ENV Min")
    assert EA.texto_passo(m, "C1") == ""
    tab = EA.linhas_tabela(m, ["C1", "C2", "C3", "C4", "C5"])
    assert tab == [["ENV", f"Envoltória (passos Max e Min) de {MEMBROS}"]]
    m.combos["ENV"]["aco"] = None                       # envoltória não marcada: o passo ainda é explicado
    assert EA.do_passo(m, "ENV Max")[2] == ["C1", "C2", "C3", "C4"] and EA.linhas_tabela(m, ["C1"]) == []


def test_word_smath_pptx_explicam_a_envoltoria(j, tmp_path):
    _rodar(j, ["C1", "C2", "C3", "C4", "C5"])
    dados = {"numero": "MC-1", "titulo": "Env", "verificar": True, "limite_flecha": 300}
    feitos = j.gerar_relatorio({"word": tmp_path / "mc.docx", "smath": tmp_path / "mc.sm",
                                "pptx": tmp_path / "a.pptx"}, ["C1", "C2", "C3", "C4"], ["Deformada"], dados)
    assert {f: r["combo"] for f, r in j.aisc.items()} == {1: "ENV Min", 2: "ENV Min", 3: "ENV Min"}
    w = _texto_zip(feitos["word"], "word/document")
    assert f"ENV Envoltória (passos Max e Min) de {MEMBROS}" in w
    passo = f"ENV Min: passo Min da envoltória ENV — menor valor de cada esforço (P, V2, V3, T, M2, M3) entre {MEMBROS}"
    assert w.count(passo) >= 2, w.count(passo)           # um por barra desenvolvida (a pior de cada seção)
    sm = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", feitos["smath"].read_text(encoding="utf-8")))
    assert passo in sm
    assert passo in _texto_zip(feitos["pptx"], "ppt/slides/slide")


def test_els_antes_da_verificacao_com_so_a_envoltoria_marcada(j):
    assert j.proj.sap.combos["ENV"]["aco"] == "Strength"
    assert not any(k.startswith("ELS") for k in j.proj.sap.combos)
    antes = j.proj.combos_aco()
    j._servico_antes({"criterio_flecha": "anexo_c"})
    assert any(k.startswith("ELS") for k in j.proj.sap.combos)     # antes: só depois da verificação
    assert j.proj.combos_aco() == antes == ["C1", "C2", "C3", "C4"]


def test_painel_da_barra_usa_combinacao_da_envoltoria(j, monkeypatch):
    from interface.janela.rodada_barra import rodada_da_barra
    _rodar(j, ["C5", "C3"])
    rods = j.proj.rodadas
    for k in sorted(rods, key=lambda k: k[0] != "C5"):  # C5 (fora da envoltória) é a 1ª rodada
        rods[k] = rods.pop(k)
    j.aisc = {3: {"combo": "ENV Min"}}
    monkeypatch.setattr(j, "rodada", lambda: None)     # vista Razão (norma): sem combinação escolhida em cima
    rod, passo = rodada_da_barra(j, 3)
    assert (rod.combo, passo) == ("C3", -1)            # antes: a 1ª rodada qualquer (C5, fora da envoltória)


@pytest.mark.parametrize("cod, marca", [("en", "Min step of envelope ENV"), ("es", "paso Min de la envolvente ENV")])
def test_textos_da_envoltoria_traduzidos(cod, marca):
    from nucleo import idioma as I
    from nucleo.normas import envoltoria_aco as EA
    from testes.bateria_sap_erros23 import envoltoria
    m = envoltoria()
    try:
        I.definir(cod)
        assert marca in I.texto(EA.texto_passo(m, "ENV Min"))
        assert "Max" in I.texto(EA.linhas_tabela(m, ["C1", "C2", "C3", "C4"])[0][1])
        assert "Envoltória" not in I.texto(EA.linhas_tabela(m, ["C1", "C2", "C3", "C4"])[0][1])
    finally:
        I.definir("pt")
