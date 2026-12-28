"""Câmera, tema e rótulos de valores (arrastáveis, com linha de chamada, máx./mín.)."""
from __future__ import annotations
import math

import numpy as np
import pyvista as pv
from PySide6.QtWidgets import QApplication


class VistaMixin:
    """Câmera, tema e rótulos de valores (arrastáveis, com linha de chamada, máx./mín.). (parte de Janela)."""

    def nome_vista(self) -> str:
        return self.NOMES_VISTA.get(self._camera, "")

    def camera(self, qual: str, pl=None):
        pl = pl if pl is not None else self.vista
        if qual == "esboco":                              # normal ao plano do esboço (ou 3D se saiu do esboço)
            if self.esb.ativo and self.esb.plano is not None:
                self.esb.camera_normal(pl)
                return
            qual = "iso"
        if qual in ("isometrica", "perspectiva"):           # imagens do relatório (não mudam a câmera da tela)
            pl.view_isometric()
            if qual == "perspectiva":                     # oblíqua, de outro lado e mais baixa, com perspectiva
                pl.camera.Azimuth(70)
                pl.camera.Elevation(-15)
                pl.camera.OrthogonalizeViewUp()
                pl.disable_parallel_projection()
            else:
                pl.enable_parallel_projection()
            self.enquadrar(pl, render=False)
            pl.camera.zoom(1.1)
            pl.render()
            return
        self._camera = qual
        {"iso": pl.view_isometric, "xy": pl.view_xy, "xz": pl.view_xz, "yz": pl.view_yz}[qual]()
        if qual != "iso":
            pl.enable_parallel_projection()
        else:
            pl.disable_parallel_projection()
        self.enquadrar(pl, render=False)
        pl.camera.zoom(1.15 if qual == "iso" else 1.0)
        pl.render()

    def enquadrar(self, pl=None, render=True):
        """Ajustar à tela (Zoom to Fit do SW): enquadra o modelo sem mudar a direção da vista."""
        pl = pl if pl is not None else self.vista
        if self.proj and self.proj.sap.juntas:          # enquadra o modelo (rótulos e setas não contam)
            P = np.array(list(self.proj.sap.juntas.values()))
            folga = 0.08 * self._tam()
            lo, hi = P.min(axis=0) - folga, P.max(axis=0) + folga
            pl.reset_camera(bounds=(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
        else:
            pl.reset_camera()
        if render:
            pl.render()

    # ---- desenho -----------------------------------------------------------------------------------------------
    def _tam(self) -> float:
        """Tamanho do modelo (maior lado da caixa dos nós, ≥ 1 m); nas figuras de um lote, 1× por modelo
        (plotter_lote.memo: ~9 chamadas por figura, 1,6 ms cada no andaime grande)."""
        from interface.janela.versao_modelo import memo_modelo       # tempo-57: também fora do lote, por versão
        return memo_modelo(self, "tam", self.proj.sap, self._tam_calc)

    def _tam_calc(self) -> float:
        P = np.array(list(self.proj.sap.juntas.values())) if self.proj.sap.juntas else np.zeros((1, 3))
        return float(max(np.ptp(P, axis=0).max(), 1000.0))

    def _fonte(self) -> int:
        return int(self.sp_fonte.value())

    def _cores(self) -> dict:
        from interface import fundo_vista as FV, tema as T                 # figura exportada: tema puro (claro)
        if self._tema_render or getattr(self, "cfg", None) is None:
            return T.cores(self._tema_render or getattr(self, "tema", None))
        return FV.cores_vista(self.cfg, getattr(self, "tema", None))

    def definir_tema(self, nome: str) -> None:
        """Tema claro/escuro/CAESAR II: janelas, vista 3D e textos; fica salvo para a próxima vez."""
        from interface import tema as T
        self.tema = T.valido(nome)
        self.cfg.setValue("tema", self.tema)
        T.aplicar_qt(QApplication.instance(), self.tema)
        T.aplicar_status(self.statusBar(), self.tema)
        if getattr(self, "ac_escuro", None) is not None:
            self.ac_escuro.blockSignals(True)
            self.ac_escuro.setChecked(self.tema == "escuro")
            self.ac_escuro.blockSignals(False)
        from interface import fundo_vista
        fundo_vista.aplicar(self)                        # o fundo escolhido vale em todo tema
        if self.proj:
            self.desenhar()
        self.log(f"Tema {T.cores(self.tema)['nome'].lower()}.")

    def _vistas(self) -> list:
        return [self.vista] + ([self.vista2.pl] if getattr(self, "vista2", None) is not None else [])

    def _rotulos(self, pl, pts, textos, cor=None, fundo=None, tam=None, fonte="Arial", fora=False, arrastavel=False):
        """fora = valores afastados da estrutura com linha de chamada; arrastavel = valores do resultado, que o
        usuário pode puxar com o mouse (a posição fica guardada por resultado e ponto; linha fina até a origem)."""
        c = self._cores()
        cor, fundo = cor or c["texto"], fundo or c["rotulo_fundo"]
        if arrastavel and pl is self.vista:
            self._rotulos_vista = []
        if len(pts) and (fora or arrastavel):
            pts = np.asarray(pts, float)
            vista = self.cb_vista.currentText()
            desl = getattr(self, "_rot_desloc", {})
            off = self._afastamentos(pl, pts) if fora else np.zeros_like(pts)
            pos = pts.copy()
            for k, p0 in enumerate(pts):
                d = desl.get((vista, self._chave_rot(p0)))
                pos[k] = p0 + (np.asarray(d) if d is not None else off[k])
            mov = np.linalg.norm(pos - pts, axis=1) > 1e-9
            if mov.any():
                seg = np.empty((2 * int(mov.sum()), 3))
                seg[0::2], seg[1::2] = pts[mov], pos[mov]
                pl.add_mesh(pv.line_segments_from_points(seg), color=cor, line_width=1, pickable=False,
                            name="rotulos_chamada")
            if arrastavel and pl is self.vista:
                self._rotulos_vista = [(self._chave_rot(p0), p0, pos[k]) for k, p0 in enumerate(pts)]
            pts = pos
        if len(pts):
            pl.add_point_labels(np.asarray(pts, float), list(textos), font_size=tam or self._fonte(), text_color=cor,
                                font_family=fonte.lower(),
                                shape_color=fundo, shape_opacity=0.75, point_size=0, show_points=False,
                                always_visible=True, margin=2, pickable=False)

    @staticmethod
    def _chave_rot(p) -> tuple:
        return tuple(round(float(v), 1) for v in p)

    def _afastamentos(self, pl, pts) -> np.ndarray:
        """Deslocamento de cada valor para fora da estrutura: no plano da tela, a partir do centro do modelo."""
        cam = pl.camera
        frente = np.subtract(cam.focal_point, cam.position)
        frente = frente / (np.linalg.norm(frente) or 1.0)
        cima = np.asarray(cam.up, float)
        cima = cima - frente * np.dot(cima, frente)
        cima = cima / (np.linalg.norm(cima) or 1.0)
        centro = pts.mean(axis=0)
        dist = 0.07 * self._tam()
        out = np.zeros_like(pts)
        for k, p in enumerate(pts):
            d = p - centro
            d = d - frente * np.dot(d, frente)                     # só o que aparece na tela
            n = np.linalg.norm(d)
            out[k] = (d / n if n > 1e-6 * self._tam() else cima) * dist
        return out

    def _arrastaveis(self) -> list:
        """[(chave, origem, posição)] dos rótulos que o mouse pode arrastar: os valores do resultado (com Valores
        ligado) e os rótulos curtos das abraçadeiras (pior caso e tubo da equação (9))."""
        val = list(getattr(self, "_rotulos_vista", []) or []) if self.ck_valores.isChecked() else []
        return val + list(getattr(self, "_rotulos_abrac", []) or [])

    def _rotulo_sob(self, x, y, raio=14):
        """Índice (em _arrastaveis) do rótulo sob o cursor, em pixels da tela."""
        ren = self.vista.renderer
        melhor, dmin = None, raio
        for k, (_, _, pos) in enumerate(self._arrastaveis()):
            ren.SetWorldPoint(*pos, 1.0)
            ren.WorldToDisplay()
            dx, dy, _ = ren.GetDisplayPoint()
            dd = ((dx - x) ** 2 + (dy - y) ** 2) ** 0.5
            if dd < dmin:
                melhor, dmin = k, dd
        return melhor

    def _mundo_na_tela(self, x, y, ref):
        """Ponto 3D sob o pixel (x, y), na mesma profundidade de ref."""
        ren = self.vista.renderer
        ren.SetWorldPoint(*ref, 1.0)
        ren.WorldToDisplay()
        z = ren.GetDisplayPoint()[2]
        ren.SetDisplayPoint(x, y, z)
        ren.DisplayToWorld()
        w = ren.GetWorldPoint()
        return np.array(w[:3]) / (w[3] or 1.0)

    def arrastar_rotulo(self, k: int, x, y, soltar: bool = False):
        """Move o valor k para o pixel (x, y) (linha fina até o ponto de origem)."""
        chave, p0, _ = self._arrastaveis()[k]
        if not hasattr(self, "_rot_desloc"):
            self._rot_desloc = {}
        self._rot_desloc[(self.cb_vista.currentText(), chave)] = self._mundo_na_tela(x, y, p0) - p0
        self.desenhar()

    def rotulos_no_lugar(self):
        """Volta todos os valores para a posição automática."""
        self._rot_desloc = {}
        self.desenhar()

    def _maxmin(self, pl, ator, og):
        """Setas no máximo e no mínimo do resultado, com o valor (como no SOLIDWORKS Simulation)."""
        try:
            ds = ator.mapper.dataset
            v = np.asarray(ds.active_scalars, float)
        except Exception:  # noqa: BLE001
            return
        if v is None or not len(v) or not np.isfinite(v).any():
            return
        locs = ds.points if len(v) == ds.n_points else np.asarray(ds.cell_centers().points)
        cam = pl.camera
        frente = np.subtract(cam.focal_point, cam.position)
        frente = frente / (np.linalg.norm(frente) or 1.0)
        cima = np.asarray(cam.up, float) - frente * np.dot(cam.up, frente)
        cima = cima / (np.linalg.norm(cima) or 1.0)
        tam = self._tam()
        h = 0.035 * tam
        cor = self._cores()["texto"]
        pts, txt = [], []
        for nome, k, sinal in (("Máx.", int(np.nanargmax(v)), 1), ("Mín.", int(np.nanargmin(v)), -1)):
            p = np.asarray(locs[k], float)
            d = cima * sinal                                       # máximo com a seta de cima, mínimo de baixo
            pl.add_mesh(pv.Cone(center=p + d * h / 2, direction=-d, height=h, radius=0.3 * h, resolution=16),
                        color="#d50000" if sinal > 0 else "#2962ff", pickable=False, name=f"maxmin_seta_{nome}")
            q = p + d * 2.6 * h
            pl.add_mesh(pv.Line(p + d * h, q), color=cor, line_width=2, pickable=False, name=f"maxmin_linha_{nome}")
            pts.append(q)
            txt.append(f"{nome}: {og.texto(v[k])}")
        pl.add_point_labels(np.array(pts), txt, font_size=self._fonte(), text_color=cor, bold=True,
                            shape_color=self._cores()["rotulo_fundo"], shape_opacity=0.9, show_points=False,
                            always_visible=True, margin=3, pickable=False, name="maxmin_texto")

    @staticmethod
    def _espalhar(pts, valores, dist, maximo: int | None = None):
        """Índices em ordem de |valor| decrescente, sem dois rótulos mais perto que dist (evita texto encavalado).
        maximo: para depois de escolher tantos (os mesmos primeiros da lista completa — quem mostra só 30 rótulos
        não espera a lista dos 37 mil elementos, 23/dez).
        Os já escolhidos ficam numa grade de células de lado dist: só os das 27 células vizinhas podem estar mais
        perto que dist — o mesmo teste de antes, só neles (18/dez: cada rótulo contra todos os escolhidos, 7–20 s
        por desenho de resultado no andaime de 6 900 barras)."""
        from itertools import product
        ordem = np.argsort(-np.abs(np.asarray(valores)))
        P = np.asarray(pts, float) if len(ordem) else np.empty((0, 3))
        if not (dist > 0) or not np.all(np.isfinite(P)) or P.ndim != 2:
            esc = []                                           # caso raro: a conta de antes, todos contra todos
            for k in ordem:
                if all(np.linalg.norm(pts[k] - pts[e]) >= dist for e in esc):
                    esc.append(k)
                    if maximo is not None and len(esc) >= maximo:
                        break
            return esc
        C = np.floor(P / (dist * 1.000001)).astype(np.int64)                          # lado > dist
        C -= C.min(axis=0, initial=0) - 1 if len(C) else 0                            # células ≥ 1
        B = int(C.max(initial=0)) + 2
        peso = [B ** (P.shape[1] - 1 - a) for a in range(P.shape[1])]
        if B ** P.shape[1] < 2 ** 62:                     # célula → um inteiro (23/dez: sem tuplas)
            cel = (C @ np.array(peso, np.int64)).tolist() if len(C) else []
        else:                                             # grade enorme (dist minúscula): inteiros do Python
            cel = [sum(x * w for x, w in zip(c, peso)) for c in C.tolist()]
        viz = [sum(d * w for d, w in zip(dd, peso)) for dd in product((0, -1, 1), repeat=P.shape[1])]
        # a própria célula primeiro (rodada 7): o rótulo recusado quase sempre tem vizinho nela — a decisão (algum
        # escolhido a menos de dist?) não depende da ordem em que as células são olhadas
        grade: dict = {}
        esc = []
        if isinstance(pts, np.ndarray) and pts.dtype == np.float64 and P.shape[1] == 3:
            X = P.tolist()             # float64 em 3D: √(dx² + dy² + dz²) do Python = np.linalg.norm, bit a bit
            for k in ordem.tolist():
                c, (x, y, z) = cel[k], X[k]
                for d in viz:
                    for e in grade.get(c + d, ()):
                        u, v, w = X[e]
                        if math.sqrt((x - u) * (x - u) + (y - v) * (y - v) + (z - w) * (z - w)) < dist:
                            break
                    else:
                        continue
                    break
                else:
                    esc.append(k)
                    grade.setdefault(c, []).append(k)
                    if maximo is not None and len(esc) >= maximo:
                        break
            return esc
        for k in ordem.tolist():
            c = cel[k]
            if all(np.linalg.norm(pts[k] - pts[e]) >= dist for d in viz for e in grade.get(c + d, ())):
                esc.append(k)
                grade.setdefault(c, []).append(k)
                if maximo is not None and len(esc) >= maximo:
                    break
        return esc
