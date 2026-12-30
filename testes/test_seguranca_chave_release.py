"""Chave pública REAL do release (nucleo/seguranca/chave_publica.py).

- é uma chave Ed25519 válida (32 bytes, ponto da curva);
- é a mesma do arquivo público ~/.openfrim-dev/release_ed25519.pub.pem do mantenedor (pulado fora da máquina dele);
- o fluxo assinar → conferir funciona com um par de TESTE gerado aqui (a privada real nunca é lida pelos testes)
  e uma assinatura de teste NÃO passa com a chave real embutida."""
import base64
from pathlib import Path

import pytest

from nucleo.seguranca import ed25519 as E
from nucleo.seguranca import release as REL
from nucleo.seguranca.chave_publica import CHAVE_PUBLICA

ARQ_PUB = Path.home() / ".openfrim-dev" / "release_ed25519.pub.pem"
_SPKI_ED25519 = bytes.fromhex("302a300506032b6570032100")   # cabeçalho DER do SubjectPublicKeyInfo Ed25519


def _raw_do_pem(texto: str) -> bytes:
    der = base64.b64decode("".join(l for l in texto.splitlines() if l and not l.startswith("-----")))
    assert len(der) == 44 and der[:12] == _SPKI_ED25519
    return der[12:]


def test_chave_embutida_valida_e_ativa():
    k = REL.chave_publica()
    assert k is not None and len(k) == 32
    assert E._descomprimir(k) is not None, "não é um ponto da curva Ed25519"


@pytest.mark.skipif(not ARQ_PUB.is_file(), reason="arquivo público da chave só existe na máquina do mantenedor")
def test_chave_embutida_e_a_do_arquivo_pub():
    assert base64.b64decode(CHAVE_PUBLICA) == _raw_do_pem(ARQ_PUB.read_text(encoding="ascii"))


def test_assinar_e_conferir_com_par_de_teste(tmp_path):
    pytest.importorskip("cryptography")
    from cryptography.hazmat.primitives import serialization as S
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    k = Ed25519PrivateKey.generate()
    pub = k.public_key().public_bytes(S.Encoding.Raw, S.PublicFormat.Raw)
    arq = tmp_path / "OpenFriM-windows.zip"
    arq.write_bytes(b"pacote de teste" * 100)
    sha = REL.sha256_arquivo(arq)
    sig = REL.montar(arq.name, sha, k.sign(REL.mensagem(arq.name, sha)))
    REL.conferir_arquivo(arq, sig, chave=pub)                      # par de teste: confere
    with pytest.raises(REL.AssinaturaInvalida):
        REL.conferir_arquivo(arq, sig)                             # chave real embutida: recusa
    arq.write_bytes(b"adulterado")
    with pytest.raises(REL.AssinaturaInvalida):
        REL.conferir_arquivo(arq, sig, chave=pub)


def test_documento_de_seguranca():
    doc = (Path(__file__).resolve().parents[1] / "docs" / "SEGURANCA.md").read_text(encoding="utf-8")
    assert "~/.openfrim-dev/release_ed25519.pem" in doc and "fora do" in doc
    assert "C:\\Users" not in doc and "@" not in doc            # sem caminho de máquina nem e-mail
