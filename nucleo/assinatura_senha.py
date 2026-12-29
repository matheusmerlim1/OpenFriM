"""Assinatura do engenheiro (imagem, nome completo e CREA) guardada criptografada com senha.

O arquivo fica só na máquina do usuário (~/.openfrim/assinatura.ofs), nunca no projeto nem no repositório. A chave
sai da senha por Scrypt (sal aleatório) e os dados são cifrados com AES-GCM: sem a senha certa nada é lido, e o arquivo
não tem a imagem, o nome nem o CREA em claro. A senha não é guardada. Cada uso pede a senha de novo (carregar).
"""
import base64
import io
import json
import os
import time
from pathlib import Path

ARQUIVO = "assinatura.ofs"
VERSAO = 1
ATRASO_ERRO = 0.8          # s de espera a cada senha errada (dificulta tentativa em série)
_N, _R, _P = 2 ** 15, 8, 1  # Scrypt


class SenhaErrada(Exception):
    """Senha não confere com a assinatura cadastrada."""


class SemAssinatura(Exception):
    """Nenhuma assinatura cadastrada."""


def pasta_padrao():
    """Pasta de preferências do usuário (~/.openfrim; OPENFRIM_ASSINATURA muda a pasta — os testes usam uma
    temporária e nunca leem a assinatura real)."""
    alt = os.environ.get("OPENFRIM_ASSINATURA")
    return Path(alt) if alt else Path.home() / ".openfrim"


def _caminho(pasta=None):
    return Path(pasta or pasta_padrao()) / ARQUIVO


def _chave(senha, sal):
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    return Scrypt(salt=sal, length=32, n=_N, r=_R, p=_P).derive(senha.encode("utf-8"))


def existe(pasta=None):
    """Há assinatura cadastrada?"""
    return _caminho(pasta).is_file()


def salvar(imagem_png, nome, crea, senha, pasta=None):
    """Cadastra (ou substitui) a assinatura cifrada com a senha."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if not senha:
        raise ValueError("senha vazia")
    dados = json.dumps({"nome": nome, "crea": crea,
                        "png": base64.b64encode(imagem_png).decode("ascii")}).encode("utf-8")
    sal, nonce = os.urandom(16), os.urandom(12)
    cifra = AESGCM(_chave(senha, sal)).encrypt(nonce, dados, b"OpenFriM-assinatura")
    reg = {"versao": VERSAO, "kdf": "scrypt", "n": _N, "r": _R, "p": _P,
           "sal": base64.b64encode(sal).decode(), "nonce": base64.b64encode(nonce).decode(),
           "dados": base64.b64encode(cifra).decode()}
    arq = _caminho(pasta)
    arq.parent.mkdir(parents=True, exist_ok=True)
    tmp = arq.with_suffix(".tmp")
    tmp.write_text(json.dumps(reg), encoding="utf-8")
    os.replace(tmp, arq)
    return arq


def carregar(senha, pasta=None, atraso=ATRASO_ERRO):
    """Abre a assinatura com a senha: {"png": bytes, "nome": str, "crea": str}. Senha errada → SenhaErrada."""
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    arq = _caminho(pasta)
    if not arq.is_file():
        raise SemAssinatura(str(arq))
    reg = json.loads(arq.read_text(encoding="utf-8"))
    sal, nonce = base64.b64decode(reg["sal"]), base64.b64decode(reg["nonce"])
    try:
        dados = AESGCM(_chave(senha or "", sal)).decrypt(nonce, base64.b64decode(reg["dados"]), b"OpenFriM-assinatura")
    except InvalidTag:
        if atraso:
            time.sleep(atraso)
        raise SenhaErrada() from None
    d = json.loads(dados.decode("utf-8"))
    return {"png": base64.b64decode(d["png"]), "nome": d["nome"], "crea": d["crea"]}


def para_impressao(senha, pasta=None, atraso=ATRASO_ERRO):
    """Assinatura para PDF/impressão: com a senha certa devolve os dados; sem senha, senha errada ou sem cadastro
    devolve None — o documento é gerado normalmente, só que SEM a assinatura (nunca bloqueia a exportação). Arquivo
    corrompido ou ilegível (JSON quebrado, campo faltando, base64 inválido, sem permissão) também devolve None."""
    if not senha:
        return None
    try:
        return carregar(senha, pasta, atraso)
    except (SenhaErrada, SemAssinatura, OSError, ValueError, KeyError, TypeError):
        return None


def trocar_senha(antiga, nova, pasta=None):
    """Troca a senha (precisa da antiga)."""
    d = carregar(antiga, pasta)
    return salvar(d["png"], d["nome"], d["crea"], nova, pasta)


def apagar(senha, pasta=None):
    """Apaga a assinatura cadastrada (pede a senha)."""
    carregar(senha, pasta)
    _caminho(pasta).unlink()


def limpar_fundo(imagem, cor=(20, 40, 120), limiar=25.0, faixa=45.0, margem=10):
    """Foto/scan da assinatura → PNG com fundo transparente, tinta numa cor só, recortado na tinta.

    A tinta é o que fica bem mais escuro que o fundo local (papel com sombra): compara cada pixel com o borrão do
    entorno.
    """
    import numpy as np
    from PIL import Image, ImageFilter
    im = Image.open(io.BytesIO(imagem)).convert("RGB")
    a = np.asarray(im).astype(float)
    fundo = np.asarray(im.filter(ImageFilter.GaussianBlur(25))).astype(float)
    alfa = np.clip((fundo.mean(2) - a.mean(2) - limiar) / faixa, 0, 1)
    out = np.zeros(a.shape[:2] + (4,), np.uint8)
    out[..., :3] = cor
    out[..., 3] = (alfa * 255).astype(np.uint8)
    ys, xs = np.where(alfa > 0.5)
    img = Image.fromarray(out)
    if len(xs):
        img = img.crop((max(xs.min() - margem, 0), max(ys.min() - margem, 0),
                        min(xs.max() + margem, img.width), min(ys.max() + margem, img.height)))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def girar(imagem_png, graus):
    """Gira a imagem (graus no sentido anti-horário, múltiplos de 90) — foto tirada de lado."""
    from PIL import Image
    im = Image.open(io.BytesIO(imagem_png)).rotate(graus, expand=True)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()
