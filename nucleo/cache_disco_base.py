"""Partes do cache em disco da memória (nucleo/cache_disco) sem estado do projeto nem nomes que os testes trocam
(rodada 54 de organização: cache_disco.py chegava a 363 linhas — mesmo texto): chave do código do programa (hash
dos .py, menos os que só escrevem texto), executável do motor, pasta padrão, chave da análise, campos do modelo,
listagem da pasta (poda) e a cópia rasa da rodada. cache_disco reexporta todos (os mesmos objetos)."""
from __future__ import annotations

import copy
import hashlib
import os
from pathlib import Path

# só escrevem o texto do relatório (Word, SMath, PowerPoint): fora da chave de código
SO_TEXTO = ("memoria_calculo/", "memoria_mc.py", "memoria.py", "passo_a_passo.py", "diagnostico_texto.py",
            "docx_tabela.py", "docx_salvar.py", "resumo_colunas.py",
            "equacao_word.py", "relatorio_analise.py", "smath_passo.py", "pptx_passo.py")
FICA = ("memoria_calculo/razao_rotulos.py",)      # escolhe os rótulos da figura da razão: entra na chave
_codigo: dict = {}


def chave_codigo(*pastas: str, raiz: Path | None = None) -> str:
    """Hash dos .py do programa nas pastas (relativas à raiz do OpenFriM), sem os que só escrevem texto (SO_TEXTO).
    Sem os fontes (executável congelado), o próprio executável (tamanho e data). Calculado uma vez por execução."""
    if not raiz and pastas in _codigo:            # r42: sem o Path.resolve() a cada consulta (~0,4 ms, 1× por figura)
        return _codigo[pastas]
    raiz = Path(raiz) if raiz else Path(__file__).resolve().parent.parent
    if (raiz, pastas) in _codigo:
        return _codigo[(raiz, pastas)]
    h = hashlib.blake2b(digest_size=20)
    n = 0
    for p in pastas:
        for arq in sorted((raiz / p).rglob("*.py")):
            rel = arq.relative_to(raiz / p).as_posix()
            if p == "nucleo" and rel.startswith(SO_TEXTO) and rel not in FICA:
                continue
            h.update(f"{p}/{rel};".encode() + arq.read_bytes())
            n += 1
    if not n:
        import sys
        st = os.stat(sys.executable)
        h.update(f"{sys.executable}:{st.st_size}:{st.st_mtime_ns}".encode())
    _codigo[(raiz, pastas)] = h.hexdigest()
    if raiz == Path(__file__).resolve().parent.parent:
        _codigo[pastas] = _codigo[(raiz, pastas)]
    return _codigo[(raiz, pastas)]


def _motor(motor: str) -> str:
    """O executável do motor entra na chave da rodada (outra versão do OpenSees = outro resultado)."""
    if motor != "opensees":
        return motor
    from . import opensees as O
    try:
        st = os.stat(O.OPENSEES)
        return f"{O.OPENSEES}:{st.st_size}:{st.st_mtime_ns}"
    except OSError:
        return str(O.OPENSEES)


def pasta_padrao(saida) -> Path:
    """Pasta do cache de uma saída: na pasta local do programa (como as de trabalho, nucleo/pasta_trabalho), nunca
    ao lado do arquivo — pasta de projeto de cliente não ganha pasta nova. Mesma saída = mesma pasta."""
    from . import pasta_trabalho as PT
    loc = PT.local(saida)
    return PT.raiz_local().parent / "cache-memoria" / loc.name


def chave_analise(proj) -> str | None:
    """Hash só do que a análise lê (nucleo.assinatura_analise: sem as opções da norma) — a chave das rodadas;
    dentro de congelado() é calculado uma vez só."""
    if "_cache_analise" in proj.__dict__:
        return proj.__dict__["_cache_analise"]
    from .assinatura_analise import assinatura
    return assinatura(proj.sap)


def campos_modelo(m, fora: tuple = ()) -> dict:
    """O que entra no hash do modelo: os campos do ModeloSAP menos o arquivo, os privados e `fora`; no esboço, sem
    as listas vazias e o contador de ids que as ferramentas do esboço criam quando abrem (o mesmo modelo)."""
    est = {k: v for k, v in vars(m).items() if k != "arquivo" and k not in fora and not k.startswith("_")}
    if isinstance(est.get("esboco"), dict):
        est["esboco"] = {k: v for k, v in est["esboco"].items() if k != "prox_id" and v not in ([], {}, None)}
    return est


def _arquivos(pasta_) -> list[tuple[float, int, str]]:
    """[(data, tamanho, caminho)] dos arquivos da pasta e subpastas (menos formato.txt). os.scandir (r28): no
    Windows o tamanho e a data vêm da própria listagem — antes 3 stat por arquivo (cache de ~5 mil arquivos:
    0,75 s a cada memória)."""
    out, pilha = [], [str(pasta_)]
    while pilha:
        try:
            it = os.scandir(pilha.pop())
        except OSError:
            continue
        with it:
            for e in it:
                try:
                    if e.is_dir(follow_symlinks=False):
                        pilha.append(e.path)
                    elif e.is_file() and e.name != "formato.txt":
                        st = e.stat()
                        out.append((st.st_mtime, st.st_size, e.path))
                except OSError:
                    continue
    return out


def _limpa(rod):
    """Cópia rasa sem os guardados derivados ("_esforcos" etc., refeitos quando pedidos)."""
    r = copy.copy(rod)
    r.__dict__ = {k: v for k, v in rod.__dict__.items() if not k.startswith("_")}
    return r
