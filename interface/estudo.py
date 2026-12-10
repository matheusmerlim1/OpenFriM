"""Estudo no estilo do SOLIDWORKS Simulation.

- ArvoreEstudo: árvore do estudo (Peças por perfil, Acessórios de fixação, Cargas externas por padrão, Combinações).
  Clique = mostra/destaca na vista 3D; duplo clique ou botão direito › Editar = abre o PropertyManager;
  caixa de cada padrão = mostra ou esconde as cargas dele na vista "Cargas (todas)".
- PainelPM: PropertyManager com ✓ / ✗ no topo. Seleção feita clicando nos nós/barras da vista 3D (clicar de novo
  tira da lista), tipo de fixação, força/momento nos nós (componentes), carga distribuída nas barras (direção, valor,
  trecho, "por item" ou "total" repartido).
"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout,
                               QGridLayout, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu,
                               QPushButton, QRadioButton, QStyle, QToolButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from nucleo import cargas_norma as CN
from nucleo import modelador as M
from nucleo.conversor_sap import DIRECOES, CargaBarra, Padrao

CORES_PADRAO = ["#d81b60", "#1e88e5", "#43a047", "#fb8c00", "#8e24aa", "#00897b", "#f4511e", "#3949ab", "#7cb342",
                "#6d4c41", "#00acc1", "#5e35b1"]
DIRECOES_TELA = {"Gravidade (−Z)": "Gravity", "X global": "X", "Y global": "Y", "Z global": "Z"}
GDL = ("U1", "U2", "U3", "R1", "R2", "R3")


def fmt(v, c=2) -> str:
    return f"{v:.{c}f}".rstrip("0").rstrip(".").replace(".", ",") if abs(v) >= 10 ** -c / 2 else "0"


def cor_padrao(m, p) -> str:
    return CORES_PADRAO[list(m.padroes).index(p) % len(CORES_PADRAO)] if p in m.padroes else "#d81b60"


def nome_apoio(r) -> str:
    r = tuple(bool(x) for x in r)
    for k, v in M.APOIOS.items():
        if v == r:
            return k
    return "Restrito: " + " ".join(g for g, x in zip(GDL, r) if x)


def texto_link(m, k) -> str:
    """Rígido — nós 29–30 (163 mm)."""
    lk = m.links[k]
    gdl = m.props_link.get(lk["prop"], {}).get("gdl", [True] * 6)
    L = float(np.linalg.norm(m.juntas[lk["j"]] - m.juntas[lk["i"]])) if lk["i"] in m.juntas and lk["j"] in m.juntas else 0
    tipo = M.tipo_link(gdl)
    tipo = f"{tipo} ({lk['prop']})" if tipo == "Personalizado" else tipo
    gap = " gap" if m.props_link.get(lk["prop"], {}).get("tipo") == "Gap" else ""
    return f"{tipo}{gap} — nós {m.nome_junta(lk['i'])}–{m.nome_junta(lk['j'])} " +         (f"({L:.0f} mm)" if L >= 0.5 else "(mesmo lugar)")


def texto_nodal(j, F) -> str:
    f = ", ".join(f"{e} = {fmt(v / 1e3)}" for e, v in zip(("Fx", "Fy", "Fz"), F[:3]) if abs(v) > 1e-9)
    mo = ", ".join(f"{e} = {fmt(v / 1e6)}" for e, v in zip(("Mx", "My", "Mz"), F[3:]) if abs(v) > 1e-9)
    return f"Nó {j}: " + "; ".join(x for x in (f and f + " kN", mo and mo + " kN·m") if x)


def texto_dist(m, c: CargaBarra) -> str:
    a, b, qa, qb = c.trechos[0]
    q = fmt(qa) if abs(qa - qb) < 1e-9 else f"{fmt(qa)} a {fmt(qb)}"
    bb = m.barras.get(c.barra)
    L = float(np.linalg.norm(m.juntas[bb["j"]] - m.juntas[bb["i"]])) if bb else 0.0
    trecho = "" if a < 0.5 and abs(b - L) < 0.5 else f", de {a:.0f} a {b:.0f} mm"
    extra = f" (+{len(c.trechos) - 1} trecho(s))" if len(c.trechos) > 1 else ""
    F = sum((b_ - a_) * (qa_ + qb_) / 2 for a_, b_, qa_, qb_ in c.trechos) / 1e3     # kN/m × mm → N → kN
    return (f"Barra {m.nome_barra(c.barra)}: {q} kN/m, {nome_direcao(c.direcao)}{trecho}{extra} "
            f"→ força {fmt(F)} kN")


def texto_area(m, c) -> str:
    """Carga de área: q, direção e a força aplicada (q × área)."""
    from nucleo.areas import area_poligono
    A = area_poligono(np.array([m.juntas[j] for j in m.areas[c.area]["nos"]])) if c.area in m.areas else 0.0
    return (f"Área {c.area}: {fmt(c.q * 1e3)} kN/m² × {fmt(A / 1e6)} m², {nome_direcao(c.direcao)} "
            f"→ força {fmt(c.q * A / 1e3)} kN")


def texto_resultante(F) -> str:
    """ΣFx, ΣFy, ΣFz (kN) — só os componentes não nulos."""
    t = [f"Σ{e} = {fmt(v)}" for e, v in zip(("Fx", "Fy", "Fz"), F) if abs(v) > 1e-6]
    return ("; ".join(t) + " kN") if t else "resultante nula"


def nome_direcao(v) -> str:
    """Nome da direção global (X, Y, Z, Gravity) ou o vetor, para cargas que vieram em eixo local do SAP2000."""
    try:
        return M.direcao_nome(v)
    except ValueError:
        return "(" + ", ".join(f"{x:.2f}" for x in v) + ")"


def texto_ponto(m, c) -> str:
    return f"Barra {m.nome_barra(c.barra)}: {fmt(c.P / 1e3)} kN a {c.dist:.0f} mm do nó I, {nome_direcao(c.direcao)}"


# ---------------------------------------------------------------------------------------------------------------
class ArvoreEstudo(QTreeWidget):
    escolheu = Signal(object)          # chave do item clicado
    editar = Signal(object)            # duplo clique / menu Editar
    excluir = Signal(object)
    acao = Signal(str, object)         # ("fixacao" | "nodal" | "dist" | "novo_padrao" | "peso_proprio", chave)
    marcou = Signal()                  # padrões visíveis mudaram
    passou = Signal(object)            # chave do item sob o mouse (None ao sair) — realça o plano na vista

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderHidden(True)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self.itemClicked.connect(lambda it, _c: self.escolheu.emit(it.data(0, Qt.UserRole)))
        self.itemDoubleClicked.connect(self._duplo)
        self.setMouseTracking(True)
        self.itemEntered.connect(lambda it, _c: self.passou.emit(it.data(0, Qt.UserRole)))
        self.itemChanged.connect(self._mudou)
        self.ocultos: set[str] = set()
        self._carregando = False
        self.m = None

    def leaveEvent(self, ev):
        self.passou.emit(None)
        super().leaveEvent(ev)

    def _item(self, pai, texto, chave, icone=None) -> QTreeWidgetItem:
        it = QTreeWidgetItem(pai, [texto])
        it.setData(0, Qt.UserRole, chave)
        if icone is not None:
            it.setIcon(0, self.style().standardIcon(icone))
        return it

    def resultados(self, titulo: str | None, grupos: list, atual: str = "") -> QTreeWidgetItem | None:
        """Pasta "Resultados" (como a do SOLIDWORKS Simulation): grupos = [(nome, [(texto, vista)])]; clique num item
        = mostrar aquele resultado. titulo None = sem análise (a pasta some)."""
        for k in range(self.topLevelItemCount()):
            if self.topLevelItem(k).data(0, Qt.UserRole) == ("grupo_resultados",):
                self.takeTopLevelItem(k)
                break
        if titulo is None:
            return None
        self._carregando = True
        from PySide6.QtGui import QFont
        from interface.esboco_ui import icone
        raiz = self._item(self, titulo, ("grupo_resultados",))
        raiz.setIcon(0, icone("res_tensao", 16))
        raiz.setToolTip(0, "Clique num resultado para mostrá-lo na vista (o mesmo que a aba 5 Resultados)")
        for nome, itens in grupos:
            pai = raiz
            if nome:
                pai = self._item(raiz, nome, ("grupo_res", nome))
            for texto, vista in itens:
                it = self._item(pai, texto, ("resultado", vista))
                if vista == atual:
                    f = QFont(it.font(0))
                    f.setBold(True)
                    it.setFont(0, f)
            pai.setExpanded(True)
        raiz.setExpanded(True)
        self._carregando = False
        return raiz

    def carregar(self, m):
        self.m = m
        abertos = {it.data(0, Qt.UserRole) for it in self._todos() if it.isExpanded()}
        primeira = not self.topLevelItemCount()
        self._carregando = True
        self.clear()
        S = QStyle
        from nucleo import arvore_modelo as A
        from nucleo.esboco import ESBOCO_3D, esboco_do_modelo
        from interface.esboco_ui import icone
        e = esboco_do_modelo(m)
        # FeatureManager do SOLIDWORKS: planos, depois a origem (clique = mostra as linhas; duplo = editar esboço);
        # esboço subdefinido com "(-)", superdefinido com "(+)"
        st = A.estado_seguro(m)
        for pl, ents in A.planos_com_esboco(m):
            n = sum(len(v) for v in ents.values())
            ip = self._item(self, A.prefixo_definicao(ents, st) + pl.nome +
                            (f"  — esboço: {A.resumo(ents)}" if n else ""), ("plano", pl.nome))
            ip.setIcon(0, icone("plano", 16))
            ip.setToolTip(0, "Clique: mostra o plano e as linhas dele. Duplo clique: editar o esboço neste plano.")
            for k in ents["linhas"][:300]:
                il = self._item(ip, A.texto_linha(e["linhas"][k]), ("linha", pl.nome, e["linhas"][k]["id"]))
                il.setIcon(0, icone("linha_centro" if e["linhas"][k].get("centro") else
                                    "construcao" if e["linhas"][k].get("construcao") else "linha", 14))
            for k in ents["arcos"]:
                o = e["arcos"][k]
                ia = self._item(ip, f"A{o['id']}  {'círculo' if o.get('circulo') else 'arco'}"
                                    f"{' — ' + o['perfil'] if o.get('perfil') else ''}", ("arco", pl.nome, o["id"]))
                ia.setIcon(0, icone("circulo" if o.get("circulo") else "arco_3p", 14))
            if len(ents["linhas"]) > 300:
                self._item(ip, f"… mais {len(ents['linhas']) - 300} linha(s)", ("plano", pl.nome))
        it = self._item(self, "Origem", ("origem",))
        it.setIcon(0, icone("normal", 16))
        l3 = A.linhas_3d(m)
        if l3:
            i3 = self._item(self, f"{ESBOCO_3D} — {len(l3)} linha(s)", ("plano", ESBOCO_3D))
            i3.setIcon(0, icone("esboco", 16))
            for k in l3[:300]:
                self._item(i3, A.texto_linha(e["linhas"][k]), ("linha", ESBOCO_3D, e["linhas"][k]["id"]))
        gm = A.grupos_membros(m)
        pecas = self._item(self, f"Membros estruturais — {len(m.barras)} barra(s)", ("grupo_pecas",))
        pecas.setIcon(0, icone("membro", 16))
        for ch, fs in gm.items():
            im = self._item(pecas, A.texto_membro(m, ch, fs), ("membro",) + ch)
            im.setIcon(0, icone("membro", 14))
            im.setToolTip(0, "Clique: realça as barras. Duplo clique: editar (perfil, ponto de inserção, rotação).")
        mats = self._item(self, f"Materiais — {len(m.materiais)}", ("grupo_mat",), S.SP_DirIcon)
        for nm in m.materiais:
            self._item(mats, nm, ("material", nm))
        fix = self._item(self, f"Acessórios de fixação — {len(m.restricoes)}", ("grupo_fix",), S.SP_DirIcon)
        for j, r in sorted(m.restricoes.items()):
            if any(r):
                self._item(fix, f"{nome_apoio(r)} — nó {j}", ("fixacao", j))
        if m.links:
            lks = self._item(self, f"Links — {len(m.links)}", ("grupo_links",))
            lks.setIcon(0, icone("link", 16))
            for k, lk in sorted(m.links.items()):
                lks_i = self._item(lks, texto_link(m, k), ("link", k))
                lks_i.setToolTip(0, "Duplo clique: editar o link (tipo, nós). Botão direito: excluir.")
        cargas = self._item(self, f"Cargas externas — {len(m.padroes)} padrão(ões)", ("grupo_cargas",), S.SP_DirIcon)
        for p, pad in m.padroes.items():
            npt = f", {len(pad.pontos)} pontual(is)" if pad.pontos else ""
            nar = f", {len(pad.areas)} de área" if getattr(pad, "areas", None) else ""
            from nucleo.memoria_mc import resultantes_padrao
            try:
                res = " — " + texto_resultante(resultantes_padrao(m, p))
            except Exception:  # noqa: BLE001 — só texto
                res = ""
            ip = self._item(cargas, f"{p}  ({len(pad.nos)} nodal(is), {len(pad.barras)} distribuída(s){npt}{nar})"
                            f"{res}", ("padrao", p))
            ip.setFlags(ip.flags() | Qt.ItemIsUserCheckable)
            ip.setCheckState(0, Qt.Unchecked if p in self.ocultos else Qt.Checked)
            from PySide6.QtGui import QColor, QIcon, QPixmap
            px = QPixmap(12, 12)
            px.fill(QColor(cor_padrao(m, p)))
            ip.setIcon(0, QIcon(px))
            if pad.peso_proprio:
                self._item(ip, f"Gravidade (peso próprio × {fmt(pad.peso_proprio)})", ("peso_proprio", p))
            if pad.nos:
                tot = np.sum([np.asarray(F[:3], float) for _, F in pad.nos], axis=0) / 1e3
                g = self._item(ip, f"Forças nos nós — {len(pad.nos)} ({texto_resultante(tot)})", ("grupo_nodal", p))
                for k, (j, F) in enumerate(pad.nos):
                    self._item(g, texto_nodal(j, F), ("nodal", p, k))
            if pad.barras:
                tot = sum((b_ - a_) * (qa_ + qb_) / 2 for c in pad.barras for a_, b_, qa_, qb_ in c.trechos) / 1e3
                g = self._item(ip, f"Distribuídas nas barras — {len(pad.barras)} (total {fmt(tot)} kN)",
                               ("grupo_dist", p))
                for k, c in enumerate(pad.barras):
                    self._item(g, texto_dist(m, c), ("dist", p, k))
            if pad.pontos:
                g = self._item(ip, f"Pontuais nas barras — {len(pad.pontos)}", ("grupo_pontual", p))
                for k, c in enumerate(pad.pontos):
                    self._item(g, texto_ponto(m, c), ("pontual", p, k))
            if getattr(pad, "areas", None):
                g = self._item(ip, f"Cargas de área — {len(pad.areas)}", ("grupo_area", p))
                for k, c in enumerate(pad.areas):
                    self._item(g, texto_area(m, c), ("carga_area", p, k))
        comb = self._item(self, f"Combinações — {len(m.combos)}", ("grupo_combos",), S.SP_DirIcon)
        for c, d in m.combos.items():
            fat = " + ".join(f"{fmt(f)}·{p}" for p, f in d["casos"])
            self._item(comb, f"{c} = {fat}", ("combo", c))
        for it in self._todos():
            ch = it.data(0, Qt.UserRole)
            if ch in abertos or (primeira and ch[0] in ("grupo_pecas", "grupo_fix", "grupo_cargas", "grupo_combos")):
                it.setExpanded(True)
        self._carregando = False

    def _todos(self):
        pilha = [self.topLevelItem(k) for k in range(self.topLevelItemCount())]
        while pilha:
            it = pilha.pop()
            yield it
            pilha.extend(it.child(k) for k in range(it.childCount()))

    def item_de(self, chave):
        return next((it for it in self._todos() if it.data(0, Qt.UserRole) == chave), None)

    def padroes_visiveis(self) -> list[str]:
        return [p for p in (self.m.padroes if self.m else []) if p not in self.ocultos]

    def _mudou(self, it, _col):
        if self._carregando:
            return
        ch = it.data(0, Qt.UserRole)
        if ch and ch[0] == "padrao":
            (self.ocultos.discard if it.checkState(0) == Qt.Checked else self.ocultos.add)(ch[1])
            self.marcou.emit()

    def _duplo(self, it, _c):
        ch = it.data(0, Qt.UserRole)
        if ch and ch[0] in ("fixacao", "link", "nodal", "dist", "peso_proprio", "plano", "linha", "arco", "membro",
                            "material", "grupo_pecas", "secao"):
            self.editar.emit(ch)

    def _menu(self, pos):
        it = self.itemAt(pos)
        ch = it.data(0, Qt.UserRole) if it else ("grupo_cargas",)
        mn = QMenu(self)
        p = ch[1] if len(ch) > 1 and ch[0] not in ("fixacao", "link", "secao", "combo") else None
        if ch[0] in ("plano", "linha", "arco"):
            mn.addAction("Editar esboço neste plano", lambda: self.editar.emit(("plano", ch[1])))
        if ch[0] == "membro":
            mn.addAction("Editar membro estrutural…", lambda: self.editar.emit(ch))
        if ch[0] in ("membro", "grupo_pecas"):                   # como o "Editar material" do SW
            mn.addAction("Editar material…", lambda: self.acao.emit("material", ch))
            mn.addAction("Editar perfil…", lambda: self.acao.emit("editar_perfil", ch))
        if ch[0] in ("grupo_pecas", "plano"):
            mn.addAction("Novo membro estrutural…", lambda: self.acao.emit("membro", None))
        if ch[0] in ("grupo_fix", "fixacao"):
            mn.addAction("Nova fixação…", lambda: self.acao.emit("fixacao", None))
        if ch[0] in ("grupo_fix", "grupo_links", "link", "grupo_pecas"):
            mn.addAction("Novo link (prender nós sem barra)…", lambda: self.acao.emit("link", None))
        if ch[0] in ("grupo_cargas", "padrao", "grupo_nodal", "grupo_dist", "nodal", "dist", "peso_proprio"):
            mn.addAction("Força / momento nos nós…", lambda: self.acao.emit("nodal", p))
            mn.addAction("Carga distribuída nas barras…", lambda: self.acao.emit("dist", p))
            mn.addAction("Novo padrão de carga…", lambda: self.acao.emit("novo_padrao", None))
        if ch[0] == "padrao":
            mn.addAction("Gravidade (peso próprio)…", lambda: self.acao.emit("peso_proprio", p))
            mn.addAction("Mostrar só este padrão", lambda: self.acao.emit("so_este", p))
        if ch[0] in ("fixacao", "link", "nodal", "dist", "peso_proprio"):
            mn.addSeparator()
            mn.addAction("Editar…", lambda: self.editar.emit(ch))
            mn.addAction("Excluir", lambda: self.excluir.emit(ch))
        if ch[0] == "padrao":
            mn.addSeparator()
            mn.addAction("Excluir padrão (e suas cargas)", lambda: self.excluir.emit(ch))
        if ch[0] in ("grupo_combos", "combo"):
            mn.addAction("Nova combinação…", lambda: self.acao.emit("nova_combo", None))
        if ch[0] == "combo":
            mn.addAction("Editar combinação…", lambda: self.acao.emit("nova_combo", ch[1]))
            mn.addSeparator()
            mn.addAction("Excluir combinação", lambda: self.excluir.emit(ch))
        if not mn.isEmpty():
            mn.exec(self.viewport().mapToGlobal(pos))


# ---------------------------------------------------------------------------------------------------------------
def _spin(unid="", lo=-1e9, hi=1e9, dec=4):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setSuffix(f" {unid}" if unid else "")
    s.setGroupSeparatorShown(False)
    return s


class PainelPM(QWidget):
    """PropertyManager: um painel por comando (fixação, força nos nós, distribuída nas barras)."""
    ok = Signal()
    cancelar = Signal()
    selecao_mudou = Signal()
    apoio_mudou = Signal()            # tipo/graus de liberdade da fixação mudaram (prévia na vista)

    TITULOS = {"fixacao": "Acessório de fixação", "nodal": "Força / momento nos nós",
               "dist": "Carga distribuída nas barras", "link": "Link (prender nós sem barra)",
               "area": "Área (laje, piso, chapa)", "vento": "Vento — barras atingidas"}
    GDL_LINK = ("U1 (axial)", "U2 (corte)", "U3 (corte)", "R1 (torção)", "R2 (flexão)", "R3 (flexão)")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.modo, self.m, self.editando, self.sel = None, None, None, []
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        topo = QHBoxLayout()
        self.lb_titulo = QLabel()
        self.lb_titulo.setStyleSheet("font-size: 12pt; font-weight: 600;")
        topo.addWidget(self.lb_titulo, 1)
        self.bt_ok = QToolButton()
        self.bt_ok.setIcon(self.style().standardIcon(QStyle.SP_DialogApplyButton))
        self.bt_ok.setToolTip("OK — aplicar (Enter)")
        self.bt_ok.clicked.connect(lambda: self.ok.emit())
        self.bt_x = QToolButton()
        self.bt_x.setIcon(self.style().standardIcon(QStyle.SP_DialogCancelButton))
        self.bt_x.setToolTip("Cancelar (Esc)")
        self.bt_x.clicked.connect(lambda: self.cancelar.emit())
        topo.addWidget(self.bt_ok)
        topo.addWidget(self.bt_x)
        v.addLayout(topo)
        self.lb_ajuda = QLabel()
        self.lb_ajuda.setWordWrap(True)
        self.lb_ajuda.setStyleSheet("color: #555;")
        v.addWidget(self.lb_ajuda)

        g = QGroupBox("Seleção")
        gv = QVBoxLayout(g)
        self.lista = QListWidget()
        self.lista.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.lista.setMaximumHeight(130)
        gv.addWidget(self.lista)
        h = QHBoxLayout()
        b1 = QPushButton("Tirar da lista")
        b1.clicked.connect(self._tirar)
        b2 = QPushButton("Limpar")
        b2.clicked.connect(lambda: self.definir_selecao([]))
        h.addWidget(b1)
        h.addWidget(b2)
        gv.addLayout(h)
        v.addWidget(g)

        # fixação
        self.g_fix = QGroupBox("Tipo")
        fl = QVBoxLayout(self.g_fix)
        self.cb_apoio = QComboBox()
        self.cb_apoio.addItems([k for k in M.APOIOS if k != "Livre"] + ["Livre (tirar fixação)", "Personalizado"])
        fl.addWidget(self.cb_apoio)
        grade = QGridLayout()
        self.ck_gdl = []
        for k, nm in enumerate(GDL):
            ck = QCheckBox(nm + (" (transl.)" if k < 3 else " (rot.)"))
            ck.toggled.connect(self._gdl_mudou)
            self.ck_gdl.append(ck)
            grade.addWidget(ck, k % 3, k // 3)
        fl.addLayout(grade)
        self.cb_apoio.currentTextChanged.connect(self._apoio_mudou)
        v.addWidget(self.g_fix)

        # área (como Draw › Area do SAP2000, mas clicando nas barras do contorno — pedido 10/dez)
        from nucleo import areas as AR
        self.g_area = QGroupBox("Seção da área")
        fa = QFormLayout(self.g_area)
        self.cb_area_sec = QComboBox()
        self.cb_area_sec.setToolTip("Seção de área que já existe no modelo, ou uma nova com o tipo e a espessura abaixo")
        self.cb_area_tipo = QComboBox()
        for k, t in AR.TIPOS.items():
            self.cb_area_tipo.addItem(t, k)
        self.cb_area_tipo.setToolTip("Só carga = sem rigidez, manda a carga às vigas (None do SAP2000)\n"
                                     "Diafragma rígido = laje rígida no plano\nCorpo rígido = nós andam juntos\n"
                                     "Membrana / Placa / Casca = elemento com espessura (rigidez e tensões)")
        self.sp_area_t = _spin("mm", 0, 5000, 1)
        self.sp_area_t.setValue(10.0)
        fa.addRow("Seção", self.cb_area_sec)
        fa.addRow("Tipo (seção nova)", self.cb_area_tipo)
        fa.addRow("Espessura", self.sp_area_t)
        self.ck_area_carga = QCheckBox("Aplicar carga de área (no padrão escolhido acima)")
        self.sp_area_q = _spin("kN/m²", -1e4, 1e4, 3)
        self.sp_area_q.setValue(2.0)
        self.cb_area_dir = QComboBox()
        self.cb_area_dir.addItems(list(AR.DIRECOES))
        fa.addRow(self.ck_area_carga)
        fa.addRow("q", self.sp_area_q)
        fa.addRow("Direção", self.cb_area_dir)
        self.lb_area = QLabel()
        self.lb_area.setWordWrap(True)
        fa.addRow(self.lb_area)
        self.cb_area_sec.currentIndexChanged.connect(lambda *_: self._area_habilitar())
        self.cb_area_tipo.currentIndexChanged.connect(lambda *_: self._area_habilitar())
        self.ck_area_carga.toggled.connect(lambda *_: self._area_habilitar())
        v.addWidget(self.g_area)

        # link (como o Link do SAP2000: prende uma peça a outra por nós que não se tocam)
        self.g_link = QGroupBox("Tipo de link")
        kl = QVBoxLayout(self.g_link)
        self.cb_link = QComboBox()
        self.cb_link.addItems(list(M.TIPOS_LINK) + ["Personalizado"])
        self.cb_link.setToolTip("Rígido: a peça fica presa (forças e momentos). Rotulado: transmite forças e torção, "
                                "gira livre em R2/R3. Personalizado: escolha os graus de liberdade presos.")
        kl.addWidget(self.cb_link)
        grade = QGridLayout()
        self.ck_link = []
        for k, nm in enumerate(self.GDL_LINK):
            ck = QCheckBox(nm)
            ck.toggled.connect(self._link_gdl_mudou)
            self.ck_link.append(ck)
            grade.addWidget(ck, k % 3, k // 3)
        kl.addLayout(grade)
        lb = QLabel("Marcado = preso (rígido); desmarcado = livre. Eixo 1 = do 1º ao 2º nó.")
        lb.setWordWrap(True)
        lb.setStyleSheet("color: #555;")
        kl.addWidget(lb)
        self.rb_pares = QRadioButton("Em pares (1º com 2º, 3º com 4º…)")
        self.rb_primeiro = QRadioButton("Todos ao 1º nó escolhido")
        self.rb_pares.setChecked(True)
        grp_l = QButtonGroup(self)
        grp_l.addButton(self.rb_pares)
        grp_l.addButton(self.rb_primeiro)
        self.rb_pares.toggled.connect(lambda _: self.selecao_mudou.emit())
        kl.addWidget(self.rb_pares)
        kl.addWidget(self.rb_primeiro)
        self.cb_link.currentTextChanged.connect(self._link_tipo_mudou)
        v.addWidget(self.g_link)

        # padrão (cargas)
        self.g_pad = QGroupBox("Padrão de carga")
        pl = QFormLayout(self.g_pad)
        self.cb_padrao = QComboBox()
        self.cb_padrao.setEditable(True)
        self.cb_padrao.setToolTip("Escolha um padrão ou digite um nome novo (é criado ao aplicar)")
        pl.addRow("Padrão", self.cb_padrao)
        v.addWidget(self.g_pad)

        # carga segundo a norma (distribuída/pontual na barra; força fixa no nó)
        self.g_norma = QGroupBox("Carga segundo a norma")
        self.g_norma.setCheckable(True)
        self.g_norma.setChecked(False)
        self.g_norma.setToolTip("Marque para aplicar uma carga prescrita por norma (com a explicação de qual carga é)")
        nf = QFormLayout(self.g_norma)
        self.cb_cn_norma = QComboBox()
        self.cb_cn_carga = QComboBox()
        self.cb_cn_dir = QComboBox()
        self.cb_cn_dir.addItems(DIRECOES_TELA)
        nf.addRow("Norma", self.cb_cn_norma)
        nf.addRow("Carga", self.cb_cn_carga)
        self.lb_cn_expl = QLabel()
        self.lb_cn_expl.setWordWrap(True)
        self.lb_cn_expl.setStyleSheet("color: #37474f;")
        nf.addRow(self.lb_cn_expl)
        self.w_cn_par = QWidget()
        self.f_cn_par = QFormLayout(self.w_cn_par)
        self.f_cn_par.setContentsMargins(0, 0, 0, 0)
        nf.addRow(self.w_cn_par)
        nf.addRow("Direção", self.cb_cn_dir)
        self.lb_cn_memo = QLabel()
        self.lb_cn_memo.setWordWrap(True)
        self.lb_cn_memo.setStyleSheet("color: #1b5e20; font-weight: 600;")
        nf.addRow(self.lb_cn_memo)
        self.w_cn_par_ws: dict = {}
        self.cb_cn_norma.currentTextChanged.connect(lambda *_: self._cn_norma())
        self.cb_cn_carga.currentIndexChanged.connect(lambda *_: self._cn_carga())
        self.g_norma.toggled.connect(self._cn_ligou)
        v.addWidget(self.g_norma)

        # nodal
        self.g_nod = QGroupBox("Força e momento (eixos globais)")
        nl = QFormLayout(self.g_nod)
        self.sp_F = [_spin("kN") for _ in range(3)]
        self.sp_M = [_spin("kN·m") for _ in range(3)]
        for nm, s in zip(("Fx", "Fy", "Fz"), self.sp_F):
            nl.addRow(nm, s)
        for nm, s in zip(("Mx", "My", "Mz"), self.sp_M):
            nl.addRow(nm, s)
        v.addWidget(self.g_nod)

        # distribuída
        self.g_dist = QGroupBox("Carga distribuída")
        dl = QFormLayout(self.g_dist)
        self.cb_dir = QComboBox()
        self.cb_dir.addItems(DIRECOES_TELA)
        self.sp_q = _spin("kN/m")
        self.ck_var = QCheckBox("Variável (trapézio)")
        self.sp_qb = _spin("kN/m")
        self.ck_inteira = QCheckBox("Barra inteira")
        self.ck_inteira.setChecked(True)
        self.sp_a = _spin("mm", 0, 1e7, 1)
        self.sp_b = _spin("mm", 0, 1e7, 1)
        dl.addRow("Direção", self.cb_dir)
        dl.addRow("Valor (início)", self.sp_q)
        dl.addRow(self.ck_var)
        dl.addRow("Valor no fim", self.sp_qb)
        dl.addRow(self.ck_inteira)
        dl.addRow("De (a partir do nó I)", self.sp_a)
        dl.addRow("Até", self.sp_b)
        self.ck_var.toggled.connect(self._habilitar)
        self.ck_inteira.toggled.connect(self._habilitar)
        v.addWidget(self.g_dist)

        self.g_rep = QGroupBox("Aplicar")
        rl = QVBoxLayout(self.g_rep)
        self.rb_item = QRadioButton("Por item (cada nó / cada barra recebe o valor)")
        self.rb_total = QRadioButton("Total (valor repartido entre os selecionados)")
        self.rb_pressao = QRadioButton("Pressão × área: força total repartida igualmente entre as barras")
        self.rb_pressao.setToolTip("Pressão p (kN/m²) sobre a área carregada A (m²): F = p·A; cada uma das n barras "
                                   "recebe F/n, como carga uniforme F/(n·L) ao longo dela")
        self.sp_area_press = _spin("m²", 0, 1e7, 3)
        self.sp_area_press.setValue(1.0)
        self.lb_pressao = QLabel()
        self.lb_pressao.setWordWrap(True)
        self.rb_item.setChecked(True)
        grp = QButtonGroup(self)
        grp.addButton(self.rb_item)
        grp.addButton(self.rb_total)
        grp.addButton(self.rb_pressao)
        self.rb_pressao.toggled.connect(self._habilitar)
        self.sp_area_press.valueChanged.connect(self._habilitar)
        self.sp_q.valueChanged.connect(self._habilitar)
        self.rb_total.setToolTip("Força total ÷ nº de nós; distribuída: força total (kN) ÷ soma dos comprimentos")
        self.rb_item.toggled.connect(self._habilitar)
        rl.addWidget(self.rb_item)
        rl.addWidget(self.rb_total)
        rl.addWidget(self.rb_pressao)
        hp = QHBoxLayout()
        hp.addWidget(QLabel("Área carregada"))
        hp.addWidget(self.sp_area_press, 1)
        rl.addLayout(hp)
        rl.addWidget(self.lb_pressao)
        v.addWidget(self.g_rep)
        v.addStretch(1)

    # ---- estado ----------------------------------------------------------------------------------------------
    @property
    def alvo(self) -> str:
        return "barras" if self.modo in ("dist", "area", "vento") else "nos"

    def abrir(self, modo: str, m, padrao: str | None = None, editando=None):
        self.modo, self.m, self.editando = modo, m, editando
        self.lb_titulo.setText(self.TITULOS[modo] + (" — editar" if editando else ""))
        ajuda = {"nos": ("Clique nos NÓS ou nas LINHAS (fixa a linha inteira) na vista 3D — clicar de novo tira."
                         if modo == "fixacao" else
                         "Clique nos NÓS a ligar na vista 3D (podem estar soltos ou no mesmo lugar) — clicar de novo "
                         "tira." if modo == "link" else "Clique nos NÓS na vista 3D (clicar de novo tira)."),
                 "barras": ("Clique nas BARRAS que fecham o contorno (a área aparece preenchida quando fecha) ou "
                            "clique DENTRO de um painel fechado para pegá-lo inteiro — clicar de novo tira."
                            if modo == "area" else
                            "Clique nas BARRAS que recebem o vento (clicar de novo tira); ✓ volta à janela do vento."
                            if modo == "vento" else "Clique nas BARRAS na vista 3D (clicar de novo tira).")}[self.alvo]
        self.lb_ajuda.setText(ajuda + " ✓ aplica, ✗ cancela.")
        self.g_fix.setVisible(modo == "fixacao")
        self.g_link.setVisible(modo == "link")
        self.g_area.setVisible(modo == "area")
        if modo == "area":
            self.cb_area_sec.clear()
            self.cb_area_sec.addItem("(nova seção)", "")
            for nm in m.secoes_area:
                self.cb_area_sec.addItem(nm, nm)
            self.ck_area_carga.setChecked(False)
            self._area_habilitar()
        self.g_pad.setVisible(modo not in ("fixacao", "link", "vento"))
        self.g_nod.setVisible(modo == "nodal")
        self.g_dist.setVisible(modo == "dist")
        self.g_norma.setVisible(modo in ("dist", "nodal") and not editando)
        self.g_norma.setChecked(False)
        self._cn_preencher()
        self.g_rep.setVisible(modo not in ("fixacao", "link", "area", "vento") and not editando)
        self.rb_pares.setEnabled(not editando)
        self.rb_primeiro.setEnabled(not editando)
        self.cb_padrao.clear()
        self.cb_padrao.addItems(list(m.padroes))
        if padrao:
            self.cb_padrao.setCurrentText(padrao)
        for s in self.sp_F + self.sp_M + [self.sp_q, self.sp_qb, self.sp_a, self.sp_b]:
            s.setValue(0)
        self.ck_var.setChecked(False)
        self.ck_inteira.setChecked(True)
        self.rb_item.setChecked(True)
        self.cb_dir.setCurrentIndex(0)
        self.cb_apoio.setCurrentText("Engaste")
        self._apoio_mudou("Engaste")
        self.cb_link.setCurrentText("Rígido")
        self._link_tipo_mudou("Rígido")
        self.rb_pares.setChecked(True)
        sel = []
        if editando:
            tipo = editando[0]
            if tipo == "link":
                lk = m.links[editando[1]]
                sel = [lk["i"], lk["j"]]
                gdl = m.props_link.get(lk["prop"], {}).get("gdl", [True] * 6)
                self.cb_link.setCurrentText(M.tipo_link(gdl))
                for ck, x in zip(self.ck_link, gdl):
                    ck.blockSignals(True)
                    ck.setChecked(x is not None)
                    ck.blockSignals(False)
            elif tipo == "fixacao":
                j = editando[1]
                sel = [j]
                nm = nome_apoio(m.restricoes[j])
                self.cb_apoio.setCurrentText(nm if nm in M.APOIOS else "Personalizado")
                for ck, x in zip(self.ck_gdl, m.restricoes[j]):
                    ck.setChecked(bool(x))
            elif tipo == "nodal":
                p, k = editando[1], editando[2]
                j, F = m.padroes[p].nos[k]
                sel = [j]
                self.cb_padrao.setCurrentText(p)
                for s, x in zip(self.sp_F, F[:3]):
                    s.setValue(x / 1e3)
                for s, x in zip(self.sp_M, F[3:]):
                    s.setValue(x / 1e6)
            elif tipo == "dist":
                p, k = editando[1], editando[2]
                c = m.padroes[p].barras[k]
                sel = [c.barra]
                self.cb_padrao.setCurrentText(p)
                self.cb_dir.setCurrentText(next(t for t, d in DIRECOES_TELA.items()
                                                if d == M.direcao_nome(c.direcao)))
                a, b, qa, qb = c.trechos[0]
                self.sp_q.setValue(qa)
                self.ck_var.setChecked(abs(qa - qb) > 1e-12)
                self.sp_qb.setValue(qb)
                L = self._comprimento(c.barra)
                self.ck_inteira.setChecked(a < 0.5 and abs(b - L) < 0.5)
                self.sp_a.setValue(a)
                self.sp_b.setValue(b)
        self.definir_selecao(sel)
        self._habilitar()

    # ---- carga segundo a norma ---------------------------------------------------------------------------------
    def cargas_norma_disponiveis(self) -> list:
        """Barras: todas; nós: só as que são uma força fixa (não dependem do vão)."""
        if self.modo == "nodal":
            return [c for c in CN.CARGAS if CN.pontual_fixa(c) is not None]
        return list(CN.CARGAS)

    def _cn_preencher(self):
        disp = self.cargas_norma_disponiveis()
        self.cb_cn_norma.blockSignals(True)
        self.cb_cn_norma.clear()
        self.cb_cn_norma.addItems(list(dict.fromkeys(c.norma for c in disp)))
        self.cb_cn_norma.blockSignals(False)
        self._cn_norma()

    def _cn_norma(self):
        n = self.cb_cn_norma.currentText()
        self.cb_cn_carga.blockSignals(True)
        self.cb_cn_carga.clear()
        for c in self.cargas_norma_disponiveis():
            if c.norma == n:
                self.cb_cn_carga.addItem(f"{c.item} — {c.titulo}", c.id)
        self.cb_cn_carga.blockSignals(False)
        self._cn_carga()

    def carga_norma(self):
        cid = self.cb_cn_carga.currentData()
        return CN.POR_ID.get(cid) if cid else None

    def _cn_carga(self):
        c = self.carga_norma()
        while self.f_cn_par.rowCount():
            self.f_cn_par.removeRow(0)
        self.w_cn_par_ws = {}
        if c is None:
            self.lb_cn_expl.setText("")
            self.lb_cn_memo.setText("")
            return
        self.lb_cn_expl.setText(f"<b>{c.norma}, {c.item}</b> — {c.explicacao}")
        for par in c.parametros:
            if par.chave == "posicao" and self.modo == "nodal":
                continue
            if par.opcoes:
                w = QComboBox()
                for rot, val in par.opcoes.items():
                    w.addItem(rot, val)
                w.currentIndexChanged.connect(lambda *_: self._cn_memo())
            else:
                w = _spin(par.unidade, 0, 1e6, 3)
                w.setValue(par.padrao)
                w.valueChanged.connect(lambda *_: self._cn_memo())
            self.f_cn_par.addRow(par.rotulo, w)
            self.w_cn_par_ws[par.chave] = w
        self.cb_cn_dir.setCurrentText(next(t for t, d in DIRECOES_TELA.items() if d == c.direcao))
        self._cn_memo()

    def parametros_norma(self) -> dict:
        return {k: (w.currentData() if isinstance(w, QComboBox) else w.value()) for k, w in self.w_cn_par_ws.items()}

    def _cn_memo(self):
        c = self.carga_norma()
        if c is None:
            return
        barras = [e for e in self.sel if not isinstance(e, tuple)] if self.modo == "dist" else []
        L = self._comprimento(barras[0]) if barras and self.m is not None and barras[0] in self.m.barras else 1000.0
        _, _, memo = CN.calcular(c, L, self.parametros_norma())
        ref = f"barra {barras[0]}, L = {L / 1e3:.2f} m".replace(".", ",") if barras else "vão de exemplo 1 m"
        self.lb_cn_memo.setText(f"{memo}  ({ref})")

    def _cn_ligou(self, on: bool):
        self.g_dist.setEnabled(not on)
        self.g_nod.setEnabled(not on)
        self.g_rep.setEnabled(not on)
        if on:
            self._cn_memo()

    def _comprimento(self, f) -> float:
        b = self.m.barras[f]
        return float(np.linalg.norm(self.m.juntas[b["j"]] - self.m.juntas[b["i"]]))

    def definir_selecao(self, ents):
        self.sel = list(dict.fromkeys(ents))
        self.lista.clear()
        for e in self.sel:
            if isinstance(e, tuple) and e[0] == "painel":
                txt = f"Painel fechado: nós {', '.join(map(str, e[1]))}"
            elif isinstance(e, tuple):                        # linha inteira (fixação numa aresta, como no SW)
                bb = self.m.barras[e[1]]
                txt = f"Linha (barra {e[1]}): nós {bb['i']}–{bb['j']}, L = {self._comprimento(e[1]):.0f} mm"
            elif self.alvo == "nos":
                x, y, z = self.m.juntas[e]
                txt = f"Nó {e}  ({x:.0f}; {y:.0f}; {z:.0f})"
            else:
                b = self.m.barras[e]
                txt = f"Barra {e}  {b['secao']}, L = {self._comprimento(e):.0f} mm"
            QListWidgetItem(txt, self.lista)
        if getattr(self, "g_norma", None) is not None and self.g_norma.isChecked():
            self._cn_memo()
        if self.modo == "area":
            self._area_resumo()
        if self.modo == "dist" and hasattr(self, "rb_pressao"):
            self._habilitar()
        self.selecao_mudou.emit()

    def contornos_area(self) -> tuple[list[list[int]], list[str]]:
        """Contornos que a seleção forma: painéis clicados por dentro + barras que fecham um contorno."""
        paineis = [list(e[1]) for e in self.sel if isinstance(e, tuple) and e[0] == "painel"]
        barras = [e for e in self.sel if not isinstance(e, tuple)]
        cs, av = M.contornos_das_barras(self.m, barras) if barras else ([], [])
        return paineis + cs, av

    def _area_habilitar(self):
        nova = not self.cb_area_sec.currentData()
        self.cb_area_tipo.setEnabled(nova)
        from nucleo import areas as AR
        self.sp_area_t.setEnabled(nova and self.cb_area_tipo.currentData() in AR.COM_RIGIDEZ)
        self.sp_area_q.setEnabled(self.ck_area_carga.isChecked())
        self.cb_area_dir.setEnabled(self.ck_area_carga.isChecked())
        self.g_pad.setEnabled(self.ck_area_carga.isChecked())
        self._area_resumo()

    def _area_resumo(self):
        if self.modo != "area" or self.m is None:
            return
        from nucleo import areas as AR
        cs, av = self.contornos_area()
        tot = sum(AR.area_poligono(np.array([self.m.juntas[j] for j in c])) for c in cs) / 1e6
        txt = (f"<b>{len(cs)} área(s) fechada(s)</b>, {tot:.2f} m²".replace(".", ",") if cs else
               "Nenhum contorno fechado ainda.")
        if av:
            txt += "<br><span style='color:#e65100'>" + "<br>".join(av) + "</span>"
        self.lb_area.setText(txt)

    def nos_selecionados(self) -> list:
        """Nós da seleção: os clicados e as pontas das linhas escolhidas (fixação em aresta)."""
        out = []
        for e in self.sel:
            if isinstance(e, tuple):
                bb = self.m.barras.get(e[1])
                if bb:
                    out += [bb["i"], bb["j"]]
            else:
                out.append(e)
        return list(dict.fromkeys(out))

    def alternar(self, ent):
        """Clique na vista 3D: entra na lista; se já estava, sai."""
        if ent is None:
            return
        self.definir_selecao([e for e in self.sel if e != ent] if ent in self.sel else self.sel + [ent])

    def _tirar(self):
        fora = {self.sel[i.row()] for i in self.lista.selectedIndexes()}
        self.definir_selecao([e for e in self.sel if e not in fora])

    def _apoio_mudou(self, nm):
        r = M.APOIOS.get(nm.replace(" (tirar fixação)", ""))
        if r is not None:
            for ck, x in zip(self.ck_gdl, r):
                ck.blockSignals(True)
                ck.setChecked(x)
                ck.blockSignals(False)
        self.apoio_mudou.emit()

    def _gdl_mudou(self, _):
        r = tuple(ck.isChecked() for ck in self.ck_gdl)
        nm = next((k for k, v in M.APOIOS.items() if v == r), None)
        self.cb_apoio.blockSignals(True)
        self.cb_apoio.setCurrentText("Livre (tirar fixação)" if nm == "Livre" else (nm or "Personalizado"))
        self.cb_apoio.blockSignals(False)
        self.apoio_mudou.emit()

    def _link_tipo_mudou(self, nm):
        g = M.TIPOS_LINK.get(nm)
        if g is not None:
            for ck, x in zip(self.ck_link, g):
                ck.blockSignals(True)
                ck.setChecked(x is not None)
                ck.blockSignals(False)
        self.apoio_mudou.emit()

    def _link_gdl_mudou(self, _):
        self.cb_link.blockSignals(True)
        self.cb_link.setCurrentText(M.tipo_link(self.gdl_link()))
        self.cb_link.blockSignals(False)
        self.apoio_mudou.emit()

    def gdl_link(self) -> list:
        """GDL do link no painel: True = preso, None = livre."""
        return [True if ck.isChecked() else None for ck in self.ck_link]

    def pares_link(self) -> list[tuple]:
        """Pares de nós que o link vai ligar com a seleção atual (prévia na vista)."""
        nos = [e for e in self.sel if not isinstance(e, tuple)]
        if self.editando or self.rb_pares.isChecked():
            return list(zip(nos[0::2], nos[1::2]))
        return [(nos[0], n) for n in nos[1:]]

    def restricao(self) -> tuple:
        return tuple(ck.isChecked() for ck in self.ck_gdl)

    def _habilitar(self, *_):
        self.sp_qb.setEnabled(self.ck_var.isChecked())
        self.sp_a.setEnabled(not self.ck_inteira.isChecked())
        self.sp_b.setEnabled(not self.ck_inteira.isChecked())
        total = self.rb_total.isChecked() and not self.editando
        press = self.rb_pressao.isChecked() and not self.editando and self.modo == "dist"
        self.sp_q.setSuffix(" kN/m² (pressão)" if press else " kN (total)" if total else " kN/m")
        self.ck_var.setEnabled(not (total or press))
        self.sp_area_press.setEnabled(press)
        self.rb_pressao.setVisible(self.modo == "dist")
        self.sp_area_press.setVisible(self.modo == "dist")
        self.lb_pressao.setVisible(press)
        if press:
            F = self.sp_q.value() * self.sp_area_press.value()
            n = len([e for e in self.sel if not isinstance(e, tuple)])
            self.lb_pressao.setText(f"F = p·A = {fmt(self.sp_q.value())} × {fmt(self.sp_area_press.value())} = "
                                    f"<b>{fmt(F)} kN</b>" + (f"; {fmt(F / n)} kN em cada uma das {n} barra(s)" if n
                                                             else ""))
        for s in self.sp_F:
            s.setSuffix(" kN (total)" if total else " kN")

    # ---- aplicar ---------------------------------------------------------------------------------------------
    def aplicar(self) -> str:
        """Grava no modelo o que está no painel. Devolve a mensagem para o log; ValueError se faltar algo."""
        m = self.m
        if not self.sel:
            raise ValueError("Nada selecionado: clique nos " + ("nós" if self.alvo == "nos" else "barras") +
                             " na vista 3D.")
        if self.modo == "link":
            gdl = self.gdl_link()
            if not any(gdl):
                raise ValueError("Marque pelo menos um grau de liberdade preso.")
            if self.editando and len(self.sel) != 2:
                raise ValueError("Um link liga exatamente dois nós.")
            prop = M.prop_link_para(m, gdl)
            if self.editando:
                M.remover_link(m, self.editando[1])
            ks = M.ligar_nos(m, self.sel, prop, "pares" if self.editando or self.rb_pares.isChecked() else "ao primeiro")
            return f"Link {M.tipo_link(gdl)} ({prop}): {len(ks)} — " + ", ".join(
                f"nós {m.links[k]['i']}–{m.links[k]['j']}" for k in ks)
        if self.modo == "area":
            from nucleo import areas as AR
            cs, av = self.contornos_area()
            if not cs:
                raise ValueError("As barras escolhidas ainda não fecham um contorno. " + " ".join(av))
            nm = self.cb_area_sec.currentData()
            if not nm:
                tipo = self.cb_area_tipo.currentData()
                k = 1
                while f"{tipo.upper()}{k}" in m.secoes_area:
                    k += 1
                nm = f"{tipo.upper()}{k}"
                M.definir_secao_area(m, nm, tipo, M.material_padrao(m) if tipo in AR.COM_RIGIDEZ else "",
                                     self.sp_area_t.value() if tipo in AR.COM_RIGIDEZ else 0.0)
            ja = {tuple(sorted(a["nos"])) for a in m.areas.values()}
            novas = [M.adicionar_area(m, c, nm) for c in cs if tuple(sorted(c)) not in ja]
            if not novas:
                raise ValueError("Esses contornos já têm área.")
            msg = f"Área(s) {', '.join(map(str, novas))} com a seção {nm}"
            if self.ck_area_carga.isChecked():
                p = self.cb_padrao.currentText().strip().replace(" ", "_")
                if not p:
                    raise ValueError("Escolha ou digite o padrão da carga de área.")
                if p not in m.padroes:
                    m.padroes[p] = Padrao(p)
                for k in novas:
                    M.carga_area(m, p, k, self.cb_area_dir.currentText(), self.sp_area_q.value() * 1e-3)
                msg += f"; carga {fmt(self.sp_area_q.value())} kN/m² ({self.cb_area_dir.currentText()}) em {p}"
            return msg + ("" if not av else " — ignorado: " + "; ".join(av))
        if self.modo == "fixacao":
            r = tuple(ck.isChecked() for ck in self.ck_gdl)
            if self.editando and self.editando[1] not in self.sel:
                M.definir_apoio(m, self.editando[1], M.APOIOS["Livre"])
            nos = self.nos_selecionados()
            for j in nos:
                M.definir_apoio(m, j, r)
            linhas = [e[1] for e in self.sel if isinstance(e, tuple)]
            return (f"Fixação {nome_apoio(r)} em {len(nos)} nó(s): {', '.join(map(str, nos))}"
                    + (f" (linhas das barras {', '.join(map(str, linhas))})" if linhas else ""))
        p = self.cb_padrao.currentText().strip()
        if not p:
            raise ValueError("Escolha ou digite o padrão de carga.")
        novo = p not in m.padroes
        if novo:
            p = p.replace(" ", "_")
            m.padroes[p] = Padrao(p)
        if self.editando:                               # editar = tira a antiga e grava a nova (pode trocar padrão)
            tipo, pe, k = self.editando
            if tipo == "nodal":
                del m.padroes[pe].nos[k]
            else:
                velha = m.padroes[pe].barras.pop(k)
                for t in velha.trechos[1:]:             # os outros trechos da mesma carga ficam como estavam
                    m.padroes[pe].barras.append(CargaBarra(velha.barra, velha.direcao, [t]))
        n = len(self.sel)
        if self.g_norma.isChecked() and not self.editando:
            c = self.carga_norma()
            if c is None:
                raise ValueError("Escolha a carga da norma.")
            d = DIRECOES_TELA[self.cb_cn_dir.currentText()]
            if self.modo == "nodal":
                P = CN.pontual_fixa(c) * 1e3
                F = np.r_[np.asarray(DIRECOES[d], float) * P, np.zeros(3)]
                for j in self.sel:
                    M.carga_nodal(m, p, j, F)
                return (f"{p}: {c.norma} {c.item} — {c.titulo}: {P / 1e3:.3f} kN ({self.cb_cn_dir.currentText()}) "
                        f"em {n} nó(s)").replace(".", ",")
            memos = CN.aplicar(m, p, list(self.sel), c, self.parametros_norma(), d)
            return f"{p}: {c.norma} {c.item} — {c.titulo} ({self.cb_cn_dir.currentText()}). " + "; ".join(memos)
        if self.modo == "nodal":
            div = n if self.rb_total.isChecked() and not self.editando else 1
            F = np.r_[[s.value() * 1e3 / div for s in self.sp_F], [s.value() * 1e6 / div for s in self.sp_M]]
            if not np.any(F):
                raise ValueError("Todos os componentes são zero.")
            for j in self.sel:
                M.carga_nodal(m, p, j, F)
            return f"{p}: força/momento em {n} nó(s) — {texto_nodal('', F)[4:]}"
        d = DIRECOES_TELA[self.cb_dir.currentText()]
        qa = self.sp_q.value()
        if self.rb_pressao.isChecked() and not self.editando:     # pressão × área, igual para cada barra
            F = qa * self.sp_area_press.value()                     # kN
            if F == 0:
                raise ValueError("Pressão ou área zero.")
            for f in self.sel:
                qf = F / n * 1e3 / self._comprimento(f)            # kN ÷ mm × 1000 = kN/m
                M.carga_distribuida(m, p, f, d, qf, qf)
            return (f"{p}: pressão {fmt(qa)} kN/m² × {fmt(self.sp_area_press.value())} m² = {fmt(F)} kN "
                    f"({self.cb_dir.currentText()}), {fmt(F / n)} kN em cada uma das {n} barra(s)"
                    + (" — padrão novo" if novo else ""))
        if self.rb_total.isChecked() and not self.editando:
            Ltot = sum(self._comprimento(f) for f in self.sel)
            qa = qa * 1e3 / Ltot                         # kN ÷ mm → kN/mm → ×1000 = kN/m
            qb = qa
        else:
            qb = self.sp_qb.value() if self.ck_var.isChecked() else qa
        if qa == 0 and qb == 0:
            raise ValueError("Valor zero.")
        for f in self.sel:
            if self.ck_inteira.isChecked():
                M.carga_distribuida(m, p, f, d, qa, qb)
            else:
                M.carga_distribuida(m, p, f, d, qa, qb, self.sp_a.value(), self.sp_b.value())
        return (f"{p}: {fmt(qa)}" + (f" a {fmt(qb)}" if qb != qa else "") +
                f" kN/m ({self.cb_dir.currentText()}) em {n} barra(s)" + (" — padrão novo" if novo else ""))


def excluir(m, chave) -> str:
    tipo = chave[0]
    if tipo == "link":
        lk = m.links.get(chave[1], {})
        M.remover_link(m, chave[1])
        return f"Link {m.nome_link(chave[1])} excluído (nós {lk.get('i')}–{lk.get('j')})"
    if tipo == "fixacao":
        M.definir_apoio(m, chave[1], M.APOIOS["Livre"])
        return f"Fixação do nó {chave[1]} excluída"
    if tipo == "nodal":
        m.padroes[chave[1]].nos.pop(chave[2])
        return f"Carga nodal excluída ({chave[1]})"
    if tipo == "dist":
        m.padroes[chave[1]].barras.pop(chave[2])
        return f"Carga distribuída excluída ({chave[1]})"
    if tipo == "peso_proprio":
        m.padroes[chave[1]].peso_proprio = 0.0
        return f"Peso próprio tirado de {chave[1]}"
    if tipo == "combo":
        c = chave[1]
        del m.combos[c]
        for d in m.combos.values():
            d["casos"] = [(q, f) for q, f in d["casos"] if q != c]
        return f"Combinação {c} excluída"
    if tipo == "padrao":
        p = chave[1]
        del m.padroes[p]
        for c in m.combos.values():
            c["casos"] = [(q, f) for q, f in c["casos"] if q != p]
        return f"Padrão {p} excluído (e tirado das combinações)"
    raise ValueError(chave)
