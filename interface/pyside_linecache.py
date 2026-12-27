"""Fonte dos módulos fora do linecache depois da checagem do PySide6 (rodada 47 de tempo e memória).

O PySide6 (6.x, shibokensupport.feature) confere cada módulo importado depois dele com inspect.getsource(módulo)
— procura "PySide6" no texto para decidir se o módulo usa os __feature__. O getsource lê o arquivo inteiro pelo
linecache, que guarda as linhas para sempre: abrir a janela vazia deixava ~800 arquivos (18 milhões de caracteres,
~41 MB de memória privada) no cache, sem uso nenhum (o cache só serve para mostrar linhas em tracebacks, que o
relêem do disco quando preciso). Aqui a checagem do PySide6 continua igual — mesma resposta para cada módulo —, só
a entrada do arquivo sai do cache logo depois. Janela vazia (fora da tela): 419 → 378 MB de memória privada.

Se a versão do PySide6 não tiver a função (outra organização interna), nada muda."""
from __future__ import annotations

import linecache
import sys


def instalar() -> bool:
    """Troca a checagem por uma que solta a fonte lida; idempotente. True se a checagem existe (instalada)."""
    from PySide6 import QtCore                  # carrega o shibokensupport.feature
    del QtCore
    F = sys.modules.get("shibokensupport.feature")
    orig = getattr(F, "_mod_uses_pyside", None)
    if orig is None:
        return False
    if getattr(orig, "_openfrim_leve", False):
        return True

    def leve(module):
        """A checagem original; a fonte que ela pôs no linecache sai em seguida."""
        try:
            return orig(module)
        finally:
            arq = getattr(module, "__file__", None)
            if arq:
                linecache.cache.pop(arq, None)
    leve._openfrim_leve = True
    leve.original = orig
    F._mod_uses_pyside = leve
    return True
