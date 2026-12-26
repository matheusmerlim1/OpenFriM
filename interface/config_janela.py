"""Onde a janela guarda as configurações (QSettings): recentes, pasta, vista, legendas, tema…

- OPENFRIM_CONFIG = arquivo .ini próprio (a suíte de testes usa um temporário — testes/conftest.py);
- janela fora da tela (--print, scripts, demonstrações) ou plataforma "offscreen" sem OPENFRIM_CONFIG: uma CÓPIA
  das configurações do usuário num .ini temporário — lê tudo (caminho do OpenSees, tema…), mas o que ela gravar não
  volta para o registro. 19/dez: a lista de recentes REAL do usuário ganhou arquivos de pastas temporárias de
  scripts de teste/demonstração que abriam modelos numa janela fora da tela;
- senão, o registro do usuário (HKCU\\Software\\opensees-interface)."""
from __future__ import annotations

import os

ORG = APP = "opensees-interface"


def _fora_da_tela(fora_da_tela: bool) -> bool:
    if fora_da_tela or os.environ.get("QT_QPA_PLATFORM", "").startswith("offscreen"):
        return True
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.platformName() == "offscreen"


def copia_temporaria():
    """QSettings num .ini temporário com tudo o que o usuário tem gravado (só leitura do registro)."""
    from PySide6.QtCore import QSettings
    from nucleo.temporarios_calculo import nova
    pasta = str(nova(prefixo="openfrim_config_"))   # r43: com o PID e apagada na saída (antes ficava em %TEMP%)
    cfg = QSettings(os.path.join(pasta, "config.ini"), QSettings.IniFormat)
    real = QSettings(ORG, APP)
    for k in real.allKeys():
        cfg.setValue(k, real.value(k))
    return cfg


def abrir(fora_da_tela: bool = False):
    """QSettings da janela (ver o docstring do módulo)."""
    from PySide6.QtCore import QSettings
    if os.environ.get("OPENFRIM_CONFIG"):
        return QSettings(os.environ["OPENFRIM_CONFIG"], QSettings.IniFormat)
    if _fora_da_tela(fora_da_tela):
        return copia_temporaria()
    return QSettings(ORG, APP)
