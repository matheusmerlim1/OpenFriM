"""Índice do catálogo de perfis do SOLIDWORKS (rodada 8 de tempo, 18/dez).

Abrir um modelo logo ao iniciar (dois cliques no .$2k) desenha os perfis com a forma real, e o contorno de cada
perfil vinha do catálogo inteiro (~25 MB, ~1 s de leitura) — mesmo que o modelo use só meia dúzia de perfis.
Na leitura completa (perfis_sw._ler, em 2º plano) fica gravado ao lado do catálogo onde começa e termina, em bytes,
o texto de cada perfil; na próxima abertura, `entrada(nome)` lê só o pedaço daquele perfil, com o mesmo
decodificador do JSON (o valor é igual ao do catálogo inteiro). O índice só vale para o arquivo do mesmo tamanho e
data de modificação; sem índice válido quem pede usa o catálogo inteiro, como antes.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

SEM_INDICE = object()                  # não há índice válido: usar o catálogo inteiro
_CACHE: dict = {}                      # {(caminho, tamanho, mtime_ns): (posições, {nome: entrada já lida})}
_TRAVA = threading.Lock()


def arquivo_indice(arq: Path) -> Path:
    return Path(arq).with_name(Path(arq).stem + ".indice.json")


def _assinatura(arq: Path):
    try:
        st = os.stat(arq)
    except OSError:
        return None
    return str(arq), st.st_size, st.st_mtime_ns


def ler_e_indexar(arq: Path, ajustar=None) -> dict:
    """= json.loads(arq.read_text("utf-8")) — e grava o índice, se faltar (erro ao gravar não atrapalha: o índice
    fica na memória desta sessão). ajustar(nome, entrada) → entrada guardada (json_pedacos.loads_posicoes)."""
    from nucleo.json_pedacos import loads_posicoes
    assin = _assinatura(arq)
    dados = Path(arq).read_bytes()
    texto = dados.decode("utf-8")
    del dados
    cat, pos = loads_posicoes(texto, ajustar)
    if pos is not None and assin is not None and isinstance(cat, dict):
        em_bytes = _gravar(arq, assin, texto, pos)
        if em_bytes is not None:
            with _TRAVA:
                _CACHE.clear()
                _CACHE[assin] = (em_bytes, {})
    return cat


def _gravar(arq: Path, assin, texto: str, pos: dict) -> dict | None:
    """Posições em caractere → em byte do arquivo (UTF-8) e grava o índice (troca atômica). Devolve as posições em
    byte (None se o índice gravado já vale); se não conseguir gravar, devolve assim mesmo."""
    ind = arquivo_indice(arq)
    if _ler_indice(ind, assin) is not None:
        return None
    em_bytes, ant_c, ant_b = {}, 0, 0
    for nome, (a, b) in sorted(pos.items(), key=lambda kv: kv[1][0]):
        ba = ant_b + len(texto[ant_c:a].encode("utf-8"))
        bb = ba + len(texto[a:b].encode("utf-8"))
        em_bytes[nome] = [ba, bb]
        ant_c, ant_b = b, bb
    tmp = ind.with_name(ind.name + f".{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps({"tamanho": assin[1], "mtime_ns": assin[2], "pos": em_bytes}, ensure_ascii=False),
                       encoding="utf-8")
        os.replace(tmp, ind)
    except (OSError, ValueError, TypeError):
        pass
    return em_bytes


def _ler_indice(ind: Path, assin) -> dict | None:
    try:
        d = json.loads(ind.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or d.get("tamanho") != assin[1] or d.get("mtime_ns") != assin[2]:
        return None
    pos = d.get("pos")
    return pos if isinstance(pos, dict) else None


def entrada(arq: Path, nome):
    """Entrada `nome` do catálogo `arq` pelo índice (None = não está no catálogo; SEM_INDICE = sem índice válido)."""
    assin = _assinatura(arq)
    if assin is None:
        return SEM_INDICE
    with _TRAVA:
        if assin not in _CACHE:
            pos = _ler_indice(arquivo_indice(arq), assin)
            if pos is None:
                return SEM_INDICE
            _CACHE.clear()
            _CACHE[assin] = (pos, {})
        pos, lidas = _CACHE[assin]
        if not isinstance(nome, str) or nome not in pos:
            return None
        if nome not in lidas:
            a, b = pos[nome]
            try:
                with open(arq, "rb") as f:
                    f.seek(a)
                    lidas[nome] = json.loads(f.read(b - a).decode("utf-8"))
            except (OSError, ValueError):
                return SEM_INDICE
        return lidas[nome]
