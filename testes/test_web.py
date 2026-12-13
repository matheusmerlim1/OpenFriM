"""Ponte da versão web (nucleo/web.py): o que o navegador chama, com JSON estrito de ida e volta."""
import json

import pytest

from nucleo import opensees as O
from nucleo import web as W


def _ler(txt):
    def recusa(c):
        raise AssertionError(f"{c} não é JSON válido no navegador")
    return json.loads(txt, parse_constant=recusa)


INICIO = _ler(W.inicio())
# com os valores padrão: galpão sem contraventamento longitudinal (mecanismo) e pipe rack com a diagonal esbelta
INSTAVEIS = ("galpao", "piperack")
CHAVES = [m["chave"] for m in INICIO["modelos"]]


@pytest.mark.parametrize("chave", CHAVES)
def test_todo_modelo_roda_no_tamanho_do_navegador(chave):
    c = _ler(W.gerar(chave, "{}"))
    combo = c["combos"][0]["nome"]
    for a in ("1a", "2a"):
        if a == "2a" and chave in INSTAVEIS:
            with pytest.raises(ValueError, match="crítica"):
                W.analisar(combo, a)
            continue
        r = _ler(W.analisar(combo, a))
        assert len(r["desloc"]) == len(r["pontos"]) and set(r["esforcos"]) == set(c["barras"]) and r["reacoes"]
    v = _ler(W.verificar("AISC 360-16", "ASD", "1a"))
    assert v["barras"] or v["avisos"]


@pytest.mark.skipif(not O.OPENSEES.exists(), reason="OpenSees.exe não instalado")
@pytest.mark.parametrize("chave", CHAVES)
def test_flambagem_interna_igual_a_do_opensees(chave, tmp_path):
    c = _ler(W.gerar(chave, "{}"))
    combo = c["combos"][0]["nome"]
    W._proj.pasta_trabalho = tmp_path
    try:
        lam = W._proj.rodar(combo, "flamb", "interno").final.fator_carga
    except RuntimeError:
        pytest.skip("nada comprimido neste modelo")
    ref = W._proj.rodar(combo, "flamb", "opensees").final.fator_carga
    if chave == "galpao":
        assert lam < 1e-3 and ref < 1e-3                  # mecanismo nos dois
    elif chave == "piperack":
        assert lam < 1 and ref < 1                        # K_T do OpenSees tirada acima da crítica: só o sinal
    else:                                                 # PDelta sem P-δ no elemento: até 12/π² acima do exato
        assert 0.99 < ref / lam < 12 / 3.1415 ** 2 + 0.01


def test_normas_todas_verificam_e_nao_mexem_no_modelo():
    c = _ler(W.gerar("portico", "{}"))
    for nome, n in INICIO["normas"].items():
        v = _ler(W.verificar(nome, n["metodos"][0], "1a"))
        assert v["barras"] and all(b["razao"] > 0 for b in v["barras"].values())
    assert _ler(W.cena())["combos"] == c["combos"]


def test_trocar_perfil_descarta_resultados():
    c = _ler(W.gerar("viga", "{}"))
    W.analisar(c["combos"][0]["nome"], "1a")
    f = next(iter(c["barras"]))
    d = _ler(W.trocar_perfil(json.dumps([f]), "w410x60"))
    assert d["barras"][f]["secao"].startswith("W410X60") and not W._proj.rodadas
    with pytest.raises(ValueError, match="catálogo"):
        W.trocar_perfil(json.dumps([f]), "XPTO")


def test_acima_da_carga_critica_recusa_a_2a_ordem():
    c = _ler(W.gerar("portico", json.dumps({"q": 9000})))
    with pytest.raises(ValueError, match="crítica"):
        W.analisar(c["combos"][0]["nome"], "2a")


def test_abre_s2k_e_recusa_outros_formatos(tmp_path):
    from nucleo.modelador import escrever_s2k
    W.gerar("viga", "{}")
    escrever_s2k(W._proj.sap, tmp_path / "m.$2k")
    n = len(W._proj.sap.barras)
    c = _ler(W.abrir("m.$2k", (tmp_path / "m.$2k").read_bytes()))
    assert len(c["barras"]) == n
    with pytest.raises(ValueError, match="programa instalado"):
        W.abrir("m.sdb", b"")


def test_pacote_da_versao_web_em_dia():
    """docs/app/nucleo.zip tem de ser o núcleo atual (rodar ferramentas/gerar_web.py)."""
    import importlib.util
    import io
    import zipfile
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1]
    esp = importlib.util.spec_from_file_location("gerar_web", raiz / "ferramentas" / "gerar_web.py")
    g = importlib.util.module_from_spec(esp)
    esp.loader.exec_module(g)
    z = zipfile.ZipFile(io.BytesIO((g.APP / "nucleo.zip").read_bytes()))
    assert {n: z.read(n) for n in z.namelist()} == g.arquivos()
    assert f"?v={g.versao()}" in (g.APP / "index.html").read_text(encoding="utf-8")
