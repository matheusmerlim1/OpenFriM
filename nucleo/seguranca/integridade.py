"""Integridade dos arquivos do próprio programa (executável): manifesto assinado.

ferramentas/gerar_exe.py grava na pasta do programa ``manifesto.json`` ({"formato": 1, "arquivos": {caminho
relativo: SHA-256}}) e ``manifesto.json.sig`` (ferramentas/assinar_release.py, chave privada do mantenedor).
Ao abrir, o programa confere (em 2º plano) a assinatura do manifesto e o SHA-256 dos arquivos que têm o código
(RAPIDOS: o OpenFriM.exe traz todo o código Python do programa, ~25 MB, ~20 ms); conferir() com completo=True
confere todos (~550 MB, alguns segundos — opção --verificar-integridade).

Protege contra arquivo corrompido ou trocado por engano/disco/cópia ruim; quem consegue gravar na pasta do programa
também poderia trocar esta conferência — o que protege a origem é a assinatura do pacote, conferida pelo instalador
antes de instalar (docs/SEGURANCA.md). Rodando de um clone do git não há manifesto: nada a conferir."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from . import release as REL

MANIFESTO = "manifesto.json"
FORA = {MANIFESTO, MANIFESTO + ".sig"}
RAPIDOS = ("OpenFriM.exe", "_internal/base_library.zip")
MAX_MANIFESTO = 8 * 1024 * 1024


@dataclass
class Conferencia:
    situacao: str                        # "ok", "sem_manifesto" (clone/zip antigo), "invalido"
    problemas: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.situacao != "invalido"


def gravar_manifesto(pasta: Path) -> Path:
    pasta = Path(pasta)
    arqs = {}
    for a in sorted(p for p in pasta.rglob("*") if p.is_file()):
        rel = a.relative_to(pasta).as_posix()
        if rel not in FORA:
            arqs[rel] = REL.sha256_arquivo(a)
    saida = pasta / MANIFESTO
    saida.write_text(json.dumps({"formato": 1, "arquivos": arqs}, indent=0, sort_keys=True), encoding="utf-8")
    return saida


def conferir(raiz: Path, completo: bool = False, chave: bytes | None = None) -> Conferencia:
    """Confere a assinatura do manifesto e os arquivos (RAPIDOS ou, completo, todos). Nunca levanta exceção."""
    raiz = Path(raiz)
    man, sig = raiz / MANIFESTO, raiz / (MANIFESTO + ".sig")
    if not man.exists() and not sig.exists():
        return Conferencia("sem_manifesto")
    try:
        if man.stat().st_size > MAX_MANIFESTO:
            return Conferencia("invalido", ["manifesto grande demais"])
        REL.conferir_arquivo(man, sig.read_bytes(), chave)
        arqs = json.loads(man.read_text(encoding="utf-8"))["arquivos"]
        if not isinstance(arqs, dict):
            raise ValueError("manifesto sem a lista de arquivos")
    except (OSError, ValueError, KeyError, TypeError, REL.AssinaturaInvalida) as e:
        return Conferencia("invalido", [f"manifesto: {e}"])
    problemas = []
    for rel in (arqs if completo else [r for r in RAPIDOS if r in arqs]):
        a = raiz / rel
        if ".." in Path(rel).parts or Path(rel).is_absolute():
            problemas.append(f"{rel}: caminho inválido no manifesto")
            continue
        try:
            if REL.sha256_arquivo(a) != arqs[rel]:
                problemas.append(f"{rel}: alterado")
        except OSError:
            problemas.append(f"{rel}: faltando")
    return Conferencia("invalido" if problemas else "ok", problemas)


def principal(raiz: Path | None = None) -> int:
    """OpenFriM.exe --verificar-integridade: confere TODOS os arquivos; 0 = íntegro, 1 = alterado. O resultado vai
    para a saída e para %TEMP%/OpenFriM-integridade.txt (o executável não tem console)."""
    import tempfile
    if raiz is None:
        from ..atualizacao import raiz_programa
        raiz = raiz_programa()
    c = conferir(raiz, completo=True)
    txt = "\n".join([c.situacao, *c.problemas]) + "\n"
    print(txt, end="")
    try:
        (Path(tempfile.gettempdir()) / "OpenFriM-integridade.txt").write_text(txt, encoding="utf-8")
    except OSError:
        pass
    return 0 if c.ok else 1
