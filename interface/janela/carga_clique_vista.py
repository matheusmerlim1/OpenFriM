"""Painel de cargas e fixações — a parte da vista (pedido de 17/dez, separado em 18/dez): o clique nos nós/barras
põe/tira da seleção, Ctrl + arrastar abre uma janela de seleção; na fixação, o clique longe de um nó pega a LINHA
inteira (as duas pontas da barra, como a aresta no SOLIDWORKS), todos os nós aparecem como pontos e o que está sob
o cursor fica realçado; a vista mostra ANTES de confirmar as setas com o valor (ou o símbolo do apoio)."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QRubberBand

from nucleo import carga_clique as CC

COR_SEL = "#ff6d00"
COR_PREVIA = "#2e7d32"
COR_REALCE = "#00b8d4"                            # item clicado na lista do grupo (o ciano do item da árvore)
ARRASTO_MIN = 5                                   # px: menos que isso é clique, não janela de seleção


class CargaCliqueVistaMixin:
    """Seleção por clique/janela, realce sob o cursor e prévia na vista do painel de cargas. (parte de Janela)."""

    # ---- seleção -----------------------------------------------------------------------------------------------
    def cc_definir_selecao(self, ents):
        novos = [e for e in dict.fromkeys(e for e in ents if e is not None)]
        if self.cc_tipo == "apoio":                                 # fixação: o nó sai dos outros grupos (23/dez)
            self.cc_gr_tirar_dos_outros([e for e in novos if e not in self.cc_sel])
        self.cc_sel = novos
        self._cc_gr_salvar(sujo=True)
        self._cc_texto_sel()
        self.desenhar()

    def cc_alternar(self, ent):
        """Clique na vista: entra na seleção; se já estava, sai. ("barra", f) na fixação = as duas pontas juntas."""
        if ent is None:
            return
        if isinstance(ent, tuple):
            b = self.proj.sap.barras.get(ent[1])
            if b is None:
                return
            pontas = [b["i"], b["j"]]
            dentro = all(j in self.cc_sel for j in pontas)
            self.cc_definir_selecao([e for e in self.cc_sel if e not in pontas] if dentro else self.cc_sel + pontas)
            return
        self.cc_definir_selecao([e for e in self.cc_sel if e != ent] if ent in self.cc_sel else self.cc_sel + [ent])

    def cc_entidade(self, x, y):
        """O que o clique pega: nó ou barra conforme o tipo; na fixação, longe de nó, a linha ("barra", f)."""
        e = self.entidade_na_tela(x, y, CC.alvo(self.cc_tipo))
        if e is None and self.cc_tipo == "apoio":
            f = self.entidade_na_tela(x, y, "barras")
            e = ("barra", f) if f is not None else None
        return e

    def _cc_texto_sel(self):
        from interface.esboco.paineis import acender_recarregar
        nome = "nó(s)" if CC.alvo(self.cc_tipo) == "nos" else "barra(s)"
        ids = ", ".join(map(str, self.cc_sel[:12])) + ("…" if len(self.cc_sel) > 12 else "")
        txt = f"<b>{len(self.cc_sel)} {nome}</b>" + (f": {ids}" if ids else " — clique na vista")
        try:
            av = CC.avisos_parametros(self.cc_tipo, self.cc_parametros())
        except ValueError as e:
            av = [str(e)]
        par = self.cc_parametros()
        if self.cc_tipo == "dist" and par.get("reparte") == "pressao" and not par.get("norma"):   # F = p·A antes
            F, n = par["valor"] * par["area"], len(self.cc_sel)
            txt += (f"<br>F = p·A = {CC._fmt(par['valor'])} × {CC._fmt(par['area'])} = <b>{CC._fmt(F)} kN</b>" +
                    (f"; {CC._fmt(F / n)} kN em cada uma das {n} barra(s)" if n else ""))
        txt += self._cc_texto_direcao(par)
        if av:
            txt += "<br><span style='color:#e65100'>⚠ " + "<br>⚠ ".join(av) + "</span>"
        self.pcc.definir_sel(txt)
        self._cc_gr_encher()                                        # grupos e itens do grupo ativo (23/dez)
        acender_recarregar(self.pcc.bt_recarregar, bool(self.cc_sel))
        if self.cc_tipo in CC.NORMA:                               # memória da norma com o vão da 1ª barra
            m = self.proj.sap
            f = next((f for f in self.cc_sel if f in m.barras), None) if self.cc_tipo == "dist" else None
            self.cc_norma.definir_vao(CC.comprimento(m, f) if f is not None else None, f)

    def _cc_texto_direcao(self, par: dict) -> str:
        """Plano / eixo local: a direção global que a carga vai ter (uma barra: a 1ª da seleção)."""
        from nucleo import carga_direcoes as CD
        m = self.proj.sap
        try:
            md = CD.modo(par)
            if md == "plano" and (CC.alvo(self.cc_tipo) == "nos" or not self.cc_sel):
                return f"<br>Direção: {CD.texto_vetor(CD.vetor_plano(m, par))}"
            f = next((f for f in self.cc_sel if f in m.barras), None) if CC.alvo(self.cc_tipo) == "barras" else None
            if f is not None and (CD.modo(par) == "plano" or CD.eh_local(par.get("direcao", ""))):
                d = CD.direcoes_barra(m, f, par)[0][0] * CD.direcoes_barra(m, f, par)[0][1]
                return f"<br>Direção (barra {f}): {CD.texto_vetor(d)}"
        except (ValueError, KeyError, IndexError):
            return ""
        return ""

    def _cc_tela(self) -> dict:
        ren, out = self.vista.renderer, {}
        for j, p in self.proj.sap.juntas.items():
            ren.SetWorldPoint(*p, 1.0)
            ren.WorldToDisplay()
            out[j] = np.array(ren.GetDisplayPoint()[:2])
        return out

    def cc_na_caixa(self, x0, y0, x1, y1) -> list:
        """Nós dentro da janela (pixels da vista) ou barras com as duas pontas dentro."""
        lo, hi = np.minimum([x0, y0], [x1, y1]), np.maximum([x0, y0], [x1, y1])
        tela = self._cc_tela()
        dentro = {j for j, q in tela.items() if np.all(q >= lo) and np.all(q <= hi)}
        if CC.alvo(self.cc_tipo) == "nos":
            return [j for j in self.proj.sap.juntas if j in dentro]
        return [f for f, b in self.proj.sap.barras.items() if b["i"] in dentro and b["j"] in dentro]

    # ---- mouse (chamado por interface/janela/mouse.py) ----------------------------------------------------------
    def cc_apertou(self, x, y, ctrl: bool) -> bool:
        """Botão esquerdo apertou. True = a vista não deve girar (Ctrl: começa a janela de seleção)."""
        self._cc_ini = (x, y, ctrl)
        return ctrl

    def cc_moveu(self, x, y):
        if self._cc_ini and self._cc_ini[2]:
            self._cc_banda((self._cc_ini[0], self._cc_ini[1], x, y))
            return
        if self.cc_tipo == "apoio":                                 # fixação: realça o nó/linha sob o cursor
            try:
                e = self.cc_entidade(x, y)
            except Exception:  # noqa: BLE001 — realce é só visual
                e = None
            if e != self._pm_sob:
                self._pm_sob = e
                self.desenhar()

    def cc_soltou(self, x, y):
        """Soltou: sem arrastar = clique (põe/tira); Ctrl + arrastar = tudo o que está na janela entra."""
        ini, self._cc_ini = self._cc_ini, None
        self._cc_banda(None)
        if ini is None:
            return
        x0, y0, ctrl = ini
        if max(abs(x - x0), abs(y - y0)) < ARRASTO_MIN:
            self.cc_alternar(self.cc_entidade(x, y))
        elif ctrl:
            self.cc_definir_selecao(self.cc_sel + self.cc_na_caixa(x0, y0, x, y))

    def _cc_banda(self, caixa):
        """Retângulo da janela de seleção sobre a vista (coordenadas do VTK: origem embaixo, pixels físicos)."""
        w = self.vista.interactor
        if caixa is None:
            if getattr(self, "_cc_rb", None) is not None:
                self._cc_rb.hide()
            return
        if getattr(self, "_cc_rb", None) is None:
            self._cc_rb = QRubberBand(QRubberBand.Rectangle, w)
        r = w.devicePixelRatioF() or 1.0
        x0, y0, x1, y1 = caixa
        h = w.height()
        self._cc_rb.setGeometry(QRect(int(min(x0, x1) / r), int(h - max(y0, y1) / r),
                                      max(1, int(abs(x1 - x0) / r)), max(1, int(abs(y1 - y0) / r))))
        self._cc_rb.show()

    # ---- vista -------------------------------------------------------------------------------------------------
    def cc_nos_em_previa(self) -> set:
        """Nós com a prévia do apoio (o símbolo atual deles some enquanto o painel de fixação está aberto)."""
        return set(self.cc_sel) if self.cc_ativo() and self.cc_tipo == "apoio" else set()

    def cc_desenhar(self, pl):
        """Seleção (laranja) e prévia (verde, com o valor) do painel de cargas; realce do Conferir entradas."""
        from interface.janela.conferir_entradas import desenhar_destaque
        desenhar_destaque(self, pl)
        if not self.cc_ativo() or self.so_tela(pl):                 # figura: sem seleção/prévia do painel (r44)
            return
        import pyvista as pv
        m, tam = self.proj.sap, self._tam()
        sel = [e for e in self.cc_sel if e in (m.juntas if CC.alvo(self.cc_tipo) == "nos" else m.barras)]
        rl = getattr(self, "cc_realce", None)                       # item clicado na lista do grupo (23/dez)
        if rl in m.juntas and CC.alvo(self.cc_tipo) == "nos":
            pl.add_mesh(pv.PolyData(np.array([m.juntas[rl]], float)), color=COR_REALCE, point_size=26,
                        render_points_as_spheres=True, pickable=False, name="cc_realce")
        elif rl in m.barras and CC.alvo(self.cc_tipo) == "barras":
            b = m.barras[rl]
            pl.add_mesh(self._linhas(np.array([m.juntas[b["i"]], m.juntas[b["j"]]], float), np.array([[0, 1]])),
                        color=COR_REALCE, line_width=14, pickable=False, name="cc_realce")
        if self.cc_tipo in ("apoio", "sapata"):
            self._pontos_fixacao(pl)                                # todos os nós como pontos + o que está sob o cursor
        if sel and CC.alvo(self.cc_tipo) == "nos":
            pl.add_mesh(pv.PolyData(np.array([m.juntas[j] for j in sel], float)), color=COR_SEL, point_size=16,
                        render_points_as_spheres=True, pickable=False)
        elif sel:
            pts = np.array([[m.juntas[m.barras[f][k]] for k in ("i", "j")] for f in sel], float).reshape(-1, 3)
            pl.add_mesh(self._linhas(pts, np.arange(len(pts)).reshape(-1, 2)), color=COR_SEL, line_width=8,
                        pickable=False)
        try:
            pr = CC.previa(m, self.cc_tipo, sel, self.cc_parametros(), tam)
        except ValueError:
            pr = []
        if not pr:
            return
        if self.cc_tipo == "apoio":
            self._previa_apoio(pl, [x["no"] for x in pr], pr[0]["restricao"])
            return
        caudas = np.array([x["ponto"] for x in pr])
        vetores = np.array([x["vetor"] for x in pr])
        self._setas(pl, caudas, vetores, COR_PREVIA, 0.018 * tam)
        mom = np.array([bool(x.get("momento")) for x in pr])
        if mom.any():                                               # seta dupla = momento (regra da mão direita)
            self._setas(pl, caudas[mom], vetores[mom] * 0.82, COR_PREVIA, 0.018 * tam)
        if self.cc_tipo == "dist":
            for f in {x["barra"] for x in pr}:
                pts = np.array([x["ponto"] for x in pr if x["barra"] == f])
                if len(pts) > 1:
                    pl.add_mesh(pv.lines_from_points(pts), color=COR_PREVIA, line_width=3, pickable=False)
        rot = [(x["ponto"], x["texto"]) for x in pr if x["texto"]]
        if rot:
            self._rotulos(pl, np.array([p for p, _ in rot]), [t for _, t in rot], cor=COR_PREVIA)
