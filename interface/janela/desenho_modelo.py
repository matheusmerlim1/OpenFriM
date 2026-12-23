"""Vista 3D sem resultado: modelo com a cor por perfil/material (linhas ou perfis em 3D) e as vistas de cargas —
parte da Janela, base do DesenhoMixin (saiu de desenho.py, rodada 18)."""
from __future__ import annotations
import numpy as np
from interface.janela import legenda_caixa as LC


class DesenhoModeloMixin:
    """Modelo (seções), Cargas e Cargas (todas), e o modelo de uma vista de resultado ainda sem rodada."""

    def _desenhar_modelo(self, pl, vista, combo, pts_s, elem_s, fs, ids, sel) -> str:
        malha = self._linhas(pts_s, elem_s)
        malha.cell_data["barra"] = fs
        if vista == "Cargas":
            pl.add_mesh(malha, color="#455a64", line_width=3, pickable=True)
            cab = self._desenhar_cargas(pl, combo)
        elif vista == "Cargas (todas)":
            pl.add_mesh(malha, color="#455a64", line_width=3, pickable=True)
            cab = self._desenhar_cargas(pl, None, self.arvore.padroes_visiveis())
        else:
            from nucleo import cores_modelo as CM
            m_c = self.proj.sap
            md = CM.modo(m_c)
            cores_g = CM.mapa(m_c, md, self._cores().get("barra_perfil"))
            if not getattr(self, "_tema_render", None):              # contraste com o fundo da vista
                from interface.fundo_vista import contrastar
                cores_g = contrastar(cores_g, self.cfg, self.tema)
            grupo_f = {int(f): CM.grupo_da_barra(m_c, int(f), md) for f in set(np.asarray(fs).tolist())}
            rgb_g = {g: [int(round(255 * x)) for x in CM.rgb(cores_g[g])] for g in set(grupo_f.values())}
            malha.cell_data["cor"] = np.array([rgb_g[grupo_f[f]] for f in fs.tolist()],     # cor por grupo, 1 vez
                                              dtype=np.uint8).reshape(-1, 3)
            pl.add_mesh(malha, scalars="cor", rgb=True, line_width=4, show_scalar_bar=False, pickable=True)
            if self.ck_perfis.isChecked():
                self._perfis_3d(pl, cores_g, md)
            else:                                      # em linhas: barra que é feixe de tubos com contorno
                from interface.janela.feixe_vista import marcar_feixes
                marcar_feixes(self, pl, pts_s, elem_s, fs)
            usados = [g for g in cores_g if g in set(grupo_f.values())]
            from interface.janela.valores_cargas import legenda_perfis
            if md != "unica" and legenda_perfis(self, pl):       # botão Legenda da barra de cima (22/dez)
                LC.legenda_caixa(self, pl, [[g, CM.rgb(cores_g[g])] for g in usados][:12], "line",
                                 (0.2, min(0.045 * len(usados), 0.5)), "legenda_secoes")
            cab = {"perfil": "Modelo — cor por perfil", "material": "Modelo — cor por material",
                   "unica": "Modelo"}[md] + ("" if vista == "Modelo (seções)" else
                                             f" ({vista}: rode a análise / a verificação primeiro)")
        if self.ck_rotulos.isChecked():
            self._numeros(pl, pts_s, elem_s, fs, ids)
        self._desenhar_areas_modelo(pl, combo if vista == "Cargas" else None,
                                    self.arvore.padroes_visiveis() if vista == "Cargas (todas)" else None)
        if sel is not None and not (self.ck_perfis.isChecked() and vista == "Modelo (seções)"):
            k = int(np.where(fs == sel)[0][0])                 # com os perfis em 3D o realce é o sólido azul
            pl.add_mesh(self._linhas(pts_s, elem_s[[k]]), color="magenta", line_width=9, pickable=False)
        return cab
