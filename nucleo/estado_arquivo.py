"""Tamanho e data de um arquivo sem abri-lo (rodada 39 de tempo, 26/dez).

No Windows o os.stat do Python 3.11 abre o arquivo (CreateFileW), lê as informações pelo handle e fecha — ~0,045 ms
num arquivo recém-gravado, mais com o antivírus olhando cada abertura. No relatório do andaime são ~3 900 consultas
(png_fundo confere o tamanho e a data de cada PNG recém-gravado antes de devolver os bytes guardados: Word, SMath e
PowerPoint pegam as mesmas 640 fotos). GetFileAttributesExW lê o mesmo registro do arquivo sem abri-lo (~0,013 ms):
o mesmo tamanho e a mesma data de última gravação (st_size, st_mtime_ns iguais, testes/test_tempo_estado_arquivo.py). Falhou por outro motivo que não "não existe" (caminho longo, rede…), ou fora do
Windows: os.stat, como antes."""
from __future__ import annotations

import os
import sys

_EPOCA_100NS = 116444736000000000        # 1601-01-01 → 1970-01-01, em unidades de 100 ns (FILETIME)
_NAO_EXISTE = (2, 3)                     # ERROR_FILE_NOT_FOUND, ERROR_PATH_NOT_FOUND
_api: list = []


def _carregar():
    """(GetFileAttributesExW, estrutura, ctypes) ou None fora do Windows/sem ctypes."""
    if _api:
        return _api[0]
    api = None
    if sys.platform == "win32":
        try:
            import ctypes
            import ctypes.wintypes as w

            class _Dados(ctypes.Structure):
                _fields_ = [("attr", w.DWORD), ("criado", w.FILETIME), ("acesso", w.FILETIME),
                            ("gravado", w.FILETIME), ("tam_alto", w.DWORD), ("tam_baixo", w.DWORD)]
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            f = k.GetFileAttributesExW
            f.argtypes = [w.LPCWSTR, ctypes.c_int, ctypes.c_void_p]
            f.restype = w.BOOL
            api = (f, _Dados, ctypes)
        except (ImportError, OSError, AttributeError):
            api = None
    _api.append(api)
    return api


def _por_stat(caminho):
    try:
        st = os.stat(caminho)
    except OSError:
        return None
    return st.st_size, st.st_mtime_ns


def marca(caminho) -> tuple[int, int] | None:
    """(st_size, st_mtime_ns) do arquivo; None = não existe (ou não dá para ler)."""
    api = _carregar()
    if api is None:
        return _por_stat(caminho)
    f, Dados, ctypes = api
    d = Dados()
    if not f(os.fspath(caminho), 0, ctypes.byref(d)):
        return None if ctypes.get_last_error() in _NAO_EXISTE else _por_stat(caminho)
    if d.attr & 0x410:                                  # pasta ou link (o os.stat segue o link): como antes
        return _por_stat(caminho)
    t = (d.gravado.dwHighDateTime << 32) | d.gravado.dwLowDateTime
    return (d.tam_alto << 32) | d.tam_baixo, (t - _EPOCA_100NS) * 100


def existe(caminho) -> bool:
    """Path(caminho).exists() sem abrir o arquivo (tempo-58: ~0,2 → ~0,05 ms; o Word e o SMath conferiam as ~900
    fotos das análises do andaime cada um)."""
    return marca(caminho) is not None
