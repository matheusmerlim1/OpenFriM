"""Membro estrutural num botão só (22/dez, como o PropertyManager do SOLIDWORKS): no topo do painel o usuário escolhe
"Linhas do esboço" ou "Por coordenadas". Por coordenadas, a caixa Pontas (X, Y, Z) cria a barra com o MESMO perfil,
material, alinhamento e rotação escolhidos no painel; as caixas que não valem no modo escolhido somem e todas as
caixas recolhem pelo título (setinha), como no SOLIDWORKS."""
from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton

LINHAS, COORD = "linhas", "coord"
AJUDA = {LINHAS: "Escolha o perfil e clique nas linhas do esboço na vista (clique de novo tira). Linha que já é "
                 "membro troca de perfil. ✓ cria as barras ligadas nas pontas e nos cruzamentos.",
         COORD: "Escolha o perfil, digite início e fim (X, Y, Z em mm — ou cole \"X, Y, Z\" num campo) e clique em "
                "Adicionar barra; a próxima começa onde esta acabou. ✓ adiciona a barra digitada e fecha."}


def colar_ponto(es) -> bool:
    """Um dos campos com as três coordenadas ("1000, 0, 2500", "1000;0;2500", colado de planilha) → uma em cada
    campo. Número só (mesmo com vírgula decimal) fica como está."""
    from nucleo.unidades_texto import ponto_mm
    from interface.editor_abas.util import fmt
    for e in es:
        t = e.text().strip()
        if not (any(c in t for c in ";\t ") or t.count(",") >= 2):
            continue
        try:
            p = ponto_mm(t)
        except ValueError:
            continue
        for w, v in zip(es, p):
            w.setText(fmt(v, 3))
        return True
    return False


def pontas(pm) -> tuple[list[float], list[float]]:
    """(início, fim) digitados no painel, em mm (ValueError se algum campo não é número)."""
    from interface.editor_abas.util import num
    colar_ponto(pm.e_p1)
    colar_ponto(pm.e_p2)
    try:
        return [num(e.text()) for e in pm.e_p1], [num(e.text()) for e in pm.e_p2]
    except (TypeError, ValueError):
        raise ValueError("digite números em X, Y e Z (mm) do início e do fim") from None


def criar_modo(pm, v) -> QGroupBox:
    """Caixa "Tipo de membro" (topo do painel): Linhas do esboço | Por coordenadas."""
    g = QGroupBox("Tipo de membro")
    h = QHBoxLayout(g)
    pm.rb_linhas = QRadioButton("Linhas do esboço")
    pm.rb_coord = QRadioButton("Por coordenadas")
    pm.rb_linhas.setToolTip("As linhas do esboço clicadas na vista viram barras com o perfil")
    pm.rb_coord.setToolTip("Barra pelas pontas: início e fim X, Y, Z (mm), com o perfil escolhido abaixo")
    pm.rb_linhas.setChecked(True)
    h.addWidget(pm.rb_linhas)
    h.addWidget(pm.rb_coord)
    pm.rb_linhas.toggled.connect(lambda *_: definir_modo(pm, modo(pm)))
    pm.g_modo = g
    v.addWidget(g)
    return g


def criar_pontas(pm, v) -> QGroupBox:
    """Caixa "Pontas (X, Y, Z)": início, fim e Adicionar barra (sinal pm.adicionar)."""
    g = QGroupBox("Pontas (X, Y, Z em mm)")
    g.setToolTip("Início e fim da barra; cria os nós que faltarem e liga nas barras que cruzam")
    gl = QGridLayout(g)
    pm.e_p1 = [QLineEdit("0") for _ in range(3)]
    pm.e_p2 = [QLineEdit("0") for _ in range(3)]
    for es in (pm.e_p1, pm.e_p2):
        for e in es:
            e.setToolTip("mm — vírgula ou ponto decimal; cole \"X, Y, Z\" ou \"X; Y; Z\" num campo só")
            e.editingFinished.connect(lambda es=es: colar_ponto(es))
    for c, rot in enumerate("XYZ"):
        gl.addWidget(QLabel(rot), 0, c + 1)
    gl.addWidget(QLabel("Início"), 1, 0)
    gl.addWidget(QLabel("Fim"), 2, 0)
    for c in range(3):
        gl.addWidget(pm.e_p1[c], 1, c + 1)
        gl.addWidget(pm.e_p2[c], 2, c + 1)
    pm.bt_adicionar = QPushButton("Adicionar barra")
    pm.bt_adicionar.setToolTip("Cria a barra com o perfil, o material, o alinhamento e a rotação do painel (Ctrl+Z "
                               "desfaz)")
    pm.bt_adicionar.clicked.connect(pm.adicionar)
    gl.addWidget(pm.bt_adicionar, 3, 0, 1, 4)
    pm.g_pontas = g
    v.addWidget(g)
    return g


def modo(pm) -> str:
    return COORD if pm.rb_coord.isChecked() else LINHAS


def definir_modo(pm, md: str):
    """Mostra só as caixas do modo: linhas → Configurações (segmentos), canto, Andaime (só no modo tubo);
    coordenadas → Pontas (os Grupos ficam: a barra digitada entra no grupo ativo)."""
    (pm.rb_coord if md == COORD else pm.rb_linhas).setChecked(True)
    coord = md == COORD
    for g in (pm.g_atual, pm.g_linhas, getattr(pm, "g_canto", None)):
        if g is not None:
            g.setVisible(not coord)
    pm.g_andaime.setVisible(not coord and getattr(pm, "modo_tubo", False))   # só no Tubo de andaime (aba 3)
    pm.g_pontas.setVisible(coord)
    pm.lb_ajuda.setText(AJUDA[md])
    pm.modo_mudou.emit(md)
