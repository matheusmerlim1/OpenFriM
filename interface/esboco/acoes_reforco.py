"""Reforço (Gusset do SOLIDWORKS) na vista: seleção pelo nó do canto OU pelas duas barras (o encontro é achado
sozinho), PropertyManager com forma (triangular, poligonal, curva), pernas d1/d2, pontas d3/d4, raio, chanfro do canto,
posição na seção (mesa de cima, de baixo, alma, ambos) e espessura — prévia amarela a cada mudança, ✓ cria, ✗ não muda
nada. Editar (árvore: duplo clique / botão direito) reabre o PropertyManager com os valores e a prévia."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

from nucleo import acessorios as ACC
from nucleo import esboco as S
from nucleo import reforco as RF

NOME_PREVIA = "previa_reforco"
_MM = (0.0, 5000.0, " mm", 1)
CAMPOS_REFORCO = [
    ("forma", "Forma", "opcao", "triangular", RF.FORMAS),
    ("posicao", "Posição", "opcao", "centro", RF.POSICOES),
    ("lado", "Lado da espessura", "opcao", "meio", RF.LADOS),
    ("d1", "d1 — perna na 1ª barra", "num", 150.0, (1.0, 5000.0, " mm", 1)),
    ("d2", "d2 — perna na 2ª barra", "num", 150.0, (1.0, 5000.0, " mm", 1)),
    ("d3", "d3 — ponta da perna 1", "num", 30.0, _MM),
    ("d4", "d4 — ponta da perna 2", "num", 30.0, _MM),
    ("raio", "Raio da borda", "num", 250.0, _MM),
    ("chanfro", "Chanfro do canto", "num", 0.0, _MM),
    ("espessura", "Espessura", "num", 8.0, (0.5, 500.0, " mm", 1)),
]
USA = {"d3": ("poligonal", "curva"), "d4": ("poligonal", "curva"), "raio": ("curva",)}


def icone_forma(forma: str, tam: int = 20) -> QIcon:
    """Ícone da forma do reforço (canto em L cinza, chapa por dentro) com o contorno de cada forma marcado (30/dez:
    as três eram quase iguais): triangular = 3 vértices, poligonal = pontas retas (5 vértices), curva = borda em raio
    com o centro e o raio tracejado."""
    from PySide6.QtGui import QPainterPath
    px = QPixmap(tam, tam)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(tam / 20.0, tam / 20.0)
    p.setPen(QPen(QColor("#455a64"), 2.0))
    p.drawLine(QPointF(2, 1), QPointF(2, 18))
    p.drawLine(QPointF(2, 18), QPointF(19, 18))
    borda = QPen(QColor("#e65100"), 1.6)
    if forma == "triangular":
        pts = [(3, 17), (3, 3), (17, 17)]
        fundo = QColor("#ffd600")
    elif forma == "poligonal":
        pts = [(3, 17), (3, 3), (8, 3), (17, 12), (17, 17)]
        fundo = QColor("#ffb74d")
    else:
        pts = [(3, 17), (3, 3), (6, 3)]
        fundo = QColor("#a5d6a7")
    cam = QPainterPath(QPointF(*pts[0]))
    for x, y in pts[1:]:
        cam.lineTo(x, y)
    if forma == "curva":
        cam.quadTo(QPointF(7, 16), QPointF(17, 16))      # borda em raio
        cam.lineTo(17, 17)
        borda = QPen(QColor("#1565c0"), 2.0)
    cam.closeSubpath()
    p.setPen(borda)
    p.setBrush(fundo)
    p.drawPath(cam)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#e65100"))
    for x, y in pts[1:] + ([(17, 17)] if forma == "triangular" else []):
        p.drawEllipse(QPointF(x, y), 1.6, 1.6)
    if forma == "curva":                                 # centro e raio da borda
        p.setPen(QPen(QColor("#1565c0"), 1.0, Qt.DashLine))
        p.drawLine(QPointF(17, 3), QPointF(10, 10))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1565c0"))
        p.drawEllipse(QPointF(17, 3), 1.6, 1.6)
    p.end()
    return QIcon(px)


class AcoesReforcoMixin:
    """Reforço com seleção, prévia e edição. (parte de ControleEsboco)."""

    _ultimo_reforco: dict = {}

    def carregar_reforco(self, a: dict | None = None):
        """PropertyManager do Reforço com os valores do reforço editado (ou os últimos usados)."""
        base = {**self._ultimo_reforco, **({k: a[k] for k in a if k not in ("tipo", "nome")} if a else {})}
        if a:
            base.update(RF.parametros(a))
        campos = [(k, r, t, base.get(k, v), x) for k, r, t, v, x in CAMPOS_REFORCO]
        ajuda = ("Clique no nó do canto ou nas duas barras (o encontro é achado sozinho). A prévia amarela mostra o "
                 "reforço; ✓ cria, ✗ cancela.")
        self.pfs.carregar(f"Reforço — editar {a['nome']}" if a else "Reforço", ajuda, campos)
        cb = self.pfs.campos["forma"]
        for i in range(cb.count()):
            cb.setItemIcon(i, icone_forma(cb.itemData(i)))
        self.habilitar_campos_reforco()

    def habilitar_campos_reforco(self):
        """Só os campos que a forma/posição usam ficam ativos (d3/d4 nas pontas retas, raio na curva)."""
        v = self.pfs.valores()
        for k, formas in USA.items():
            self._ativar(k, v.get("forma") in formas)
        self._ativar("lado", v.get("posicao") == "centro")

    def _ativar(self, chave, sim):
        w = self.pfs.campos.get(chave)
        if w is None:
            return
        w.setEnabled(sim)
        lb = self.pfs.form.labelForField(w)
        if lb is not None:
            lb.setEnabled(sim)

    # ---- seleção ---------------------------------------------------------------------------------------------
    def clique_reforco(self, x, y) -> bool:
        """Nó do canto (escolhe as duas barras que formam canto) ou barra (com a 2ª clicada, acha o nó comum)."""
        j, m, fs = self.j, self.m, self._fs
        no = j.entidade_na_tela(x, y, "nos", tol_px=14.0)
        if no is not None:
            try:
                par = RF.par_no(m, no, fs.get("clicadas"))
            except ValueError as ex:
                j.log(f"Reforço: {ex}.")
                return False
            fs.update(no=no, barras=par, clicadas=list(par))
        else:
            f = j.entidade_na_tela(x, y, "barras", tol_px=30.0)
            if f is None:
                j.log("Reforço: clique no nó do canto ou nas duas barras.")
                return False
            clic = [g for g in fs.get("clicadas", []) if g != f][-1:] + [f]
            fs["clicadas"] = clic
            if len(clic) < 2:
                fs.pop("no", None)
                fs["barras"] = clic
                self.pfs.definir_sel(f"Barra {f} — agora clique na 2ª barra")
                j.desenhar()
                return True
            try:
                no = RF.no_comum(m, *clic)
                RF.par_no(m, no, clic)
            except ValueError as ex:
                j.log(f"Reforço: {ex}.")
                fs["clicadas"] = [f]
                fs.pop("no", None)
                fs["barras"] = [f]
                j.desenhar()
                return False
            fs.update(no=no, barras=list(clic))
        self._fs_pts = []
        self.pfs.definir_sel(f"Nó {fs['no']}: barras {fs['barras'][0]} e {fs['barras'][1]}")
        j.desenhar()
        return True

    # ---- prévia ----------------------------------------------------------------------------------------------
    def reforco_da_tela(self) -> dict | None:
        """O reforço como ficará com a seleção e os valores do PropertyManager (None sem seleção completa)."""
        fs = self._fs or {}
        if self.ferr_solda != "reforco" or fs.get("no") is None or len(fs.get("barras", [])) != 2:
            return None
        v = self.pfs.valores()
        return {"tipo": "reforco", "nome": fs.get("editando") or "prévia", "no": fs["no"], "barras": fs["barras"],
                **{k: v[k] for k, *_ in CAMPOS_REFORCO}}

    def desenhar_previa_reforco(self, pl) -> bool:
        """Prévia amarela semitransparente do reforço; forma impossível: sem prévia e o motivo no PropertyManager."""
        from interface import previa
        a = self.reforco_da_tela()
        if a is None:
            previa.limpar(pl, NOME_PREVIA)
            return False
        try:
            g = RF.geometria(self.m, a)
        except (ValueError, KeyError, IndexError, np.linalg.LinAlgError) as ex:
            previa.limpar(pl, NOME_PREVIA)
            self.pfs.definir_sel(f"Nó {a['no']}: {ex}")
            return False
        self.pfs.definir_sel(f"Nó {a['no']}: barras {a['barras'][0]} e {a['barras'][1]}")
        return previa.mostrar(pl, NOME_PREVIA, g["chapas"])

    # ---- ✓ e editar ------------------------------------------------------------------------------------------
    def aplicar_reforco(self) -> bool:
        """Cria (ou troca, editando) o reforço com os valores do PropertyManager."""
        j, a = self.j, self.reforco_da_tela()
        if a is None:
            j.log("Reforço: clique no nó do canto ou nas duas barras primeiro (Esc cancela).")
            return False
        try:
            RF.geometria(self.m, {**a, "material": ""})          # forma impossível: nada muda (nem o desfazer)
        except ValueError as ex:
            j.log(f"Reforço: {ex}.")
            return False
        j.marco()
        r = ACC.reforco(self.m, S.esboco_do_modelo(self.m), a["no"], a["barras"], a["d1"], a["d2"], a["espessura"],
                        nome=self._fs.get("editando"), **{k: a[k] for k in RF.PADRAO})
        self._ultimo_reforco = {k: a[k] for k, *_ in CAMPOS_REFORCO}
        self._fs["editando"] = r["nome"]                     # Recarregar: o próximo troca este, não cria outro
        j.log(f"{r['nome']}: {RF.FORMAS[r['forma']].lower()}, {r['d1']:g} × {r['d2']:g} mm, {r['espessura']:g} mm, "
              f"{RF.POSICOES[r['posicao']].lower()}, no nó {r['no']} ({RF.massa(self.m, r):.2f} kg; casca na análise).")
        return True

    def editar_acessorio(self, nome: str) -> bool:
        """Reabre o PropertyManager do acessório (Reforço, Tampa, Solda) com os valores dele; ✓ troca, ✗ não muda."""
        a = next((x for x in ACC.lista(S.esboco_do_modelo(self.m)) if x["nome"] == nome), None)
        if a is None:
            return False
        self.iniciar_solda(a["tipo"])
        if a["tipo"] == "reforco":
            self.carregar_reforco(a)
            self._fs = {"no": a["no"], "barras": list(a["barras"]), "clicadas": list(a["barras"]), "editando": nome}
        else:
            for k in self.pfs.campos:
                if k in a:
                    self.pfs.definir(k, a[k])
            self._fs = ({"barra": a["barras"][0], "ponta": a["ponta"]} if a["tipo"] == "tampa" else
                        {"no": a["no"], "barras": list(a["barras"])})
            self._fs["editando"] = nome
        self.pfs.lb_titulo.setText(f"{self.pfs.lb_titulo.text().split(' — ')[0]} — editar {nome}")
        self.pfs.definir_sel(f"{nome}: barras {', '.join(str(f) for f in a['barras'])}")
        self.j.desenhar()
        return True

    def excluir_acessorio(self, nome: str):
        """Tira o acessório (com desfazer)."""
        self.j.marco()
        ACC.remover(self.m, S.esboco_do_modelo(self.m), nome)
        self.j.log(f"{nome} excluído (Ctrl+Z desfaz).")
