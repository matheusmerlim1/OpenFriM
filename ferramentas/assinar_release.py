"""Assina o pacote do release e o manifesto do programa com a chave PRIVADA Ed25519 (docs/SEGURANCA.md).

A chave privada NUNCA fica no repositório: caminho em OPENFRIM_CHAVE_RELEASE ou ~/.openfrim-dev/release_ed25519.pem
(PEM PKCS#8, cifrado com a senha de OPENFRIM_CHAVE_SENHA, se houver). Um caminho dentro do repositório é recusado.

uso:
  python -P ferramentas/assinar_release.py <arquivo> [...]       → <arquivo>.sig (nucleo/seguranca/release.py)
  python -P ferramentas/assinar_release.py --manifesto <pasta>   → <pasta>/manifesto.json + manifesto.json.sig
  python -P ferramentas/assinar_release.py --gerar-par           → cria a privada (fora do repo) e mostra a pública
gerar_exe.py chama assinar() e manifesto() sozinho quando a chave existe."""
from __future__ import annotations

import base64
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from nucleo.seguranca import integridade as INT  # noqa: E402
from nucleo.seguranca import release as REL  # noqa: E402

VAR_CHAVE, VAR_SENHA = "OPENFRIM_CHAVE_RELEASE", "OPENFRIM_CHAVE_SENHA"


class SemChave(Exception):
    """Chave privada não encontrada (o pacote sai sem assinatura e o instalador recusa)."""


def caminho_chave() -> Path:
    p = os.environ.get(VAR_CHAVE)
    return Path(p) if p else Path.home() / ".openfrim-dev" / "release_ed25519.pem"


def _fora_do_repo(p: Path) -> Path:
    p = p.resolve()
    if p == RAIZ or RAIZ in p.parents:
        raise SemChave(f"a chave privada não pode ficar dentro do repositório: {p}")
    return p


def carregar_privada(caminho: Path | None = None, senha: str | None = None):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    p = _fora_do_repo(Path(caminho) if caminho else caminho_chave())
    if not p.is_file():
        raise SemChave(f"chave privada não encontrada em {p} (variável {VAR_CHAVE})")
    senha = senha if senha is not None else os.environ.get(VAR_SENHA)
    k = serialization.load_pem_private_key(p.read_bytes(), password=senha.encode("utf-8") if senha else None)
    if not isinstance(k, Ed25519PrivateKey):
        raise SemChave(f"{p} não é uma chave Ed25519")
    return k


def publica_b64(privada) -> str:
    from cryptography.hazmat.primitives import serialization as S
    return base64.b64encode(privada.public_key().public_bytes(S.Encoding.Raw, S.PublicFormat.Raw)).decode("ascii")


def assinar(arq, privada, nome: str | None = None) -> Path:
    """Grava <arq>.sig (formato de nucleo/seguranca/release.py); nome = o publicado (padrão: o do arquivo)."""
    arq = Path(arq)
    nome = nome or arq.name
    sha = REL.sha256_arquivo(arq)
    sig = privada.sign(REL.mensagem(nome, sha))
    saida = arq.with_name(arq.name + ".sig")
    saida.write_text(REL.montar(nome, sha, sig), encoding="ascii", newline="\n")
    return saida


def manifesto(pasta, privada) -> Path:
    """manifesto.json (SHA-256 de cada arquivo do programa) e a assinatura dele, na pasta do programa."""
    arq = INT.gravar_manifesto(Path(pasta))
    assinar(arq, privada)
    return arq


def gerar_par(caminho: Path | None = None, senha: str | None = None) -> str:
    """Cria a chave privada (recusa sobrescrever) e devolve a pública (base64) para nucleo/seguranca/chave_publica."""
    from cryptography.hazmat.primitives import serialization as S
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    p = _fora_do_repo(Path(caminho) if caminho else caminho_chave())
    if p.exists():
        raise FileExistsError(f"já existe uma chave em {p}; não sobrescrevo")
    senha = senha if senha is not None else os.environ.get(VAR_SENHA)
    k = Ed25519PrivateKey.generate()
    cifra = S.BestAvailableEncryption(senha.encode("utf-8")) if senha else S.NoEncryption()
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(k.private_bytes(S.Encoding.PEM, S.PrivateFormat.PKCS8, cifra))
    return publica_b64(k)


def main(args: list[str]) -> int:
    if args[:1] == ["--gerar-par"]:
        pub = gerar_par()
        print(f"chave privada: {caminho_chave()} (guarde uma cópia em lugar seguro, fora do repositório)")
        print(f"chave pública — copie para nucleo/seguranca/chave_publica.py (CHAVE_PUBLICA):\n{pub}")
        return 0
    if not args:
        print(__doc__)
        return 2
    try:
        k = carregar_privada()
    except SemChave as e:
        print(f"ERRO: {e}")
        return 1
    if args[0] == "--manifesto":
        print("manifesto:", manifesto(Path(args[1]), k))
        return 0
    for a in args:
        print("assinado:", assinar(a, k))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
