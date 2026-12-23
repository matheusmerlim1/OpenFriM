"""Painel Membro estrutural: perfil, rotação, ponto de inserção e o perfil atual da linha."""
from __future__ import annotations
import numpy as np
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QPushButton, QSpinBox, QToolButton, QVBoxLayout, QWidget)
from interface.esboco.constantes import NO_MODELO
from interface.esboco.paineis import _cabecalho, botao_recarregar, _spin


class PainelMembro(QWidget):
    """PropertyManager do Membro estrutural: perfil + linhas do esboço."""
    ok = Signal()
    cancelar = Signal()
    recarregar = Signal()            # Recarregar (Ctrl+B): aplica sem fechar
    perfil_mudou = Signal()          # norma / tipo / tamanho trocou: a prévia 3D acompanha
    adicionar = Signal()             # Por coordenadas: Adicionar barra (22/dez)
    modo_mudou = Signal(str)         # "linhas" | "coord"
    remover_segmentos = Signal(list) # Segmentos do caminho: tirar do grupo ativo (Del / botão direito)
    segmento_clicado = Signal(int)   # item da lista clicado: destacar a linha na vista

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        h, self.lb_titulo = _cabecalho("Membro estrutural", self.ok, self.cancelar)
        self.lb_titulo.setWordWrap(True)                       # "Membro estrutural — pilar de concreto" (23/dez)
        self.bt_recarregar = botao_recarregar(h, self.recarregar)
        v.addLayout(h)
        from interface.esboco import membro_coordenadas as MC   # um botão só: linhas do esboço ou coordenadas
        MC.criar_modo(self, v)
        lb = self.lb_ajuda = QLabel(MC.AJUDA[MC.LINHAS])
        lb.setWordWrap(True)
        lb.setStyleSheet("color: #555;")
        v.addWidget(lb)
        self._atual = None
        g = QGroupBox("Seleção (como no SOLIDWORKS: norma › tipo › tamanho)")
        f = QFormLayout(g)
        self.bt_editar = QPushButton("Editar…")
        self.bt_editar.setToolTip("Editar o perfil: forma, dimensões e raio de concordância — as propriedades (área, "
                                  "inércias, módulos, J, Cw) são recalculadas e o perfil vira uma seção nova do "
                                  "modelo")
        self.bt_editar.clicked.connect(lambda: self.editar_perfil())
        from interface.seletor_perfil import SeletorPerfil           # norma › tipo › tamanho + Buscar (18/dez)
        self.sel = SeletorPerfil(rotulos=("Norma", "Tipo"), busca=True, forma="form", extra=self.bt_editar)
        self.cb_norma, self.cb_tipo, self.cb_perfil = self.sel.cb_grupo, self.sel.cb_sub, self.sel.cb_perfil
        for cb in (self.cb_norma, self.cb_tipo, self.cb_perfil):
            cb.setMinimumContentsLength(8)
        self.busca = self.sel.busca                            # todas as normas
        f.addRow(self.sel)
        hm = QHBoxLayout()                                     # material: como no SW, abre o diálogo Material
        self.lb_material = QLabel("A36")
        self.lb_material.setWordWrap(True)
        self.bt_material = QPushButton("Material…")
        self.bt_material.setToolTip("Escolher o material do perfil na biblioteca (aços das normas e as bibliotecas "
                                    "do SOLIDWORKS instalado). O mesmo perfil em outro material vira a seção "
                                    "<perfil>-<material>.")
        self.bt_material.clicked.connect(lambda: self.escolher_material())
        hm.addWidget(self.lb_material, 1)
        hm.addWidget(self.bt_material)
        f.addRow("Material", hm)
        self._material, self._mat_props, self._m = "A36", None, None
        self.lb_perfil = QLabel()
        self.lb_perfil.setWordWrap(True)
        self.lb_perfil.setStyleSheet("color: #9aa5ad; font-size: 8pt;")
        f.addRow(self.lb_perfil)
        v.addWidget(g)
        from interface.esboco import membro_grupos as MGU      # grupos do mesmo perfil (22/dez, SOLIDWORKS)
        MGU.criar_grupos(self, v)
        self._criar_andaime(v)
        MGU.criar_configuracoes(self, v)
        MGU.criar_canto(self, v)
        self.sel.textChanged.connect(self._perfil_mudou)
        # Localizar perfil (SOLIDWORKS): ponto da seção por onde passa a linha + ângulo de rotação
        from interface.perfil_ui import SeletorInsercao
        g = QGroupBox("Alinhamento do perfil")
        gv = QVBoxLayout(g)
        self.seletor = SeletorInsercao()
        gv.addWidget(self.seletor)
        h = QHBoxLayout()
        h.addWidget(QLabel("Rotação"))
        self.sp_ang = _spin(-360, 360, "°", 1, 0.0)
        self.sp_ang.setButtonSymbols(QDoubleSpinBox.UpDownArrows)
        self.sp_ang.setSingleStep(90)
        h.addWidget(self.sp_ang, 1)
        for a in (0, 90, 180, 270):
            b = QToolButton()
            b.setText(f"{a}°")
            b.clicked.connect(lambda *_, a=a: self.sp_ang.setValue(a))
            h.addWidget(b)
        gv.addLayout(h)
        MGU.criar_espelho(self, gv)
        self.ck_ver3d = QCheckBox("Mostrar o perfil em 3D (forma real)")
        self.ck_ver3d.setChecked(True)
        gv.addWidget(self.ck_ver3d)
        v.addWidget(g)
        self.sp_ang.valueChanged.connect(lambda a: self.seletor.definir(ang=a))
        MC.criar_pontas(self, v)
        MC.definir_modo(self, MC.LINHAS)
        from interface.recolher import todas
        todas(self)                                            # caixas recolhem pelo título, como no SOLIDWORKS


    def _criar_andaime(self, v):
        """Tubo de andaime (15/dez): a linha vira N tubos juntos (feixe) de Ø × parede — uma barra só, com área e
        inércias somadas; troca 3 tubos por 2 ou 5 sem redesenhar."""
        from interface.icones import icone
        from nucleo import andaime as A
        g = self.g_andaime = QGroupBox("Andaime — tubos na linha")
        f = QFormLayout(g)
        self.bt_andaime = QToolButton()
        self.bt_andaime.setCheckable(True)
        self.bt_andaime.setIcon(icone("andaime"))
        self.bt_andaime.setIconSize(QSize(28, 28))
        self.bt_andaime.setText("Tubo de andaime")
        self.bt_andaime.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.bt_andaime.setToolTip("Ligado: as linhas viram tubo de andaime com o nº de tubos juntos, o diâmetro e a "
                                   "parede abaixo (no lugar do perfil escolhido acima)")
        f.addRow(self.bt_andaime)
        self.sp_tubos = QSpinBox()
        self.sp_tubos.setRange(1, 20)
        self.sp_tubos.setSuffix(" tubo(s)")
        self.sp_d = _spin(5.0, 2000.0, " mm", 1, A.TUBO_D)
        self.sp_t = _spin(0.5, 200.0, " mm", 1, A.TUBO_T)
        f.addRow("Tubos na linha", self.sp_tubos)
        f.addRow("Diâmetro", self.sp_d)
        f.addRow("Parede", self.sp_t)
        self.bt_andaime.toggled.connect(self._andaime_mudou)
        for w in (self.sp_tubos, self.sp_d, self.sp_t):
            w.valueChanged.connect(self._andaime_mudou)
        v.addWidget(g)
        self._andaime_mudou()

    def andaime(self) -> tuple | None:
        """(nº de tubos, Ø, parede) se o Tubo de andaime está ligado."""
        if not self.bt_andaime.isChecked():
            return None
        return self.sp_tubos.value(), self.sp_d.value(), self.sp_t.value()

    def definir_andaime(self, n: int | None, D: float = 48.3, t: float = 3.2):
        """Liga o Tubo de andaime com n tubos Ø D × t (None desliga)."""
        for w, x in ((self.sp_tubos, n or 1), (self.sp_d, D), (self.sp_t, t)):
            w.blockSignals(True)
            w.setValue(x)
            w.blockSignals(False)
        self.bt_andaime.setChecked(n is not None)
        self._andaime_mudou()

    def _andaime_mudou(self, *_):
        from nucleo import andaime as A
        tub = self.andaime()
        for w in (self.sp_tubos, self.sp_d, self.sp_t):
            w.setEnabled(tub is not None)
        for w in (self.cb_norma, self.cb_tipo, self.cb_perfil, self.bt_editar):
            w.setEnabled(tub is None)
        if tub is None:
            self._perfil_mudou(self.cb_perfil.currentText())
            return
        try:
            sec = A.dados_tubo(tub[1], tub[2], tub[0], self._material or "A36")
        except ValueError as e:
            self.lb_perfil.setText(str(e))
            return
        self.lb_perfil.setText(f"{sec['SectionName']}: {tub[0]} tubo(s) Ø{tub[1]:g} × {tub[2]:g} mm juntos — "
                               f"A = {sec['Area'] / 100:.1f} cm²")
        self.seletor.definir(secao=sec)
        self.perfil_mudou.emit()

    def perfil_escolhido(self, m) -> str:
        """Nome da seção que o ✓ usa: o tubo de andaime (criado no modelo) ou o perfil do seletor."""
        from nucleo import andaime as A
        tub = self.andaime()
        if tub:
            return A.secao_tubo(m, tub[1], tub[2], tub[0])
        from interface.esboco import membro_concreto as MCO
        nome = self.cb_perfil.currentText().strip()
        return MCO.perfil_escolhido(self, m, nome) or nome

    def mostrar_atual(self, k: int | None, ln: dict | None, m=None):
        """Mostra o perfil que a linha k já tem (nome, material, dimensões, rotação e alinhamento)."""
        self._atual = None
        if ln is None:
            self.lb_atual.setText("Clique numa linha (na vista ou na lista) para ver o perfil que ela já tem.")
            self.bt_usar.setEnabled(False)
            return
        L = float(np.linalg.norm(ln["b"] - ln["a"]))
        nome = ln.get("perfil") or ""
        if not nome:
            self.lb_atual.setText(f"<b>L{k + 1}</b> ({L:.0f} mm): <i>sem perfil</i> — ainda não é membro.")
            self.bt_usar.setEnabled(False)
            return
        sec = (m.secoes.get(nome) if m is not None else None) or {}
        mat = sec.get("Material", "")
        dims = []
        if sec.get("t3"):
            dims.append(f"d = {sec['t3']:.0f} mm")
        if sec.get("t2"):
            dims.append(f"bf = {sec['t2']:.0f} mm")
        if sec.get("Area"):
            dims.append(f"A = {sec['Area'] / 100:.1f} cm²")
        extra = []
        if ln.get("ang"):
            extra.append(f"rotação {ln['ang']:g}°")
        if ln.get("cardinal") not in (None, 10):
            extra.append(f"ponto de inserção {ln['cardinal']}")
        self.lb_atual.setText(f"<b>L{k + 1}</b> ({L:.0f} mm): <b>{nome}</b>" + (f" ({mat})" if mat else "")
                              + ("<br>" + ", ".join(dims) if dims else "")
                              + ("<br>" + ", ".join(extra) if extra else ""))
        self._atual = (nome, mat, ln.get("ang") or 0.0)
        self.bt_usar.setEnabled(True)

    def usar_atual(self):
        if not self._atual:
            return False
        nome, mat, ang = self._atual
        if mat:
            self.definir_material(mat)
        sec = (self._m.secoes.get(nome) if self._m is not None else None) or {}
        if sec.get("Shape") == "Pipe" and nome.startswith("TUBO "):            # tubo de andaime: nº de tubos
            self.definir_andaime(int(sec.get("Tubos", 1)), float(sec["t3"]), float(sec["tw"]))
        else:
            self.definir_andaime(None)
        self.definir_perfil(nome)
        self.sp_ang.setValue(float(ang))
        return True

    # ---- perfil em grupos --------------------------------------------------------------------------------------
    def carregar_materiais(self, m, atual: str | None = None):
        from nucleo.modelador import material_padrao
        self._m = m
        self.definir_material(atual or self._material or material_padrao(m))

    def definir_material(self, nome: str, props: dict | None = None):
        """Material do membro: nome no modelo (+ propriedades, se veio da biblioteca e ainda não está no modelo)."""
        from nucleo.materiais import procurar
        from nucleo.modelador import MATERIAIS_PADRAO
        self._material, self._mat_props = nome, props
        from interface.esboco import membro_concreto as MCO
        if MCO._e_mat_concreto(self, nome):                     # concreto: fck no lugar do Fy
            return MCO.definir_material_concreto(self, nome)
        d = props or (self._m.materiais.get(nome) if self._m is not None else None) or MATERIAIS_PADRAO.get(nome)
        if d is None:
            mt = procurar(nome)
            d = mt.props() if mt is not None and mt.estrutural else {}
        fy = d.get("Fy")
        self.lb_material.setText(f"<b>{nome}</b>" + (f"  (Fy {fy:.1f} MPa)" if fy else ""))
        self.lb_material.setToolTip(d.get("origem", ""))

    def material(self) -> str | None:
        return self._material

    def material_props(self) -> dict | None:
        return self._mat_props

    def escolher_material(self, escolher=None):
        """Botão Material…: diálogo Material (biblioteca › classe › material); OK aplica ao membro."""
        from interface.esboco import membro_concreto as MCO
        if MCO.e_concreto(self):                                 # concreto: diálogo Material concreto
            return MCO.escolher_material(self, escolher)
        from interface.material_ui import escolher_material
        mt = (escolher or escolher_material)(self, self._material, "Material do perfil")
        if mt is not None:
            self.definir_material(mt.nome_modelo, mt.props())
        return mt

    def editar_perfil(self, editar=None):
        """Botão Editar…: diálogo Editar perfil sobre o tamanho escolhido; OK cria a seção editada no modelo e a
        escolhe (os membros criados depois usam ela)."""
        from interface.esboco import membro_concreto as MCO
        if MCO.e_concreto(self):                                 # concreto: diálogo Pilar/Viga de concreto
            return MCO.editar(self, editar)
        from interface.perfil_editar_ui import editar_perfil, nome_livre
        from nucleo.modelador import catalogo, secao_catalogo
        m, nome = self._m, self.cb_perfil.currentText().strip()
        if m is None or not nome:
            return None
        sec = m.secoes.get(nome)
        if sec is None and nome in catalogo():
            sec = secao_catalogo(nome, self._material or "A36")
        if sec is None:
            return None
        mat = sec.get("Material") or self._material or "A36"
        gama = float((m.materiais.get(mat) or {}).get("gama", 7.69729e-5) or 7.69729e-5)
        r = (editar or editar_perfil)(self, sec, nome, mat, catalogo().get(sec.get("Perfil") or nome), gama)
        if not r:
            return None
        novo, s = r
        novo = nome_livre(m, novo)
        s["SectionName"] = novo
        m.secoes[novo] = s
        self.carregar_perfis(m, novo)
        return novo

    @property
    def grupos(self) -> dict:
        """{norma: {tipo: [perfis]}} do seletor."""
        return self.sel.grupos

    def carregar_perfis(self, m, atual: str = ""):
        self._sec_modelo = dict(m.secoes)
        self.carregar_materiais(m, (m.secoes.get(atual) or {}).get("Material"))
        self.sel.carregar(grupos_perfis(m), "")
        self.definir_perfil(atual or next(iter(m.secoes), ""))

    def definir_perfil(self, nome: str):
        """Posiciona norma/tipo/tamanho no perfil dado (prefere o grupo do catálogo ao "No modelo")."""
        antes = self.sel.text()
        self.sel.setText(nome)
        if self.sel.text() == antes:                           # mesmo nome: o seletor não avisa — atualiza aqui
            self._perfil_mudou(antes)

    def _perfil_mudou(self, nome):
        from nucleo.modelador import catalogo
        if getattr(self, "bt_andaime", None) is not None and self.bt_andaime.isChecked():
            return                                             # tubo de andaime manda na seção
        from interface.esboco import membro_concreto as MCO
        if hasattr(self, "seletor") and MCO.perfil_mudou(self, nome):     # concreto (23/dez)
            return
        c = catalogo().get(nome) if nome else None            # caixa vazia (janela abrindo): sem ler o catálogo
        sec = getattr(self, "_sec_modelo", {}).get(nome)
        if sec is not None and sec.get("Material") and hasattr(self, "lb_material"):   # seção do modelo
            self.definir_material(sec["Material"])
        if sec is None and c:
            from nucleo.modelador import secao_catalogo
            try:
                sec = secao_catalogo(nome, "A36")
            except Exception:
                sec = None
        if sec and hasattr(self, "seletor"):
            self.seletor.definir(secao=sec)
            self.perfil_mudou.emit()
        if c:
            self.lb_perfil.setText(f"{c.get('familia', '')}: d = {c['d']:.0f} mm, bf = {c.get('bf', 0):.0f} mm, "
                                   f"A = {c['A'] / 100:.1f} cm², massa ≈ {c['A'] * 7.85e-3:.1f} kg/m")
        elif nome in getattr(self, "_sec_modelo", {}):
            self.lb_perfil.setText("Seção definida no modelo (aba Seções).")
        else:
            self.lb_perfil.setText("")


def grupos_perfis(m=None) -> dict:
    """{norma: {tipo: [perfis]}} — norma e tipo saem da família do catálogo ("W (AISC)" → AISC › W); os perfis em
    ordem de massa. Primeiro grupo: as seções que já estão no modelo."""
    import re

    from nucleo.modelador import catalogo
    g: dict = {}
    if m is not None and m.secoes:
        tipos: dict = {}
        for nome in m.secoes:
            t = re.match(r"[A-Za-z]+", nome)
            tipos.setdefault(t.group(0) if t else "Outros", []).append(nome)
        g[NO_MODELO] = dict(sorted(tipos.items()))
    por = {}
    for nome, c in catalogo().items():
        fam = c.get("familia", "Outros (catálogo)")
        mm = re.match(r"(.+?)\s*\((.+)\)", fam)
        tipo, norma = (mm.group(1), mm.group(2)) if mm else (fam, "Catálogo")
        por.setdefault(norma, {}).setdefault(tipo, []).append(((c.get("d", 0), c.get("A", 0)), nome))
    ordem = ["AISC", "Gerdau", "ArcelorMittal", "DIN 1025"]
    for norma in sorted(por, key=lambda n: (ordem.index(n) if n in ordem else 99, n)):
        g[norma] = {t: [n for _, n in sorted(v)] for t, v in sorted(por[norma].items())}
    from nucleo.concreto import biblioteca as B                  # pilares e vigas típicos (23/dez)
    g[B.NORMA] = B.tipos()
    return g
