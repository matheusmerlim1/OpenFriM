"""Verificar abraçadeiras (pedido de 17/dez, parte de Janela): botão da aba 3 Treliça e pau de carga que mostra TODAS
as abraçadeiras do andaime na vista 3D (bolinha magenta = editável; cinza = da feature Andaime/Contraventamento, que
se edita pela feature) com a contagem no alto da vista. Clique numa bolinha remove a abraçadeira; clique em dois
tubos cria uma no ponto de interseção dos eixos ou no par de pontos de menor distância (nucleo.abracadeiras_editar).
Ctrl+Z desfaz; Esc ou o botão de novo sai do modo."""
from __future__ import annotations

import numpy as np

from nucleo import abracadeiras_editar as AE

COR_EDITAVEL, COR_FEATURE, COR_PENDENTE = "#d500f9", "#9e9e9e", "#00b8d4"   # magenta: não é cor de perfil
TOL_PONTO, TOL_TUBO = 12.0, 10.0                  # px


class AbracEditarMixin:
    """Modo Verificar abraçadeiras: marcadores, clique remove/adiciona, Esc sai."""

    def verificar_abracadeiras(self, ligar: bool | None = None) -> bool:
        """Liga/desliga o modo (ligar=None alterna). Devolve se ficou ligado."""
        if not self.proj:
            return False
        ativo = not getattr(self, "abrac_edit", False) if ligar is None else bool(ligar)
        self.abrac_edit, self._abrac_pend, self._abrac_cache = ativo, None, None
        if ativo:
            if self.pm_ativo:
                self.fechar_pm(redesenhar=False)
            self.voltar_ao_modelo()
            lst = self.abrac_lista()
            ne = sum(x["editavel"] for x in lst)
            self.log(f"Verificar abraçadeiras: {len(lst)} abraçadeira(s) no modelo ({ne} editável(is)) — bolinha "
                     "remove; dois tubos adicionam.")
        else:
            self.log("Verificar abraçadeiras: modo encerrado.")
        self.desenhar()
        return ativo

    def abrac_lista(self) -> list[dict]:
        """Abraçadeiras do modelo (guardadas até o modelo mudar: nós/barras)."""
        m = self.proj.sap
        chave = (id(m), len(m.barras), len(m.juntas), max(m.barras, default=0), max(m.juntas, default=0))
        c = getattr(self, "_abrac_cache", None)
        if c is None or c[0] != chave:
            c = self._abrac_cache = (chave, AE.lista(m))
        return c[1]

    def _abrac_visivel(self) -> bool:
        esb = getattr(self, "esb", None)
        return bool(getattr(self, "abrac_edit", False) and self.proj and not self.pm_ativo and
                    not (esb is not None and (esb.ativo or esb.membro or esb.escolhendo)))

    def texto_abrac_edit(self) -> str:
        """Texto do alto da vista no modo (contagem e o que o clique faz)."""
        lst = self.abrac_lista()
        ne = sum(x["editavel"] for x in lst)
        pend = "  ·  1º tubo escolhido: clique no 2º" if getattr(self, "_abrac_pend", None) is not None else ""
        return (f"Verificar abraçadeiras: {len(lst)} ({ne} editáveis){pend}\n"
                "Bolinha: remove  ·  2 tubos: adiciona  ·  Ctrl+Z desfaz  ·  Esc sai")

    def desenhar_abrac_edit(self, pl, cab: str) -> str:
        """Bolinha em cada abraçadeira e o tubo já escolhido realçado; devolve o cabeçalho da vista (o do modo)."""
        import pyvista as pv
        limpa = pl is not self.vista and getattr(self, "_limpa_fig", False)
        if not self._abrac_visivel() or self.so_tela(pl) or limpa:
            return cab                                # modo de edição: só na tela, nunca nas figuras (r45)
        lst = self.abrac_lista()
        for nome, cor, sel in (("abrac_edit", COR_EDITAVEL, True), ("abrac_edit_feat", COR_FEATURE, False)):
            pts = [x["ponto"] for x in lst if x["editavel"] == sel]
            if pts:
                pl.add_mesh(pv.PolyData(np.array(pts, float)), color=cor, point_size=16,
                            render_points_as_spheres=True, pickable=False, name=nome)
        k = getattr(self, "_abrac_pend", None)
        if k is not None and k in self.proj.sap.barras:
            t = AE.tubo_da_barra(self.proj.sap, k, self._abrac_tubos())
            if t is not None:
                (a, b, _), _ = self._abrac_tubos()[t]
                pl.add_mesh(pv.Line(a, b), color=COR_PENDENTE, line_width=7, pickable=False, name="abrac_edit_pend")
        return self.texto_abrac_edit()

    def _abrac_tubos(self) -> list:
        return AE.tubos(self.proj.sap)

    def _tela_pontos(self, P) -> np.ndarray:
        """Pixels (x, y) do VTK de vários pontos 3D de uma vez (mesma conta do WorldToDisplay)."""
        ren = self.vista.renderer
        P = np.asarray(P, float).reshape(-1, 3)
        Mx = ren.GetActiveCamera().GetCompositeProjectionTransformMatrix(ren.GetTiledAspectRatio(), -1, 1)
        A = np.array([[Mx.GetElement(i, j) for j in range(4)] for i in range(4)])
        Q = np.c_[P, np.ones(len(P))] @ A.T
        ndc = Q[:, :2] / Q[:, 3:4]
        x0, y0, x1, y1 = ren.GetViewport()
        W, H = ren.GetRenderWindow().GetSize()
        return np.c_[(ndc[:, 0] + 1) / 2 * (x1 - x0) * W + x0 * W, (ndc[:, 1] + 1) / 2 * (y1 - y0) * H + y0 * H]

    def _abrac_sob(self, x, y):
        """Abraçadeira (item de abrac_lista) sob o clique, ou None."""
        lst = self.abrac_lista()
        if not lst:
            return None
        d = np.linalg.norm(self._tela_pontos([a["ponto"] for a in lst]) - (x, y), axis=1)
        k = int(np.argmin(d))
        return lst[k] if d[k] <= TOL_PONTO else None

    def _tubo_sob(self, x, y):
        """Barra de tubo solto sob o clique (a mais perto, em pixels), ou None."""
        m = self.proj.sap
        fs = [f for _, g in self._abrac_tubos() for f in g]
        if not fs:
            return None
        P = self._tela_pontos([m.juntas[m.barras[f][q]] for f in fs for q in ("i", "j")]).reshape(-1, 2, 2)
        a, v = P[:, 0], P[:, 1] - P[:, 0]
        s = np.clip(np.einsum("ij,ij->i", np.array([x, y], float) - a, v) / np.maximum((v * v).sum(1), 1e-12), 0, 1)
        d = np.linalg.norm(a + v * s[:, None] - (x, y), axis=1)
        k = int(np.argmin(d))
        return fs[k] if d[k] <= TOL_TUBO else None

    def clique_abrac_edit(self, x, y) -> bool:
        """Clique na vista com o modo ligado: bolinha → remove; tubo → 1º/2º tubo da abraçadeira nova. Devolve se o
        clique foi usado (senão a vista gira, como sempre)."""
        if not self._abrac_visivel():
            return False
        ab = self._abrac_sob(x, y)
        if ab is not None:
            return self._abrac_remover(ab)
        f = self._tubo_sob(x, y)
        if f is None:
            return False
        pend = getattr(self, "_abrac_pend", None)
        if pend is None or pend not in self.proj.sap.barras:
            self._abrac_pend = f
            self.log("Verificar abraçadeiras: 1º tubo escolhido — clique no 2º tubo (Esc cancela).")
            self.desenhar()
            return True
        self._abrac_pend = None
        return self._abrac_adicionar(pend, f)

    def _abrac_remover(self, ab: dict) -> bool:
        if not ab["editavel"]:
            self.log(f"Verificar abraçadeiras: abraçadeira da feature {ab['feature']} — edite pela feature "
                     "(Remover tubo / Incluir tubo).")
            return True
        self.marco()
        try:
            txt = AE.remover(self.proj.sap, ab)
        except ValueError as e:
            self.esb.historico.pop()
            self._atualizar_desfazer()
            self.log(f"Verificar abraçadeiras: {e}")
            return True
        self.log(f"Verificar abraçadeiras: {txt} (Ctrl+Z desfaz).")
        self._abrac_mudou()
        return True

    def _abrac_adicionar(self, f1, f2) -> bool:
        self.marco()
        try:
            r = AE.adicionar(self.proj.sap, f1, f2)
        except ValueError as e:
            vars(self.proj.sap).update(self.esb.historico.pop())       # nada muda (o tubo pode ter sido partido)
            self._atualizar_desfazer()
            self.log(f"Verificar abraçadeiras: {e}")
            self.desenhar()
            return True
        onde = (f"no cruzamento dos eixos (nó {r['no']})" if "no" in r else
                f"barra {r['ligacao']} entre os eixos, {r['d']:.1f} mm (ponto de menor distância)")
        self.log(f"Verificar abraçadeiras: abraçadeira adicionada {onde} (Ctrl+Z desfaz)."
                 + (f" Aviso: {r['aviso']}." if r["aviso"] else ""))
        self._abrac_mudou()
        return True

    def _abrac_mudou(self):
        self._abrac_cache = None
        self.editor.recarregar()
        self._modelo_mudou(desenhar=False)
        self.desenhar()
