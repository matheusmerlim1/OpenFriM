"""Assinatura com senha: cadastrar, abrir com senha certa/errada, nada em claro no arquivo, trocar senha, apagar, fundo."""
import io

import numpy as np
import pytest
from PIL import Image

from nucleo import assinatura_senha as A


def _png(cor=(10, 10, 10), fundo=(235, 240, 245)):
    im = Image.new("RGB", (300, 120), fundo)
    a = np.asarray(im).copy()
    a[50:70, 40:260] = cor                     # "traço" de tinta
    buf = io.BytesIO()
    Image.fromarray(a).save(buf, "PNG")
    return buf.getvalue()


def test_cadastra_e_abre_com_senha(tmp_path):
    png = _png()
    A.salvar(png, "Fulano de Tal", "CREA-XX 123", "s3nh@", tmp_path)
    assert A.existe(tmp_path)
    d = A.carregar("s3nh@", tmp_path)
    assert d == {"png": png, "nome": "Fulano de Tal", "crea": "CREA-XX 123"}


def test_senha_errada_nao_abre(tmp_path):
    A.salvar(_png(), "Fulano", "CREA 1", "certa", tmp_path)
    with pytest.raises(A.SenhaErrada):
        A.carregar("errada", tmp_path, atraso=0)
    with pytest.raises(A.SenhaErrada):
        A.carregar("", tmp_path, atraso=0)


def test_arquivo_nao_tem_nada_em_claro(tmp_path):
    png = _png()
    arq = A.salvar(png, "Nome Muito Unico", "CREA-ZZ 987654", "x", tmp_path)
    bruto = arq.read_bytes()
    assert b"Nome Muito Unico" not in bruto and b"987654" not in bruto and b"PNG" not in bruto
    assert b"x" * 1 and b'"senha"' not in bruto
    assert arq.parent == tmp_path and arq.name == A.ARQUIVO


def test_cada_cadastro_tem_sal_proprio(tmp_path):
    a1 = A.salvar(_png(), "N", "C", "x", tmp_path / "a").read_text()
    a2 = A.salvar(_png(), "N", "C", "x", tmp_path / "b").read_text()
    assert a1 != a2


def test_trocar_senha(tmp_path):
    A.salvar(_png(), "N", "C", "velha", tmp_path)
    with pytest.raises(A.SenhaErrada):
        A.trocar_senha("outra", "nova", tmp_path)
    A.trocar_senha("velha", "nova", tmp_path)
    assert A.carregar("nova", tmp_path)["nome"] == "N"
    with pytest.raises(A.SenhaErrada):
        A.carregar("velha", tmp_path, atraso=0)


def test_apagar_pede_senha(tmp_path):
    A.salvar(_png(), "N", "C", "x", tmp_path)
    with pytest.raises(A.SenhaErrada):
        A.apagar("y", tmp_path)
    assert A.existe(tmp_path)
    A.apagar("x", tmp_path)
    assert not A.existe(tmp_path)
    with pytest.raises(A.SemAssinatura):
        A.carregar("x", tmp_path)


def test_senha_vazia_nao_cadastra(tmp_path):
    with pytest.raises(ValueError):
        A.salvar(_png(), "N", "C", "", tmp_path)


def test_limpar_fundo_deixa_transparente_e_recorta():
    out = Image.open(io.BytesIO(A.limpar_fundo(_png())))
    assert out.mode == "RGBA"
    a = np.asarray(out)
    assert out.width < 300 and out.height < 120          # recortado na tinta (+ margem)
    assert a[..., 3].max() == 255                          # tinta opaca
    assert a[0, 0, 3] == 0                                 # papel transparente


def test_girar_90():
    im = Image.open(io.BytesIO(A.girar(_png(), 90)))
    assert im.size == (120, 300)


def test_impressao_sem_senha_sai_sem_assinatura(tmp_path):
    A.salvar(_png(), "N", "C", "certa", tmp_path)
    assert A.para_impressao("", tmp_path) is None              # sem senha: imprime sem assinatura
    assert A.para_impressao(None, tmp_path) is None
    assert A.para_impressao("errada", tmp_path, atraso=0) is None
    assert A.para_impressao("certa", tmp_path)["nome"] == "N"
    assert A.para_impressao("certa", tmp_path / "vazio") is None   # sem cadastro: também não bloqueia


@pytest.mark.parametrize("conteudo", ["{quebrado", "{}", '{"sal": "!!", "nonce": "AA==", "dados": "AA=="}', "[]"])
def test_arquivo_corrompido_nao_bloqueia_impressao(tmp_path, conteudo):
    """erros-44: assinatura.ofs corrompido (JSON quebrado, campo faltando, base64 inválido) → o PDF sai sem
    assinatura (None), nunca uma exceção que interrompa a exportação."""
    A.salvar(_png(), "N", "C", "x", tmp_path)
    (tmp_path / A.ARQUIVO).write_text(conteudo, encoding="utf-8")
    assert A.para_impressao("x", tmp_path, atraso=0) is None


def test_pasta_pela_variavel_de_ambiente(tmp_path, monkeypatch):
    """erros-44: OPENFRIM_ASSINATURA aponta a pasta (os testes nunca tocam a assinatura real do usuário)."""
    monkeypatch.setenv("OPENFRIM_ASSINATURA", str(tmp_path / "alt"))
    assert A.pasta_padrao() == tmp_path / "alt" and not A.existe()
    A.salvar(_png(), "N", "C", "x")
    assert (tmp_path / "alt" / A.ARQUIVO).is_file() and A.para_impressao("x")["nome"] == "N"
