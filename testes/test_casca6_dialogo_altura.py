"""Casca-6 (3): Configurar cascas… cabe em 1280×720 NA PLATAFORMA DO WINDOWS (a do usuário), com o título da
janela e a barra de tarefas. O casca-5 media na plataforma offscreen (619 px) mas no Windows a altura mínima era
670 px (+ ~32 do título + 48 da barra de tarefas > 720). Agora: Análise inteligente em 2 colunas (rótulo | campo |
rótulo | campo; a aba tinha 300 px, agora ~210) e Geral / Parâmetros com espaçamento vertical menor → 589 px.
O campo novo "Máx. ligações em casca" (casca-6, 2) entra na mesma grade, sem altura a mais."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from testes.test_casca5_interface import _dialogo, j  # noqa: F401
from testes.test_casca4_interface import app  # noqa: F401

RAIZ = Path(__file__).resolve().parents[1]
MEDIR = r"""
import os, shutil, sys, tempfile
sys.path.insert(0, sys.argv[1])
os.environ["OPENFRIM_SEM_PARALELO"] = "1"
from PySide6 import QtWidgets
app = QtWidgets.QApplication([])
from interface.app import Janela
from interface.casca_config_ui import DialogoCascas
from nucleo.projeto import Projeto
t = tempfile.mkdtemp()
arq = os.path.join(t, "m.$2k")
shutil.copy(os.path.join(sys.argv[1], "testes", "usuarios", "modelos", "portico.$2k"), arq)
j = Janela(fora_da_tela=True)
j._carregar(Projeto.abrir(arq, os.path.join(t, "trab")))
d = DialogoCascas(j)
d.recarregar()
s = d.minimumSizeHint()
print("ALTURA", s.height(), s.width(), app.platformName(), flush=True)
os._exit(0)
"""


@pytest.mark.skipif(sys.platform != "win32", reason="mede na plataforma do Windows")
def test_altura_minima_na_plataforma_windows(tmp_path):
    env = dict(os.environ, QT_QPA_PLATFORM="windows", OPENBLAS_NUM_THREADS="1")
    scr = tmp_path / "medir.py"
    scr.write_text(MEDIR, encoding="utf-8")
    r = subprocess.run([sys.executable, "-P", str(scr), str(RAIZ)], capture_output=True, text=True, env=env,
                       timeout=240)
    linha = next((x for x in r.stdout.splitlines() if x.startswith("ALTURA")), None)
    assert linha, r.stdout[-2000:] + r.stderr[-2000:]
    _, h, w, plat = linha.split()
    assert plat == "windows"
    assert int(h) <= 620, linha                        # 720 − 48 (barra de tarefas) − ~32 (título) − folga
    assert int(w) <= 1200, linha


def test_max_ligacoes_na_grade_grava_e_rotulos_inteiros(j):  # noqa: F811
    from PySide6.QtGui import QFontMetrics

    from nucleo import casca_int_ligacoes as CIL
    d = _dialogo(j)
    g = d.intel
    d.resize(d.minimumSizeHint())
    d.abas.setCurrentWidget(g)
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    for txt, lb in g.rotulos.items():                   # nenhum rótulo da grade cortado
        assert lb.width() >= QFontMetrics(lb.font()).horizontalAdvance(lb.text()), txt
    assert g.sp_maxlig.value() == CIL.MAX_LIG
    d.aplicar()
    assert CIL.K_MAXLIG not in (j.proj.sap.verificacao or {})          # padrão não grava
    g.sp_maxlig.setValue(0)
    d.aplicar()
    assert CIL.maximo(j.proj.sap) == 0 and g.sp_maxlig.text() == "todas"
    d.recarregar()
    assert g.sp_maxlig.value() == 0


def test_balao_em_cada_campo_da_grade(j):  # noqa: F811
    """Os campos da Análise inteligente (agora numa grade, não num formulário) continuam com o balão animado."""
    from interface import dica_campos as DC
    from interface.dica_campo_anim import TIPOS
    d = _dialogo(j)
    for txt, lb in d.intel.rotulos.items():
        for w in (lb, lb.buddy()):
            c = DC.conteudo(w)
            assert c is not None and c[1] in TIPOS, txt
    assert DC.conteudo(d.intel.rotulos["Máx. ligações em casca"])[1] == "casca_max_lig"
