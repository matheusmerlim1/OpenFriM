"""Rodada 28 de tempo — a poda do cache da memória (nucleo/cache_disco._podar) lista a pasta com os.scandir: tamanho e
data vêm da listagem (antes rglob + 3 stat por arquivo: ~0,75 s a cada memória com ~5 mil arquivos no cache). Os
arquivos que saem são os mesmos da poda antiga (uso mais antigo primeiro até caber no limite)."""
import os
from pathlib import Path

import pytest

from nucleo import cache_disco as CD


def _podar_antigo(pasta_: Path, limite_mb: float) -> None:
    arqs = [a for a in pasta_.rglob("*") if a.is_file() and a.name != "formato.txt"]
    tam = sum(a.stat().st_size for a in arqs)
    for a in sorted(arqs, key=lambda a: a.stat().st_mtime):
        if tam <= limite_mb * 1e6:
            break
        tam -= a.stat().st_size
        a.unlink(missing_ok=True)


def _cache(raiz: Path) -> set:
    (raiz / "formato.txt").parent.mkdir(parents=True, exist_ok=True)
    (raiz / "formato.txt").write_text("1", encoding="utf-8")
    t0 = 1_700_000_000
    for k in range(60):
        sub = raiz / ("rodadas", "verificacao", "figuras", "figuras/sub")[k % 4]
        sub.mkdir(parents=True, exist_ok=True)
        a = sub / f"a{k}.pkl"
        a.write_bytes(b"x" * (1000 + 37 * k))
        os.utime(a, (t0 + 7 * ((k * 13) % 60), t0 + 7 * ((k * 13) % 60)))   # datas distintas, fora de ordem
    return {p.relative_to(raiz).as_posix() for p in raiz.rglob("*") if p.is_file()}


@pytest.mark.parametrize("limite", [0.0, 0.03, 0.06, 1.0])
def test_poda_tira_os_mesmos_arquivos(tmp_path, monkeypatch, limite):
    a, b = tmp_path / "a", tmp_path / "b"
    assert _cache(a) == _cache(b)
    _podar_antigo(a, limite)
    monkeypatch.setattr(CD, "LIMITE_MB", limite)
    CD._podar(b)
    resta = {p.relative_to(b).as_posix() for p in b.rglob("*") if p.is_file()}
    assert resta == {p.relative_to(a).as_posix() for p in a.rglob("*") if p.is_file()}
    assert "formato.txt" in resta


def test_poda_sem_stat_por_arquivo(tmp_path, monkeypatch):
    _cache(tmp_path)
    monkeypatch.setattr(Path, "stat", lambda *a, **k: (_ for _ in ()).throw(AssertionError("stat por arquivo")))
    monkeypatch.setattr(CD, "LIMITE_MB", 0.03)
    CD._podar(tmp_path)                                  # só a listagem (os.scandir) e os unlink
    assert len(CD._arquivos(tmp_path)) < 60


def test_pasta_que_nao_existe():
    assert CD._arquivos(Path("nao-existe-r28")) == []
