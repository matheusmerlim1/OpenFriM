"""Desenho do esboço na vista: linhas, arcos, pontos, relações e cotas."""
from __future__ import annotations
from nucleo.idioma import texto  # dicas da vista no idioma escolhido (português: o próprio texto)
import numpy as np
import pyvista as pv
from nucleo import cota_geo as CG
from nucleo import esboco as S
from nucleo import esboco_geo as G
from nucleo import esboco_rel as R
from interface.esboco.cores import paleta
from interface.esboco_dialogos import COR_ESTADO
from interface.esboco.util import _tracejar


class DesenhoEsbocoMixin:
    """Desenho do esboço na vista: linhas, arcos, pontos, relações e cotas. (parte de ControleEsboco)."""

    def _pal(self) -> dict:
        """Cores do esboço para o fundo atual (interface/esboco/cores.py)."""
        return paleta(self.j)

    # ---- desenho -------------------------------------------------------------------------------------------------
    def desenhar(self, pl):
        """Linhas do esboço (sempre; cor do estado: preta totalmente definida, azul subdefinida, vermelha em
        conflito) e, editando, grade do plano, pontas e cotas."""
        if not self.j.proj:
            return
        if not (self.ativo or self.membro or self.escolhendo or self.criando_plano) and self.j.mostrando_resultado():
            return                                    # resultado na tela: só o que foi modelado, sem o esboço
        self.desenhar_chapas(pl)
        self.desenhar_canto(pl)
        self.desenhar_acessorios(pl)                  # tampas, reforços, cordões de solda
        self._marcar_esboco()                         # o que foi desenhado agora é do esboço aberto
        ls = self.linhas
        c = paleta(self.j)                            # cores do fundo atual (claro/escuro), lidas a cada desenho
        self.linha_sob = None                         # pl.clear() levou o pré-realce
        fs = max(8, self.j._fonte() - 4)
        if self.escolhendo:
            self._desenhar_planos(pl)
        elif self.criando_plano:
            self.desenhar_plano_pm(pl)
        p = self.plano if self.ativo else None
        if p is not None:
            u0, u1, v0, v1 = self._extensao()
            tam_pl = max(u1 - u0, v1 - v0)
            atras = -p.normal * 0.002 * tam_pl
            if self.pe.ck_ver_grade.isChecked():           # grade só se pedida (um pouco atrás: linhas por cima)
                g = self.pe.sp_grade.value()
                passo = g * max(1, int(np.ceil(tam_pl / (40 * g))))
                us = np.arange(np.floor(u0 / passo) * passo, u1 + passo / 2, passo)
                vs = np.arange(np.floor(v0 / passo) * passo, v1 + passo / 2, passo)
                G = [(p.para_3d((u, vs[0])), p.para_3d((u, vs[-1]))) for u in us] + \
                    [(p.para_3d((us[0], v)), p.para_3d((us[-1], v))) for v in vs]
                pl.add_mesh(pv.line_segments_from_points(np.array(G).reshape(-1, 3) + atras), color=c["grade"],
                            line_width=1, pickable=False)
            self._desenhar_origem(pl, p, 0.035 * tam_pl, c["origem"])
        st = self.estado()                            # dentro e fora da edição: preta definida, azul sub
        esb = S.esboco_do_modelo(self.m)
        if ls:
            from interface.janela.olho_vista import olho_vale                 # figura de relatório: tudo
            oc = self.j.esbocos_ocultos() if olho_vale(self.j, pl) else set()   # ocultos (menos o aberto)
            from nucleo.visibilidade import linha_oculta                      # esboço ou plano (olho, 23/dez)
            escondidas = {k for k, ln in enumerate(ls) if linha_oculta(ln, oc) and not (self.ativo and self._meu(ln))}
            outros = [k for k, ln in enumerate(ls) if not self._meu(ln) and k not in escondidas]   # outro esboço: cinza
            fora = set(outros) | escondidas
            cons = [k for k, ln in enumerate(ls) if ln.get("construcao") and not ln["perfil"] and k not in fora]
            sem = [k for k, ln in enumerate(ls) if not ln["perfil"] and not ln.get("construcao") and k not in fora]
            com = [k for k, ln in enumerate(ls) if ln["perfil"] and k not in fora]
            grupos = [(outros, c["outro"], 2)]
            if st is not None:                             # cores do SW: azul sub, preto definido, vermelho conflito
                for chave in ("sub", "def", "conf"):
                    grupos.append(([k for k in sem if st["linhas"].get(k, "sub") == chave], c[chave], 3))
            else:
                grupos.append((sem, c["linha"], 3))
            grupos += [(com if (self.ativo or self.membro) else [], c["membro"], 2)]
            for idx, cor, w in grupos + [(self.sel, c["sel"], 7)]:
                idx = [k for k in idx if k < len(ls)]
                if idx:
                    P = np.array([[ls[k]["a"], ls[k]["b"]] for k in idx]).reshape(-1, 3)
                    pl.add_mesh(pv.line_segments_from_points(P), color=cor, line_width=w, pickable=False)
            if cons and (self.ativo or self.membro):       # construção tracejada; linha de centro traço-ponto
                por_cor = {}
                for k in cons:
                    cor = c["outro"] if ls[k].get("ref_perfil") else \
                        c[st["linhas"].get(k, "sub")] if st is not None else c["linha"]   # aresta: cinza
                    por_cor.setdefault(cor, []).extend(_tracejar(ls[k]["a"], ls[k]["b"], ls[k].get("centro")))
                for cor, P in por_cor.items():
                    pl.add_mesh(pv.line_segments_from_points(np.array(P).reshape(-1, 3)), color=cor,
                                line_width=1.5, pickable=False)
        self._desenhar_arcos_pontos(pl, esb, st, c)
        if self.membro:
            self.desenhar_grupos(pl)                  # outros grupos, segmento destacado, bolinhas de canto
        if self.membro and self.pmb.ck_ver3d.isChecked():
            self._previa_perfil(pl)
        if p is None:
            if self.membro:
                self.j.statusBar().showMessage(
                    f"Membro estrutural ({self.pmb.cb_perfil.currentText()}): {len(self.sel)} linha(s) — clique nas "
                    "linhas; ✓ ou Enter aplica, Esc cancela")
            return
        no_plano = [k for k, ln in enumerate(ls) if abs(p.distancia(ln["a"])) < 1 and abs(p.distancia(ln["b"])) < 1
                    and self._meu(ln)]
        if no_plano:
            por_cor = {}
            for k in no_plano:
                cor = c["membro"] if ls[k]["perfil"] else (c[st["linhas"].get(k, "sub")] if st is not None
                                                            else c["linha"])
                por_cor.setdefault(cor, []).extend((ls[k]["a"], ls[k]["b"]))
            for cor, pts in por_cor.items():
                pl.add_mesh(pv.PolyData(np.array(pts)), color=cor, point_size=6, render_points_as_spheres=True,
                            pickable=False)
        if self.ini is not None or self.pts:
            Q = [p.para_3d(q) for q in ([self.ini] if self.ini is not None else []) + list(self.pts)]
            pl.add_mesh(pv.PolyData(np.array(Q)), color=c["previa"], point_size=12,
                        render_points_as_spheres=True, pickable=False)
        self._desenhar_relacoes_cotas(pl, esb, fs, tam_pl, c)
        self.desenhar_fora(pl)                          # Converter: linhas de outro esboço escolhidas / sob o cursor
        self.j.barra_estado(st["texto"] if st is not None else "Subdefinido",
                            f"Editando esboço — {p.nome}",
                            COR_ESTADO["conf"] if st is not None and st["conflitos"] else
                            "#111111" if st is not None and st["gl"] == 0 else COR_ESTADO["sub"])
        self._previa(pl)

    def _desenhar_origem(self, pl, p, tam, cor="#d32f2f"):
        """Origem do esboço como no SOLIDWORKS: só duas setas vermelhas (u e v) saindo do 0,0 e um ponto."""
        segs = []
        for d, n in ((np.array([1.0, 0.0]), np.array([0.0, 1.0])), (np.array([0.0, 1.0]), np.array([1.0, 0.0]))):
            ponta = d * tam
            segs += [(p.para_3d((0.0, 0.0)), p.para_3d(ponta)),
                     (p.para_3d(ponta), p.para_3d(ponta - d * 0.3 * tam + n * 0.15 * tam)),
                     (p.para_3d(ponta), p.para_3d(ponta - d * 0.3 * tam - n * 0.15 * tam))]
        pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=cor, line_width=2.5,
                    pickable=False)
        pl.add_mesh(pv.PolyData(np.array([p.para_3d((0.0, 0.0))])), color=cor, point_size=7,
                    render_points_as_spheres=True, pickable=False)

    def _segs_previa(self) -> list:
        ks = sorted({k for g in self.gr_grupos() for k in g["linhas"]}) if self.membro else self.sel
        segs = [(self.linhas[k]["a"], self.linhas[k]["b"]) for k in ks if k < len(self.linhas)]
        esb = S.esboco_do_modelo(self.m)
        for o in esb["arcos"]:
            if f"A{o['id']}" in self.sel_ext:
                segs += G.segmentos_arco_membro(o)
        return segs

    def barras_em_previa(self, tol: float = 1.0) -> set:
        """Barras do modelo que estão sobre as linhas selecionadas no Membro estrutural (vão trocar de perfil): a vista
        não as desenha enquanto a prévia está à mostra — senão o perfil antigo esconde o novo."""
        if not (self.membro and self.pmb.ck_ver3d.isChecked()):
            return set()
        segs = [(np.asarray(a, float), np.asarray(b, float)) for a, b in self._segs_previa()]

        def sobre(p):
            for a, b in segs:
                ab = b - a
                L2 = float(ab @ ab)
                if L2 < 1e-12:
                    continue
                u = min(max(float((p - a) @ ab) / L2, 0.0), 1.0)
                if np.linalg.norm(a + u * ab - p) <= tol:
                    return True
            return False
        return {f for f, br in self.m.barras.items()
                if sobre(self.m.juntas[br["i"]]) and sobre(self.m.juntas[br["j"]])}

    def _previa_perfil(self, pl):
        """Membro estrutural: o perfil nas linhas de todos os grupos, cada um com a sua configuração."""
        self.previa_grupos(pl)

    def _desenhar_arcos_pontos(self, pl, esb, st, c=None):
        """Arcos/círculos (cor do estado; construção tracejada) e pontos de esboço. c = paleta do fundo."""
        c = c or paleta(self.j)
        sel_arcos = {x for x in self.sel_ext if x[0] == "A" and "." not in x}
        for k, o in enumerate(esb["arcos"]):
            Pa = G.pontos_arco(o, 4.0)
            ref = f"A{o['id']}"
            if ref in sel_arcos:
                cor, w = c["sel"], 6
            elif o.get("perfil"):
                cor, w = c["membro"], 2
            elif o.get("construcao"):
                cor, w = c["construcao"], 2
            else:
                cor, w = (c[st["arcos"].get(k, "sub")] if st is not None else c["linha"]), 3
            if o.get("construcao") and ref not in sel_arcos:
                segs = [(Pa[i], Pa[i + 1]) for i in range(0, len(Pa) - 1, 2)]
            else:
                segs = [(Pa[i], Pa[i + 1]) for i in range(len(Pa) - 1)]
            if segs:
                pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=cor, line_width=w,
                            pickable=False)
        if (self.ativo or self.membro) and esb["pontos"]:
            cores = [c[st["pontos"].get(k, "sub")] if st is not None else c["linha"]
                     for k in range(len(esb["pontos"]))]
            for cor in set(cores):
                Q = np.array([o["p"] for o, cc in zip(esb["pontos"], cores) if cc == cor])
                pl.add_mesh(pv.PolyData(Q), color=cor, point_size=9, render_points_as_spheres=True, pickable=False)
        if self.ativo:
            e = esb
            Q = [R.coord(e, x) for x in self.sel_ext + self._cota_pend if "." in x or x[0] in "PO"]
            if Q:
                pl.add_mesh(pv.PolyData(np.array(Q)), color=c["sel"], point_size=14, render_points_as_spheres=True,
                            pickable=False)

    def _desenhar_relacoes_cotas(self, pl, esb, fs, tam_pl, c=None):
        """Glifos das relações (ao lado da entidade) e cotas de comando (valor em caixa), como no SOLIDWORKS."""
        p = self.plano
        gl = R.glifos(self.m)
        if gl:
            desl = p.v * 0.012 * tam_pl + p.u * 0.012 * tam_pl
            pl.add_point_labels(np.array([q + desl for q, _ in gl]), [t for _, t in gl], font_size=max(8, fs - 1),
                                text_color="#2e7d32", shape_color="#e8f5e9", shape_opacity=0.8, show_points=False,
                                always_visible=True, pickable=False)
        self._desenhar_cotas(pl, esb, fs, c)

    def _px(self, pl) -> float:
        """Tamanho de 1 pixel no mundo (no plano do esboço), para setas e folgas de tamanho fixo na tela."""
        cam = pl.camera
        from interface.janela.layout import tamanho_tela
        h = tamanho_tela(pl)[1]
        if cam.GetParallelProjection():
            return 2.0 * cam.GetParallelScale() / h
        return 2.0 * cam.GetDistance() * np.tan(np.radians(cam.GetViewAngle() / 2)) / h

    def _desenhar_cotas(self, pl, esb, fs, pal=None):
        """Cotas como no SOLIDWORKS: linhas de chamada, linha de cota com setas cheias, valor no meio girado com a
        linha, preto (branco no fundo escuro) e sem caixa (vermelho se em conflito; azul se selecionada)."""
        pal = pal or paleta(self.j)
        from vtkmodules.vtkRenderingCore import vtkTextActor
        p = self.plano
        self._cotas_tela = []
        cs = esb.get("cotas", [])
        if not cs or p is None:
            return
        px = self._px(pl)
        st = self.estado()
        conf = {o[1] for o in (st or {}).get("conflitos", []) if o[0] == "cota"}
        por_cor: dict = {}
        for k, c in enumerate(cs):
            p = self.plano_da_cota(c["refs"], c.get("pos"))     # esboço 3D: plano que passa pela entidade
            g = CG.geometria(self.m, c, p, px)
            if g is None:
                continue
            cor = pal["cota_sel"] if k == self.cota_sel else pal["cota_conf"] if k in conf else pal["cota"]
            segs, tris = por_cor.setdefault(cor, ([], []))
            segs += [(p.para_3d(a), p.para_3d(b)) for a, b in g["segs"]]
            tris += [[p.para_3d(q) for q in CG.triangulo_seta(a, d, px)] for a, d in g["setas"]]
            q3 = p.para_3d(g["pos"])
            self._cotas_tela.append((k, q3, g["texto"]))
            tx = vtkTextActor()
            tx.SetInput(texto(g["texto"]))
            tp = tx.GetTextProperty()
            tp.SetFontFamilyToArial()
            tp.SetFontSize(fs + 3)
            tp.SetColor(*[int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)])
            tp.SetJustificationToCentered()
            tp.SetVerticalJustificationToCentered()
            tp.SetOrientation(g["ang"])
            tx.GetPositionCoordinate().SetCoordinateSystemToWorld()
            tx.GetPositionCoordinate().SetValue(*q3)
            pl.add_actor(tx, reset_camera=False, pickable=False)
        for cor, (segs, tris) in por_cor.items():
            if segs:
                pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=cor, line_width=1.3,
                            pickable=False)
            if tris:
                V = np.array(tris).reshape(-1, 3)
                F = np.hstack([[3, 3 * i, 3 * i + 1, 3 * i + 2] for i in range(len(tris))])
                pl.add_mesh(pv.PolyData(V, faces=F), color=cor, pickable=False, lighting=False)
