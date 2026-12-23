"""Tubo de andaime no painel Membro estrutural (15/dez; separado em 23/dez: "essa informação tem que ficar na aba
treliça andaime … em perfil é tudo relacionado a estrutura metálica, andaime é tudo de andaime").

Botão "Tubo de andaime" da aba 3 Treliça e pau de carga → o mesmo PropertyManager (linhas do esboço, grupos, material,
✓), com o tubo no lugar do seletor norma › tipo › tamanho, na mesma caixa "Seleção" e com o mesmo "Editar…"
(padrão das abas, 23/dez): tubo (Ø × parede, com os tubos soltos da EN 12811-1 4.2: aço 48,3 × 3,2 e alumínio
48,3 × 4,0), tubos na linha (feixe: N tubos juntos numa barra só, área e inércias somadas). Aberto pela aba 2 Perfil,
o painel mostra o seletor de perfis (só estrutura metálica). A seção é nucleo.andaime.secao_tubo
("TUBO 48.3x3.2 x3"), a mesma de antes: modelos antigos abrem iguais."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QFormLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox, QWidget

from interface.esboco.paineis import _spin

PERSONALIZADO = "Personalizado"
TUBOS = {"Ø48,3 × 3,2 — aço (EN 12811-1 4.2.1.2)": (48.3, 3.2),
         "Ø48,3 × 4,0 — alumínio (EN 12811-1 4.2.2.1)": (48.3, 4.0),
         PERSONALIZADO: None}


TITULO_TUBO = "Seleção (tubo de andaime: tubo › tubos na linha)"


def criar(pm, fs):
    """Parâmetros do tubo dentro da caixa Seleção (fs = o formulário dela), no lugar do seletor de perfil, com o
    mesmo "Editar…" à direita do tamanho (escondidos fora do modo tubo)."""
    from nucleo import andaime as A
    g = pm.g_andaime = QWidget()
    f = QFormLayout(g)
    f.setContentsMargins(0, 0, 0, 0)
    pm.modo_tubo = False
    pm._tubo_ligado = False
    pm.cb_tubo = QComboBox()
    pm.cb_tubo.addItems(list(TUBOS))
    pm.cb_tubo.setToolTip("Tubos soltos de andaime de tubo e abraçadeira; Personalizado = Ø e parede abaixo")
    ht = QHBoxLayout()                                     # "Tubo" … Editar…; a lista embaixo, na largura toda
    ht.addWidget(QLabel("Tubo"))
    ht.addStretch(1)
    pm.bt_editar_tubo = QPushButton("Editar…")
    pm.bt_editar_tubo.setToolTip("Editar o tubo: Ø e parede quaisquer (Personalizado)")
    pm.bt_editar_tubo.clicked.connect(lambda: editar(pm))
    ht.addWidget(pm.bt_editar_tubo)
    f.addRow(ht)
    f.addRow(pm.cb_tubo)
    pm.sp_tubos = QSpinBox()
    pm.sp_tubos.setRange(1, 20)
    pm.sp_tubos.setSuffix(" tubo(s)")
    pm.sp_d = _spin(5.0, 2000.0, " mm", 1, A.TUBO_D)
    pm.sp_t = _spin(0.5, 200.0, " mm", 1, A.TUBO_T)
    f.addRow("Tubos na linha", pm.sp_tubos)
    f.addRow("Diâmetro", pm.sp_d)
    f.addRow("Parede", pm.sp_t)
    pm.cb_tubo.currentTextChanged.connect(lambda *_: _preset(pm))
    for w in (pm.sp_tubos, pm.sp_d, pm.sp_t):
        w.valueChanged.connect(pm._andaime_mudou)
    for w in (pm.sp_d, pm.sp_t):
        w.valueChanged.connect(lambda *_: _sincronizar_preset(pm))
    fs.addRow(g)
    g.setVisible(False)


def editar(pm):
    """Editar… do tubo (como o Editar… do perfil): passa a Personalizado e põe o cursor no diâmetro."""
    pm.cb_tubo.setCurrentText(PERSONALIZADO)
    pm.sp_d.setFocus()
    pm.sp_d.selectAll()


def _preset(pm):
    dt = TUBOS.get(pm.cb_tubo.currentText())
    if dt is None:
        return
    for w, x in zip((pm.sp_d, pm.sp_t), dt):
        w.blockSignals(True)
        w.setValue(x)
        w.blockSignals(False)
    pm._andaime_mudou()


def _sincronizar_preset(pm):
    """Ø/parede digitados: a lista mostra o tubo que bate (ou Personalizado)."""
    alvo = next((k for k, dt in TUBOS.items() if dt and abs(dt[0] - pm.sp_d.value()) < 1e-6
                 and abs(dt[1] - pm.sp_t.value()) < 1e-6), PERSONALIZADO)
    pm.cb_tubo.blockSignals(True)
    pm.cb_tubo.setCurrentText(alvo)
    pm.cb_tubo.blockSignals(False)


def modo_tubo(pm, ligado: bool):
    """Painel no modo Tubo de andaime (aba 3) ou estrutura metálica (aba 2: sem a caixa do andaime)."""
    pm.modo_tubo = bool(ligado)
    from interface.esboco import membro_coordenadas as MC
    pm.g_andaime.setVisible(pm.modo_tubo and MC.modo(pm) != MC.COORD)
    pm.sel.setVisible(not pm.modo_tubo)
    pm.g_selecao.setTitle(TITULO_TUBO if pm.modo_tubo else pm.titulo_selecao)
    definir_andaime(pm, 1 if ligado else None, pm.sp_d.value(), pm.sp_t.value())


def andaime(pm) -> tuple | None:
    """(nº de tubos, Ø, parede) se o Tubo de andaime está ligado."""
    if not pm._tubo_ligado:
        return None
    return pm.sp_tubos.value(), pm.sp_d.value(), pm.sp_t.value()


def definir_andaime(pm, n: int | None, D: float = 48.3, t: float = 3.2):
    """Liga o Tubo de andaime com n tubos Ø D × t (None desliga)."""
    for w, x in ((pm.sp_tubos, n or 1), (pm.sp_d, D), (pm.sp_t, t)):
        w.blockSignals(True)
        w.setValue(x)
        w.blockSignals(False)
    _sincronizar_preset(pm)
    pm._tubo_ligado = n is not None
    andaime_mudou(pm)


def andaime_mudou(pm):
    from nucleo import andaime as A
    tub = andaime(pm)
    for w in (pm.sp_tubos, pm.sp_d, pm.sp_t, pm.cb_tubo, pm.bt_editar_tubo):
        w.setEnabled(tub is not None)
    for w in (pm.cb_norma, pm.cb_tipo, pm.cb_perfil, pm.bt_editar):
        w.setEnabled(tub is None)
    if tub is None:
        pm._perfil_mudou(pm.cb_perfil.currentText())
        return
    try:
        sec = A.dados_tubo(tub[1], tub[2], tub[0], pm._material or "A36")
    except ValueError as e:
        pm.lb_perfil.setText(str(e))
        return
    pm.lb_perfil.setText(f"{sec['SectionName']}: {tub[0]} tubo(s) Ø{tub[1]:g} × {tub[2]:g} mm juntos — "
                         f"A = {sec['Area'] / 100:.1f} cm²")
    pm.seletor.definir(secao=sec)
    pm.perfil_mudou.emit()
