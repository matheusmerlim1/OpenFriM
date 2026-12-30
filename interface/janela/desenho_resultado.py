"""Desenho dos resultados na vista 3D (rodada 54 de organização: o _desenhar saiu de interface/janela/desenho.py,
que chegava a 363 linhas — mesmo texto): modelo sem barras, modelo/cargas sem resultado e, na malha de cálculo,
deformada, esforços, tensões (barras e cascas), razão pela norma, modos de flambagem e seções escoadas."""
from __future__ import annotations
import numpy as np
import pyvista as pv
from interface.editor import fmt
from nucleo.projeto import ANALISES
from nucleo.grafico import COR_ACIMA_FATOR
from nucleo.casca_tensoes import cascas as cascas_lote
from interface.janela.constantes import TENSAO_VISTA
from interface.janela import sapata_vista as SV
from interface.janela.desenho_modelo import DesenhoModeloMixin


class DesenhoResultadoMixin(DesenhoModeloMixin):
    """Resultados na vista 3D (parte de Janela, por DesenhoMixin)."""

    def _comp_max(self) -> float:
        """A barra mais longa (flecha admissível L = 0), guardada por versão do modelo (tempo-57: ~3 ms por desenho
        da deformada no andaime de 11 mil barras)."""
        from interface.janela.versao_modelo import memo_modelo
        from nucleo.grafico import comprimentos
        sap = self.proj.sap
        return memo_modelo(self, "comp_max", sap, lambda: max(comprimentos(sap).tolist(), default=0.0))

    def _desenhar(self, pl, vista, combo, rod, passo) -> str:
        pts_s, elem_s, fs, ids = self._geo_sap()
        if not len(elem_s) and not self.proj.sap.areas:
            if len(pts_s):
                pl.add_mesh(pv.PolyData(pts_s), color=self._cores()["texto"], point_size=8,
                            render_points_as_spheres=True)
                self._rotulos(pl, pts_s, [str(j) for j in ids], cor="#6a1b9a")
            return "Modelo sem barras — desenhe no Esboço (S) e use Membro estrutural, ou crie na aba Barras"
        if self.ck_apoios.isChecked():
            self._apoios(pl)
        self._desenhar_links_modelo(pl, rod)                 # links (roxo) e links-cinta (rosa, com a força)
        self._desenhar_chumbadores(pl, rod)                  # chumbador especificado e razão no apoio (19/dez)
        SV.desenhar(self, pl)                                # sólidos das sapatas e a prévia do painel (22/dez)
        sel = self.barra_sel if self.barra_sel in self.proj.sap.barras else None
        self.lb_passo.setText("–")

        sem_resultado = ((rod is None and vista not in ("Razão (norma)",))
                         or (vista == "Razão (norma)" and not self.aisc))
        if vista in ("Modelo (seções)", "Cargas", "Cargas (todas)") or sem_resultado:
            return self._desenhar_modelo(pl, vista, combo, pts_s, elem_s, fs, ids, sel)

        # ---- resultados (malha de cálculo) ---------------------------------------------------------------------
        g = self.proj.geometria(combo)
        pts = g["pontos"].copy()
        tam = self._tam()
        escalares, titulo, cab = None, "", ""
        self._face_legenda = None                               # casca-4: face da casca na legenda (topo/fundo/meio)
        if rod and len(rod.passos) > 1:
            self.lb_passo.setText(f"passo {passo + 1}/{len(rod.passos)} — fator {rod.passos[passo].fator_carga:.3f}")
        rot_p, rot_t = [], []
        g_pts0, cab_tensao = None, None                         # eixo indeformado (diagramas); cabeçalho σ

        if vista == "Razão (norma)":                      # linhas, diagrama ou perfis 3D (interface.janela.vista_razao)
            from interface.janela.vista_razao import desenhar_razao
            cab, _ = desenhar_razao(self, pl, combo, pts, g, pts_s, elem_s, fs, tam, rot_p, rot_t)
        elif vista == "Modo de flambagem" and rod and rod.modos:
            k = max(self.cb_modo.currentIndex(), 0)
            lam, phi = rod.modos[k]
            d = np.array([np.r_[v[0], -v[2], v[1]] for v in phi])          # MASTAN → SAP (translações)
            pl.add_mesh(self._linhas(pts, g["elementos"]), color="lightgray", line_width=1)
            pts = pts + d / max(np.abs(d).max(), 1e-12) * 0.1 * tam
            cab = f"{combo} — modo {k + 1} de flambagem: fator de carga crítica = {fmt(lam, 2)}"
        elif rod and rod.final.desloc is not None:
            d = self.proj.deslocamentos_sap(rod, passo)[:, :3]
            og = self.grafico
            fator = og.fator_deformada(float(np.linalg.norm(d, axis=1).max()), tam) if og.escala_auto else \
                self.sp_escala.value()
            fator = self.fator_animado(fator) if hasattr(self, "fator_animado") else fator
            fig_fator = getattr(self, "_fator_fig", None)          # figura da memória: escala própria (0 = indeformada)
            if fig_fator is not None:
                fator = float(fig_fator)
            if not (fig_fator is not None and fator == 0):        # na memória indeformada não há geometria cinza
                pl.add_mesh(self._linhas(pts, g["elementos"]), color="lightgray", line_width=1)
            g_pts0 = pts
            pts = pts + d * fator
            txt_def = ("geometria indeformada" if fig_fator is not None and fator == 0 else "sem deformação"
                       if fator == 0 else "deformada (escala " + fmt(fator, 1 if fator < 10 else 0) + "×)")
            self._txt_deformacao = txt_def
            if vista in TENSAO_VISTA:
                tp = TENSAO_VISTA[vista]
                escalares = og.converter(self.proj.tensao_elementos(rod, tp, passo), "tensao")
                un = og.unidade("tensao")
                titulo = f"σ ({un})" if tp != "von_mises" else f"σvM ({un})"
                cab_tensao = (f"{combo} — {ANALISES[rod.analise]} — {self.proj.TENSOES[tp]}; máxima ", f" {un}")
                cab = og.texto(float(escalares.max()) if len(escalares) else 0.0).join(cab_tensao)
                if self.ck_valores.isChecked():
                    meio = pts[g["elementos"]].mean(axis=1)
                    for k in self._espalhar(meio, escalares, 0.05 * tam, maximo=30)[:30]:
                        if escalares[k] > 0.05 * escalares.max():
                            rot_p.append(meio[k])
                            rot_t.append(og.texto(escalares[k]))
            elif vista.startswith("Esforço") and self.ac_diagrama.isChecked():
                cab = self._diagrama_esforco(pl, rod, vista.split()[-1], passo, tam, rot_p, rot_t)
                pts = g_pts0                                     # diagrama no eixo indeformado (como o SAP)
            elif vista.startswith("Esforço"):
                comp = vista.split()[-1]
                from nucleo.grafico import grandeza_do_componente
                gr = grandeza_do_componente(comp)
                escalares = og.converter(self.proj.momento_elementos(rod, comp, passo), gr)
                un = og.unidade(gr)
                titulo = f"|{comp}| ({un})"
                cab = f"{combo} — {ANALISES[rod.analise]} — esforço {comp} ({un})"
                if self.ck_valores.isChecked():
                    meio = pts[g["elementos"]].mean(axis=1)
                    for k in self._espalhar(meio, escalares, 0.05 * tam, maximo=30)[:30]:
                        if escalares[k] > 0.05 * escalares.max():
                            rot_p.append(meio[k])
                            rot_t.append(og.texto(escalares[k]))
            else:
                un = og.unidade("desloc")
                escalares = og.converter(np.linalg.norm(d[g["elementos"]].mean(axis=1), axis=1), "desloc")
                titulo = f"|δ| ({un})"
                cab = (f"{combo} — {ANALISES[rod.analise]} — "
                       + (f"deslocamento ({un}) — {txt_def}" if fig_fator is not None else txt_def) + "; "
                       f"deslocamento máximo {og.texto(og.converter(np.linalg.norm(d, axis=1).max(), 'desloc'))} {un}")
                if self.ck_valores.isChecked():
                    jn = [g["juntas"][j] for j in ids]
                    dj = og.converter(d[jn], "desloc")
                    tot = np.linalg.norm(dj, axis=1)
                    for k in self._espalhar(pts[jn], tot, 0.06 * tam, maximo=12)[:12]:
                        rot_p.append(pts[jn[k]])
                        rot_t.append(f"{og.texto(tot[k])} {un} (Uz {og.texto(dj[k, 2])})")
        solidos = None
        cas = cascas_lote(self.proj, combo, rod, passo) if rod is not None and vista != "Razão (norma)" else None
        sv = self._valores_casca(vista, cas, rod, passo)
        if sv is not None and vista in TENSAO_VISTA:
            if cab_tensao is not None and len(sv):              # 29/dez: só barras → "máxima 0 MPa" em cascas
                cab = self.grafico.texto(float(np.max(np.r_[escalares, sv]))).join(cab_tensao)
            cab += f" — casca: {self.face_casca()}"             # sem lower(): o nome da face tem tradução
            self._face_legenda = self.face_casca()
        if (escalares is not None and vista != "Razão (norma)"
                and self.grafico.estilo(vista).modo == "fator"):        # como o SAP: valor ÷ limite, de 0 a 1
            escalares, sv, titulo, cab = self._para_fator(vista, escalares, sv, cas, g, pts, tam, rot_p, rot_t, cab)
        todos =escalares if sv is None else (sv if escalares is None or not len(escalares) else np.r_[escalares, sv])
        if escalares is not None and not np.size(todos):  # 29/dez: em CASCAS, vista sem valor (zero-size array no min)
            escalares = None
            cab += " — sem valores desta vista no modelo em cascas"
        diagrama_on = vista.startswith("Esforço") and self.ac_diagrama.isChecked() and rod is not None
        # tensões e deslocamentos também como diagrama (faixa preenchida no eixo indeformado, como o SAP2000); com o
        # filtro ligado, barras coloridas: o diagrama não mostra o filtro e ele era ignorado sem aviso (18/dez)
        diag_geral = (self.ac_diagrama.isChecked() and rod is not None and escalares is not None and
                      (vista in TENSAO_VISTA or vista == "Deformada") and len(escalares) == len(g["elementos"])
                      and (getattr(self, "filtro", None) is None or self.filtro.parametros() is None))
        if diag_geral:
            if g_pts0 is not None:                               # diagrama no eixo indeformado
                pts = g_pts0
                rot_p[:] = []
                rot_t[:] = []
                if self.ck_valores.isChecked():
                    meio = pts[g["elementos"]].mean(axis=1)
                    ab = np.abs(escalares)
                    for k in self._espalhar(meio, ab, 0.05 * tam, maximo=30)[:30]:
                        if ab[k] > 0.05 * ab.max():
                            rot_p.append(meio[k])
                            rot_t.append(self.grafico.texto(escalares[k]))
            diagrama_on = True
        if vista != "Razão (norma)" and self.ck_perfis_res.isChecked() and not diagrama_on:   # resultado no perfil 3D
            solidos = self.solidos_deformados(combo, pts, escalares)
        if vista != "Razão (norma)":
            malha = self._linhas(pts, g["elementos"])
            malha.cell_data["barra"] = g["barra"]
            if solidos is not None:                       # linhas finas só para o clique; o sólido mostra o resultado
                pl.add_mesh(malha, color="#455a64", line_width=1, opacity=0.25, pickable=True)
            elif not diagrama_on:                         # em linhas: barra que é feixe de tubos com contorno
                from interface.janela.feixe_vista import marcar_feixes
                marcar_feixes(self, pl, pts, g["elementos"], g["barra"])
            if escalares is None:
                if solidos is not None:
                    from interface.perfil_ui import desenhar_solido
                    desenhar_solido(pl, solidos, self._cores()["barra"], nome="perfil_resultado")
                elif diagrama_on:                             # eixo das barras sob o diagrama
                    pl.add_mesh(malha, color=self._cores()["texto"], line_width=2, pickable=True)
                else:
                    pl.add_mesh(malha, color=self._cores()["barra"], line_width=4, pickable=True)
            else:
                og = self.grafico
                malha.cell_data[titulo] = escalares
                est = og.estilo(vista)
                from nucleo.grafico import limite_resultado
                lim, txt_lim = limite_resultado(self.proj.sap, vista, escalares, g["barra"], og, self._comp_max)
                lim_res = lim                                  # tempo-57: o da legenda (a mesma conta, 1×)
                if lim is None and sv is not None and vista.startswith("Tensão"):
                    lim, txt_lim = self._fy_casca(cas, sv, og)
                self._txt_limite[vista] = (f"{est.pct:g} % de {txt_lim}" if lim else txt_lim)
                if est.modo == "limite":
                    cab += f" — escala até {est.pct:g} % do limite ({txt_lim})"
                else:
                    lim = None
                lo, hi = og.faixa_resultado(vista, todos, lim)
                if hi <= lo:                                   # resultado constante (ex.: tudo zero)
                    hi = lo + max(abs(lo), 1.0) * 1e-6
                self._faixa_atual = (float(np.min(todos)), float(np.max(todos)), titulo)
                from nucleo.grafico import LEGENDA
                larg, alt = LEGENDA.get(est.legenda, LEGENDA["Média"])
                fs_leg = int(est.tam_fonte) or self._fonte()
                alvo = malha
                if diag_geral:
                    from interface.janela.diagrama_vista import diagrama    # r60: geometria guardada
                    Pd, Fd, Vd = diagrama(self, pts, g, escalares, tam)
                    pl.add_mesh(malha, color=self._cores()["texto"], line_width=2, pickable=True)
                    if len(Fd):
                        alvo = pv.PolyData(Pd, faces=Fd)
                        alvo.point_data[titulo] = Vd
                        from interface.janela.cascas import borda_diagrama     # tempo-58: sem o VTK
                        pl.add_mesh(borda_diagrama(Pd, Fd, Vd, titulo),
                                    color="#37474f", line_width=1, pickable=False, name="diagrama_contorno")
                    cab += " — diagrama"
                if solidos is not None:
                    from interface.janela.solidos_base import com_normais
                    alvo = com_normais(self, solidos)         # geometria das normais guardada (rodada 20)
                    alvo.point_data[titulo] = alvo.point_data["resultado"]
                msk = None if diag_geral else self._mascara_filtro(escalares, g)
                if msk is not None:                           # filtro: fora dele, cinza (como o SW Simulation)
                    from interface.filtro_resultado import COR_FORA
                    un = titulo[titulo.rfind("(") + 1:-1] if titulo.endswith(")") and "(" in titulo else ""
                    cab += " — " + self.filtro.descricao(un)
                    if solidos is None:
                        dentro, fora = np.where(msk)[0], np.where(~msk)[0]
                        if len(fora):
                            pl.add_mesh(malha.extract_cells(fora), color=COR_FORA, line_width=3, pickable=True,
                                        name="filtro_fora")
                        alvo = malha.extract_cells(dentro)
                    else:
                        ativo = msk[np.asarray(alvo.cell_data["elem"], int)]
                        fora = alvo.extract_cells(np.where(~ativo)[0])
                        if fora.n_cells:
                            pl.add_mesh(fora, color=COR_FORA, smooth_shading=True, ambient=0.3, diffuse=0.7,
                                        pickable=False, name="filtro_fora")
                        alvo = alvo.extract_cells(np.where(ativo)[0])
                    if not alvo.n_cells:
                        cab += " (nenhum trecho passa no filtro)"
                    self._filtro_msk = msk
                    keep = self._rotulos_no_filtro(pts, g, rot_p, msk)
                    rot_p[:] = [rot_p[k] for k in keep]
                    rot_t[:] = [rot_t[k] for k in keep]
                if not alvo.n_cells:
                    alvo = None
                if alvo is not None:
                    ator = pl.add_mesh(alvo, scalars=titulo, cmap=est.mapa, line_width=5, pickable=solidos is None,
                                       clim=(lo, hi), n_colors=est.n_cores or 256, show_scalar_bar=False,
                                       **({"above_color": COR_ACIMA_FATOR} if est.modo == "fator" else {}),
                                       **({"smooth_shading": True, "ambient": 0.3, "diffuse": 0.7,
                                           "name": "perfil_resultado"} if solidos is not None else {}))
                    lim_tot = None if est.modo == "fator" else lim_res
                    self._legenda(pl, ator, vista, titulo, est, (larg, alt), fs_leg, lo, hi, lim_tot,
                                  (float(np.min(todos)), float(np.max(todos))))
                if cas is not None:
                    at_c = self._desenhar_cascas(pl, pts, cas, sv, titulo, (lo, hi), est, rot_p, rot_t)
                    if alvo is None and at_c is not None:      # só cascas: a legenda vem delas
                        lim_c = lim if lim else (self._fy_casca(cas, sv, og)[0] if vista.startswith("Tensão") else None)
                        self._legenda(pl, at_c, vista, titulo, est, (larg, alt), fs_leg, lo, hi, lim_c,
                                      (float(np.min(todos)), float(np.max(todos))))
            if cas is not None and escalares is None:
                self._desenhar_cascas(pl, pts, cas, None, "", (0, 1), None, rot_p, rot_t)
        if rod and rod.analise == "inel2" and rod.passos[passo].escoou is not None and vista != "Razão (norma)":
            esc = rod.passos[passo].escoou
            locais = [pts[g["elementos"][e, k]] for e in range(len(esc)) for k in (0, 1) if esc[e, k]]
            if locais:
                pl.add_mesh(pv.PolyData(np.array(locais)), color="yellow", point_size=14,
                            render_points_as_spheres=True, pickable=False)
                cab += f" — {len(locais)} seção(ões) escoada(s)"
        est = self.grafico.estilo(vista)                 # propriedades do gráfico deste resultado (texto)
        tam_fig = getattr(self, "_tam_rotulo_fig", None)          # figura da memória: ≥ 9 pt no Word
        self._rotulos(pl, rot_p, rot_t, cor=est.cor_texto or None, tam=tam_fig or int(est.tam_fonte) or None,
                      fonte=est.fonte, fora=est.rotulos_fora or bool(tam_fig), arrastavel=not tam_fig)
        if self.ck_rotulos.isChecked():
            self._numeros(pl, pts_s, elem_s, fs, ids)
        if sel is not None:
            s = np.where(g["barra"] == sel)[0]
            pl.add_mesh(self._linhas(pts, g["elementos"][s]), color="magenta", line_width=9, pickable=False)
        return cab
