"""Registro de erros: todo erro do programa vai para um arquivo, para ficar anotado e ser corrigido depois.

Onde: %LOCALAPPDATA%\\OpenFriM\\erros\\erros.jsonl (uma linha JSON por ocorrência; OPENFRIM_ERROS troca a pasta —
usado nos testes). Cada ocorrência guarda data, versão, origem (não tratado, thread, análise, desenho…), tipo,
mensagem, traceback, as últimas ações da janela e uma ASSINATURA (tipo + arquivo:função das linhas do programa no
traceback) — o mesmo defeito repetido tem a mesma assinatura e aparece agrupado, com a contagem.
Falhas graves (o processo cai sem exceção Python, ex. erro no VTK/Qt) vão para falhas_graves.log via faulthandler.
Sem Qt: a janela que lista os erros fica em interface/erros_ui.py."""
from __future__ import annotations

import faulthandler
import hashlib
import json
import os
import platform
import sys
import threading
import traceback
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

ARQUIVO = "erros.jsonl"
GRAVES = "falhas_graves.log"
LIMITE_BYTES = 2_000_000          # passou disso, o arquivo antigo vira erros.1.jsonl (guarda 1 de reserva)
acoes: deque[str] = deque(maxlen=15)   # últimas mensagens da janela (contexto do erro)
_trava = threading.Lock()
_graves = None


def pasta() -> Path:
    p = os.environ.get("OPENFRIM_ERROS")
    if p:
        return Path(p)
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "OpenFriM" / "erros"


def caminho() -> Path:
    return pasta() / ARQUIVO


def anotar_acao(txt: str):
    """A janela chama a cada mensagem do log: as últimas vão junto com o erro."""
    if txt:
        acoes.append(f"{datetime.now():%H:%M:%S} {txt.splitlines()[0][:200]}")


def assinatura(tipo: str, tb) -> str:
    """Mesmo defeito → mesma assinatura: tipo da exceção + arquivo:função dos quadros do próprio programa."""
    quadros = traceback.extract_tb(tb) if tb is not None else []
    meus = [f"{Path(q.filename).name}:{q.name}" for q in quadros
            if "site-packages" not in q.filename and "lib" + os.sep + "python" not in q.filename.lower()]
    base = tipo + "|" + "|".join(meus or [f"{Path(q.filename).name}:{q.name}" for q in quadros[-3:]])
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:10]


def _versao() -> str:
    try:
        from nucleo.atualizacao import versao_local
        return (versao_local() or "?")[:10]
    except Exception:  # noqa: BLE001 — registro de erro nunca pode falhar
        return "?"


def _sistema() -> str:
    return (f"{platform.system()} {platform.release()} · Python {platform.python_version()}"
            + (" · executável" if getattr(sys, "frozen", False) else ""))


def _gravar(reg: dict):
    """Acrescenta uma linha; passou de LIMITE_BYTES, o arquivo vira erros.1.jsonl (uma reserva só)."""
    with _trava:
        arq = caminho()
        arq.parent.mkdir(parents=True, exist_ok=True)
        if arq.exists() and arq.stat().st_size > LIMITE_BYTES:
            reserva = arq.with_name("erros.1.jsonl")
            reserva.unlink(missing_ok=True)
            arq.rename(reserva)
        with open(arq, "a", encoding="utf-8") as f:
            f.write(json.dumps(reg, ensure_ascii=False) + "\n")


def registrar(exc: BaseException, origem: str = "não tratado", contexto: str = "", tb=None) -> dict | None:
    """Grava a ocorrência. Nunca levanta exceção (o registro não pode criar outro erro)."""
    try:
        tb = tb if tb is not None else exc.__traceback__
        tipo = type(exc).__name__
        reg = {
            "data": datetime.now().isoformat(timespec="seconds"),
            "versao": _versao(),
            "origem": origem,
            "contexto": contexto,
            "tipo": tipo,
            "mensagem": str(exc)[:2000],
            "assinatura": assinatura(tipo, tb),
            "traceback": "".join(traceback.format_exception(type(exc), exc, tb))[-8000:],
            "acoes": list(acoes),
            "sistema": _sistema(),
        }
        _gravar(reg)
        return reg
    except Exception:  # noqa: BLE001
        return None


def anotar(origem: str, contexto: str = "") -> dict | None:
    """Dentro de um `except`: registra a exceção que está sendo tratada (erros que o programa contorna sozinho,
    ex. a vista que não desenhou, também ficam anotados)."""
    exc = sys.exc_info()[1]
    return registrar(exc, origem, contexto) if exc is not None else None


def registrar_texto(texto_tb: str, origem: str, contexto: str = "") -> dict | None:
    """Erro que chegou só como texto (traceback de uma thread de análise)."""
    linhas = [ln for ln in texto_tb.strip().splitlines() if ln.strip()]
    ultima = linhas[-1] if linhas else "Erro"
    tipo, _, msg = ultima.partition(":")
    try:
        reg = {"data": datetime.now().isoformat(timespec="seconds"), "versao": _versao(), "origem": origem,
               "contexto": contexto, "tipo": tipo.strip() or "Erro", "mensagem": msg.strip()[:2000],
               "assinatura": hashlib.sha1(("|".join(ln.strip() for ln in linhas if ln.strip().startswith("File"))
                                           + tipo).encode("utf-8")).hexdigest()[:10],
               "traceback": texto_tb[-8000:], "acoes": list(acoes),
               "sistema": _sistema()}
        _gravar(reg)
        return reg
    except Exception:  # noqa: BLE001
        return None


def ler() -> list[dict]:
    """Todas as ocorrências (a reserva antiga primeiro), mais antigas primeiro; linha corrompida é pulada."""
    out = []
    for arq in (caminho().with_name("erros.1.jsonl"), caminho()):
        if not arq.exists():
            continue
        for ln in arq.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                out.append(json.loads(ln))
            except ValueError:
                continue
    return out


@dataclass
class Grupo:
    assinatura: str
    tipo: str
    mensagem: str
    origem: str
    vezes: int = 0
    primeira: str = ""
    ultima: str = ""
    versoes: set[str] = field(default_factory=set)
    exemplo: dict = field(default_factory=dict)       # a ocorrência mais recente (traceback, ações)


def agrupar(regs: list[dict] | None = None) -> list[Grupo]:
    """Uma linha por defeito (assinatura), o mais recente primeiro."""
    regs = ler() if regs is None else regs
    g: dict[str, Grupo] = {}
    for r in regs:
        a = r.get("assinatura", "?")
        x = g.get(a)
        if x is None:
            x = g[a] = Grupo(a, r.get("tipo", ""), r.get("mensagem", ""), r.get("origem", ""), primeira=r.get("data", ""))
        x.vezes += 1
        x.ultima, x.mensagem, x.exemplo = r.get("data", ""), r.get("mensagem", ""), r
        x.versoes.add(r.get("versao", "?"))
    return sorted(g.values(), key=lambda x: x.ultima, reverse=True)


def relatorio(grupos: list[Grupo] | None = None) -> str:
    """Texto para copiar e mandar (ou colar num issue): um bloco por defeito, com o traceback mais recente."""
    grupos = agrupar() if grupos is None else grupos
    if not grupos:
        return "Nenhum erro registrado."
    partes = [f"OpenFriM — {len(grupos)} erro(s) diferente(s), {sum(x.vezes for x in grupos)} ocorrência(s)\n"]
    for x in grupos:
        e = x.exemplo
        partes.append(f"=== [{x.assinatura}] {x.tipo}: {x.mensagem}\n"
                      f"origem: {x.origem} · {x.vezes}× · primeira {x.primeira} · última {x.ultima} · "
                      f"versões {', '.join(sorted(x.versoes))}\n"
                      + (f"contexto: {e.get('contexto')}\n" if e.get("contexto") else "")
                      + (f"sistema: {e.get('sistema')}\n" if e.get("sistema") else "")
                      + ("últimas ações:\n  " + "\n  ".join(e["acoes"]) + "\n" if e.get("acoes") else "")
                      + e.get("traceback", ""))
    return "\n".join(partes)


def limpar():
    """Apaga o registro (depois de corrigidos)."""
    for arq in (caminho(), caminho().with_name("erros.1.jsonl")):
        arq.unlink(missing_ok=True)


def instalar():
    """Ganchos globais: exceção não tratada (thread principal e threads) e falha grave do processo."""
    global _graves
    antigo = sys.excepthook

    def gancho(tipo, exc, tb):
        if not issubclass(tipo, KeyboardInterrupt):
            registrar(exc, "não tratado", tb=tb)
        antigo(tipo, exc, tb)

    def gancho_thread(a):
        if a.exc_value is not None and not issubclass(a.exc_type, SystemExit):
            registrar(a.exc_value, f"thread {getattr(a.thread, 'name', '')}".strip(), tb=a.exc_traceback)

    sys.excepthook = gancho
    threading.excepthook = gancho_thread
    try:
        pasta().mkdir(parents=True, exist_ok=True)
        if _graves is None:
            g = pasta() / GRAVES
            if g.exists() and g.stat().st_size > LIMITE_BYTES:
                g.unlink()
            _graves = open(pasta() / GRAVES, "a", encoding="utf-8")    # fica aberto: faulthandler escreve na queda
            _graves.write(f"\n--- sessão {datetime.now():%Y-%m-%d %H:%M:%S} ---\n")
            _graves.flush()
        faulthandler.enable(file=_graves)
    except Exception:  # noqa: BLE001 — sem a pasta, segue só com o excepthook
        pass
    return gancho
