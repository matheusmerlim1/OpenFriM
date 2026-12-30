"""Assinatura Ed25519 do release e do manifesto (nucleo/seguranca, ferramentas/assinar_release.py).
Par de chaves TEMPORÁRIO gerado no teste — a chave real nunca aparece aqui."""
import base64
import json
import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "ferramentas"))
crypto = pytest.importorskip("cryptography")
from cryptography.hazmat.primitives import serialization as S  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

import assinar_release as AR  # noqa: E402
from nucleo.seguranca import ed25519 as E  # noqa: E402
from nucleo.seguranca import integridade as INT  # noqa: E402
from nucleo.seguranca import release as REL  # noqa: E402


def _par():
    k = Ed25519PrivateKey.generate()
    return k, k.public_key().public_bytes(S.Encoding.Raw, S.PublicFormat.Raw)


def test_ed25519_puro_igual_a_cryptography():
    for i in range(20):
        k, pub = _par()
        m = os.urandom(i * 7)
        s = k.sign(m)
        assert E.verificar(pub, m, s)
        assert not E.verificar(pub, m + b"x", s)
        assert not E.verificar(pub, m, s[:5] + bytes([s[5] ^ 1]) + s[6:])
        assert not E.verificar(_par()[1], m, s)
    k, pub = _par()
    s = k.sign(b"m")
    s_grande = s[:32] + (int.from_bytes(s[32:], "little") + E.L).to_bytes(32, "little")   # S ≥ L (maleável)
    assert not E.verificar(pub, b"m", s_grande)
    assert not E.verificar(pub[:31], b"m", s) and not E.verificar(pub, b"m", s[:63]) and not E.verificar(None, b"", s)


def test_vetor_rfc8032_teste1():
    pub = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
    sig = bytes.fromhex("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
                        "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
    assert E.verificar(pub, b"", sig) and not E.verificar(pub, b"\0", sig)


def test_sig_do_release_assina_nome_e_resumo(tmp_path):
    k, pub = _par()
    z = tmp_path / "OpenFriM-windows.zip"
    z.write_bytes(os.urandom(5000))
    sig = AR.assinar(z, k)
    txt = sig.read_text(encoding="ascii")
    REL.conferir_arquivo(z, txt, pub)                                        # confere
    assert REL.conferir_sig(txt.encode(), z.name, pub) == REL.sha256_arquivo(z)
    with pytest.raises(REL.AssinaturaInvalida):
        REL.conferir_arquivo(z, txt, _par()[1])                              # outra chave
    with pytest.raises(REL.AssinaturaInvalida, match="outro arquivo"):
        REL.conferir_sig(txt, "outro.zip", pub)
    z.write_bytes(z.read_bytes() + b"!")                                     # pacote trocado depois de assinar
    with pytest.raises(REL.AssinaturaInvalida, match="SHA-256"):
        REL.conferir_arquivo(z, txt, pub)
    linhas = txt.split("\n")
    linhas[2] = REL.sha256_arquivo(z)                                        # trocar o resumo quebra a assinatura
    with pytest.raises(REL.AssinaturaInvalida):
        REL.conferir_arquivo(z, "\n".join(linhas), pub)
    for ruim in ("", "x", "a" * 5000, b"\xff\xfe", REL.CABECALHO + "\nOpenFriM-windows.zip\nzz\nAAAA\n"):
        with pytest.raises(REL.AssinaturaInvalida):
            REL.conferir_sig(ruim, z.name, pub)


def test_sem_chave_publica_nada_e_aceito(tmp_path, monkeypatch):
    k, _ = _par()
    z = tmp_path / "a.zip"
    z.write_bytes(b"x")
    txt = AR.assinar(z, k).read_text()
    from nucleo.seguranca import chave_publica as CP
    monkeypatch.setattr(CP, "CHAVE_PUBLICA", "")
    assert REL.chave_publica() is None
    with pytest.raises(REL.AssinaturaInvalida, match="não configurada"):
        REL.conferir_arquivo(z, txt)


def test_manifesto_rapido_e_completo(tmp_path):
    k, pub = _par()
    p = tmp_path / "OpenFriM"
    (p / "_internal" / "sub").mkdir(parents=True)
    (p / "OpenFriM.exe").write_bytes(b"exe")
    (p / "_internal" / "base_library.zip").write_bytes(b"zip")
    (p / "_internal" / "sub" / "dado.json").write_text("{}")
    assert INT.conferir(p, chave=pub).situacao == "sem_manifesto"
    AR.manifesto(p, k)
    assert set(json.loads((p / "manifesto.json").read_text())["arquivos"]) == {
        "OpenFriM.exe", "_internal/base_library.zip", "_internal/sub/dado.json"}
    assert INT.conferir(p, chave=pub).situacao == "ok" and INT.conferir(p, True, pub).ok
    (p / "_internal" / "sub" / "dado.json").write_text("{1}")               # fora dos rápidos: só o completo vê
    assert INT.conferir(p, chave=pub).ok
    c = INT.conferir(p, True, pub)
    assert c.situacao == "invalido" and c.problemas == ["_internal/sub/dado.json: alterado"]
    (p / "OpenFriM.exe").write_bytes(b"exe trocado")
    assert not INT.conferir(p, chave=pub).ok
    (p / "manifesto.json").write_text('{"formato": 1, "arquivos": {}}')     # manifesto trocado: assinatura não bate
    assert INT.conferir(p, chave=pub).problemas[0].startswith("manifesto:")
    assert not INT.conferir(p, chave=_par()[1]).ok


def test_chave_privada_fora_do_repo_e_com_senha(tmp_path, monkeypatch):
    dentro = RAIZ / "chave_teste.pem"
    with pytest.raises(AR.SemChave, match="dentro do repositório"):
        AR.gerar_par(dentro)
    assert not dentro.exists()
    arq = tmp_path / "dev" / "k.pem"
    pub = AR.gerar_par(arq, senha="s3nha")
    assert b"ENCRYPTED" in arq.read_bytes()
    with pytest.raises(FileExistsError):
        AR.gerar_par(arq, senha="s3nha")
    k = AR.carregar_privada(arq, senha="s3nha")
    assert AR.publica_b64(k) == pub and len(base64.b64decode(pub)) == 32
    with pytest.raises((TypeError, ValueError)):
        AR.carregar_privada(arq, senha="errada")
    monkeypatch.setenv(AR.VAR_CHAVE, str(tmp_path / "nao_existe.pem"))
    with pytest.raises(AR.SemChave):
        AR.carregar_privada()
    assert AR.main(["x.zip"]) == 1


def test_chave_publica_do_repo_e_placeholder_ou_valida():
    from nucleo.seguranca.chave_publica import CHAVE_PUBLICA
    assert CHAVE_PUBLICA == "" or len(base64.b64decode(CHAVE_PUBLICA)) == 32
    import subprocess                                  # versionados (dist/ e build/ têm o cacert.pem do certifi)
    rastreados = subprocess.run(["git", "ls-files", "*.pem", "**/*.pem"], cwd=RAIZ, capture_output=True,
                                text=True).stdout.split()
    assert not rastreados, "chave privada nunca entra no repositório"
