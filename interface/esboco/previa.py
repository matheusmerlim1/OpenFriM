"""Prévias durante o desenho: cota, linha seguindo o mouse e valores digitados."""
from __future__ import annotations
from nucleo.idioma import texto  # dicas da vista no idioma escolhido (português: o próprio texto)
import numpy as np
import pyvista as pv
from PySide6.QtWidgets import QDialog
from nucleo import cota_geo as CG
from interface.esboco_dialogos import DialogoModificar
from nucleo import esboco as S
from nucleo import esboco_cliques as C
from nucleo import esboco_rel as R
from interface.esboco.cores import paleta


class PreviaMixin:
    """Prévias durante o desenho: cota, linha seguindo o mouse e valores digitados. (parte de ControleEsboco)."""

    def previa_cota(self, pl, uv):
        """Cota inteligente com a(s) entidade(s) já clicada(s): a cota acompanha o cursor e muda de tipo conforme o
        lugar (acima/abaixo = largura, ao lado = altura, na diagonal = comprimento), como no SOLIDWORKS. Devolve o
        tipo mostrado (ou None)."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        for n in self.PREVIA_COTA:
            pl.remove_actor(n)
        self.tipo_previa_cota = None
        p = self.plano_da_cota(self._cota_pend) if self._cota_pend else self.plano
        if not (self.ativo and self.ferramenta == "cota" and self._cota_pend and p is not None and uv is not None):
            return None
        try:
            tipo, refs = CG.tipo_e_refs(self.m, list(self._cota_pend), p, uv)
            base = self._base_pl()
            v = R.valor_atual(self.m, tipo, refs, base)
            c = {"tipo": tipo, "refs": refs, "valor": v if tipo in ("angulo", "angulo_eixo") else abs(v),
                 "pos": p.para_3d(uv), "base": base}
            px = self._px(pl)
            g = CG.geometria(self.m, c, p, px)
        except Exception:  # noqa: BLE001 — prévia é só visual
            return None
        if g is None:
            return None
        if g["segs"]:
            pl.add_mesh(pv.line_segments_from_points(np.array([(p.para_3d(a), p.para_3d(b)) for a, b in g["segs"]])
                                                     .reshape(-1, 3)), color=paleta(self.j)["previa"], line_width=1.6,
                        pickable=False, name=self.PREVIA_COTA[0])
        if g["setas"]:
            V = np.array([[p.para_3d(q) for q in CG.triangulo_seta(a, d, px)] for a, d in g["setas"]]).reshape(-1, 3)
            F = np.hstack([[3, 3 * i, 3 * i + 1, 3 * i + 2] for i in range(len(V) // 3)])
            pl.add_mesh(pv.PolyData(V, faces=F), color=paleta(self.j)["previa"], pickable=False, lighting=False,
                        name=self.PREVIA_COTA[1])
        tx = vtkTextActor()
        tx.SetInput(texto(g["texto"]))
        tp = tx.GetTextProperty()
        tp.SetFontFamilyToArial()
        tp.SetFontSize(max(8, self.j._fonte() - 3) + 3)
        tp.SetColor(*[int(paleta(self.j)["previa"][i:i + 2], 16) / 255 for i in (1, 3, 5)])
        tp.SetJustificationToCentered()
        tp.SetVerticalJustificationToCentered()
        tp.SetOrientation(g["ang"])
        tx.GetPositionCoordinate().SetCoordinateSystemToWorld()
        tx.GetPositionCoordinate().SetValue(*p.para_3d(g["pos"]))
        pl.add_actor(tx, reset_camera=False, pickable=False, name=self.PREVIA_COTA[2])
        self.tipo_previa_cota = tipo
        self.pe.rel.lb_sel.setText(f"Cota: {', '.join(self._cota_pend)} — {R.COTAS[tipo]} {g['texto']}: clique onde a "
                                   "cota fica (Esc encerra a Cota inteligente)")
        return tipo

    def cota_na_tela(self, x, y) -> int | None:
        """Índice da cota cujo valor está sob o cursor (como clicar no número da cota no SOLIDWORKS)."""
        if not self._cotas_tela:
            return None
        T = self._tela([q for _, q, _ in self._cotas_tela])
        melhor = None
        for (k, _, txt), (tx, ty) in zip(self._cotas_tela, T):
            dx, dy = abs(x - tx), abs(y - ty)
            if dx <= len(txt) * 4.5 + 8 and dy <= 11:
                d = dx + dy
                if melhor is None or d < melhor[0]:
                    melhor = (d, k)
        return None if melhor is None else melhor[1]

    def _pedir_valor(self, titulo: str, valor: float, sufixo: str = " mm"):
        """Caixa Modificar (SOLIDWORKS). Devolve (valor, ok)."""
        d = DialogoModificar(self.j, titulo, valor, sufixo)
        ok = d.exec() == QDialog.Accepted
        return d.valor(), ok

    def mover(self, x, y):
        """Movimento do mouse: linha/retângulo "elástico" até o cursor, com comprimento e H/V."""
        if self.escolhendo or self.criando_plano:
            self.passar_plano(self.plano_na_tela(x, y))
            return
        if self.ativo and self.arrasto:
            self.arrastar(x, y)
            return
        if self.ativo and self.ferramenta == "cota" and self._cota_pend and self.plano is not None:
            pc = self.plano_da_cota(self._cota_pend)
            q = pc.raio(*self._raio(x, y))
            self.previa_cota(self.j.vista, None if q is None else pc.para_2d(q))
            self.j.vista.render()
            return
        if self.ativo and self.ferramenta in ("aparar", "tesoura"):
            self.previa_corte(x, y)                              # trecho que sai, em vermelho
            return
        if self.ativo and (self.ferramenta == "selecionar" or self.convertendo):
            self.passar_fora(x, y)                               # linha de outro esboço: pré-realce (Converter)
            self.realce_sob(x, y)                                # linha sob o cursor já muda de cor
            return
        if not self.ativo or self.ferramenta not in ("linha", "retangulo", *C.CLIQUES):
            return
        r = self.ponto(x, y)
        if r is None:
            return
        self.cursor = r
        self._previa(self.j.vista)
        self.j.vista.render()

    def realce_sob(self, x, y):
        """Pré-realce (como no SOLIDWORKS): a linha sob o cursor aparece na cor da seleção, mais fina, antes do clique."""
        pl = self.j.vista
        ref = self.entidade_na_tela(x, y) if self.plano is not None else None
        k = next((i for i, ln in enumerate(self.linhas) if ref == f"L{ln['id']}"), None)
        if k == getattr(self, "linha_sob", None):
            return
        self.linha_sob = k
        pl.remove_actor("esb_sob")
        if k is not None and k not in self.sel:
            ln = self.linhas[k]
            pl.add_mesh(pv.line_segments_from_points(np.array([ln["a"], ln["b"]], float)), color=paleta(self.j)["sel"],
                        line_width=5, opacity=0.75, pickable=False, name="esb_sob")
        pl.render()

    def _previa(self, pl):
        nomes = ("esb_prev", "esb_cursor", "esb_rot")
        if self.cursor is None or not self.ativo:
            for n in nomes:
                pl.remove_actor(n)
            self._previa_3d(pl, None)
            self._previa_dica(pl)
            return
        p = self.plano
        uv, rel, enc = self.cursor
        c3 = self._snap3d if (self.modo3d and self._snap3d is not None) else p.para_3d(uv)
        self._previa_3d(pl, c3)                 # esboço 3D: eixos do plano seguido, projeção e cota na linha
        self._previa_dica(pl)                   # linha tocada: pontas e ponto médio à mostra
        pl.add_mesh(pv.PolyData(np.array([c3])), color=paleta(self.j)["sel"] if enc in ("origem", "ponta", "meio", "centro", "nó", "interseção", "sobre a linha") else paleta(self.j)["previa"],
                    point_size=11, render_points_as_spheres=True, pickable=False, name="esb_cursor")
        rot = f"({uv[0]:.0f}, {uv[1]:.0f})"
        if self.ferramenta in C.CLIQUES and self.ferramenta != "linha_centro":
            linhas = C.previa(p, self.ferramenta, self.pts, uv, self.tang) if self.pts else []
            if linhas:
                segs = [(L[i], L[i + 1]) for L in linhas for i in range(len(L) - 1)]
                pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=paleta(self.j)["previa"],
                            line_width=3, pickable=False, name="esb_prev")
            else:
                pl.remove_actor("esb_prev")
            rot = C.rotulo(p, self.ferramenta, self.pts, uv) or rot
        elif self.ini is not None:
            if self.ferramenta == "retangulo":
                try:
                    segs = S.retangulo(p, self.ini, uv)
                except ValueError:
                    segs = [(p.para_3d(self.ini), c3)]
                d = np.abs(uv - self.ini)
                rot = f"{d[0]:.0f} × {d[1]:.0f}"
            elif self.modo3d and self.ini3d is not None:
                segs = [(self.ini3d, c3)]
                dd = c3 - self.ini3d
                L = float(np.linalg.norm(dd))
                rot = f"L = {L:.0f}  Δ = ({dd[0]:.0f}, {dd[1]:.0f}, {dd[2]:.0f})" + (f"  [{rel}]" if rel else "")
            else:
                segs = [(p.para_3d(self.ini), c3)]
                L = float(np.linalg.norm(uv - self.ini))
                ang = float(np.degrees(np.arctan2(*(uv - self.ini)[::-1])))
                rot = f"L = {L:.0f}  {ang:.1f}°" + (f"  [{rel}]" if rel else "")
            pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=paleta(self.j)["previa"], line_width=3,
                        pickable=False, name="esb_prev")
        else:
            pl.remove_actor("esb_prev")
        if enc in ("origem", "ponta", "meio", "centro", "nó", "interseção", "sobre a linha"):
            rot += f"  ⟵ {enc}"
        pl.add_point_labels(np.array([c3]), [rot], font_size=max(8, self.j._fonte() - 3), text_color="#004d40",
                            shape_color="#e0f2f1", shape_opacity=0.85, show_points=False, always_visible=True,
                            pickable=False, name="esb_rot")
