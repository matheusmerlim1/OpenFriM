"""Janela "Saiba mais" (⚙ Configurações › Saiba mais): o que é o projeto, autor, licença e página no GitHub."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout

from interface.janela.constantes import VERSAO
from nucleo.atualizacao import PAGINA, REPO

AUTOR = "Matheus Pinheiro Raposo"
GITHUB = f"https://github.com/{REPO}"


def texto_sobre() -> str:
    """HTML da janela Saiba mais (também usado nos testes)."""
    return f"""
<h2>OpenFriM <small>versão {VERSAO}</small></h2>
<p>Interface gráfica de código aberto para modelar e analisar estruturas de aço (pórticos espaciais, plataformas,
escadas, passarelas, pipe racks) com o <b>OpenSees</b>.</p>
<ul>
<li>Esboço no estilo do <b>SOLIDWORKS</b>: planos, linhas, relações, cotas inteligentes e membros estruturais.</li>
<li>Abre e grava modelos do <b>SAP2000</b> (.$2k / .s2k / .sdb) com perfis, cargas e combinações.</li>
<li>Análise de 1ª e 2ª ordem, flambagem e 2ª ordem inelástica; solver interno quando não há OpenSees.</li>
<li>Verificação pela AISC 360-16, AISC ASD 89, NBR 8800 e outras; vento pela NBR 6123.</li>
<li>Resultados na vista 3D, relatório (PowerPoint, SMath) e memória de cálculo em Word.</li>
</ul>
<p><b>Autor:</b> {AUTOR}</p>
<p><b>Código-fonte (GitHub):</b> <a href="{GITHUB}">{GITHUB}</a><br>
<b>Página do projeto:</b> <a href="{PAGINA}">{PAGINA}</a></p>
<p><b>Licença:</b> MIT — uso, cópia e modificação livres, mantendo o aviso de autoria.</p>
<p style="color:gray">Feito com Python, PySide6 (Qt), PyVista (VTK), NumPy e OpenSeesPy.</p>
"""


class DialogoSobre(QDialog):
    def __init__(self, pai=None):
        super().__init__(pai)
        self.setWindowTitle("Saiba mais — OpenFriM")
        self.resize(560, 480)
        lay = QVBoxLayout(self)
        self.texto = QTextBrowser()
        self.texto.setOpenExternalLinks(True)          # o link abre no navegador
        self.texto.setHtml(texto_sobre())
        lay.addWidget(self.texto)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
