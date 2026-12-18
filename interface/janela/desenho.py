"""Desenho da vista 3D: modelo, deformada, esforços, tensões, razão e modos."""
from __future__ import annotations
import numpy as np
import pyvista as pv
from PySide6.QtCore import Qt
from interface.editor import fmt
from nucleo.projeto import ANALISES
from nucleo.grafico import COR_ACIMA_FATOR
from nucleo import registro_erros as R
from interface.janela.constantes import FAIXAS_AISC, TENSAO_VISTA, faixa_aisc
from interface.janela import legenda_caixa as LC


class DesenhoMixin:
    """Desenho da vista 3D: modelo, deformada, esforços, tensões, razão e modos. (parte de Janela)."""

    def desenhar(self, resetar_camera: bool = False, pl=None):
        if not self.proj:
            return
        pl = pl if pl is not None else self.vista
        cam = self.vista.camera_position
        if pl is self.vista:
            self._soltar_legenda()
        pl.clear()
        self._limpar_camada_sobre(pl)
        rod = self.rodada()
        passo = self.sl_passo.value() if rod else -1
        self._txt_deformacao = ""
        lim = self.esb.limite_tempo() if getattr(self, "esb", None) is not None else None
        real = self.proj.sap
        if lim is not None:                               # editando esboço: só o que veio antes dele
            from nucleo.linha_tempo import ate
            self.proj.sap, rod = ate(real, lim), None
        try:
            cab = self._desenhar(pl, self.cb_vista.currentText(), self.cb_combo.currentText(), rod, passo)
        except Exception as e:  # noqa: BLE001 — modelo incompleto durante a edição: mostra só o que der
            R.anotar("desenho da vista", self.cb_vista.currentText())
            cab = f"(vista indisponível: {e})"
            pts, elem, _, _ = self._geo_sap()
            if len(elem):
                pl.add_mesh(self._linhas(pts, elem), color="gray", line_width=3)
        finally:
            self.proj.sap = real
        try:
            self.desenhar_abracadeiras(pl, bool(getattr(self, "abrac_res", None)) and rod is not None)   # EN 12811-1
            cab = self.desenhar_abrac_edit(pl, cab)       # modo Verificar abraçadeiras: bolinhas + contagem
            self._realces(pl)
        except Exception:  # noqa: BLE001 — realce é só visual
            R.anotar("realce da seleção")
        try:
            self.esb.desenhar(pl)
        except Exception as e:  # noqa: BLE001 — esboço é só visual
            R.anotar("desenho do esboço")
            self.log(f"(esboço não desenhado: {e})")
        limpa = pl is not self.vista and getattr(self, "_limpa_fig", False)   # imagem do PowerPoint: só o modelo
        if getattr(self, "canto", None) is not None and not limpa:
            self.canto.desenhar(pl)                       # ✓ ✗ do SOLIDWORKS, na própria vista (sem caixa)
        if getattr(self, "hud", None) is not None and not limpa:
            self.hud.desenhar(pl)
        if self.esb.ativo or self.esb.escolhendo or self.esb.membro:
            cab = ""                                      # no esboço o SW não escreve nada no alto da vista
        cab = self.titulo_vista(cab, pl)                  # título editado pelo usuário (duplo clique, 16/dez)
        if pl is self.vista:
            self._cab_atual = cab
        else:
            self._cab_fig = cab                           # imagem gerada: o texto vai para o slide, à parte
        if pl is not self.vista and getattr(self, "_titulo_fig", None) is not None:  # imagem gerada: título editado pelo usuário
            cab = self._titulo_fig
        self._cabecalho(pl, cab)
        if not limpa:
            pl.add_axes(color=self._cores()["texto"])
        if not limpa:
            pl.add_text(self.nome_vista(), font_size=max(8, self._fonte() - 3), color=self._cores()["texto"],
                        position=(6, 4), name="nome_vista")                    # como o "*Isometric" do SOLIDWORKS, embaixo à esquerda
        if resetar_camera or self._sem_camera:
            self.camera(self._camera, pl)
            self._sem_camera = False
        else:
            pl.camera_position = cam
        if pl is self.vista and self.vista2 is not None:   # a 2ª vista acompanha (modelo, resultados, tema)
            try:
                self.vista2.desenhar()
            except Exception as e:  # noqa: BLE001 — a 2ª vista é só visual
                R.anotar("2ª vista")
                self.log(f"(2ª vista não desenhada: {e})")

    def dividir_tela(self, modo: str = "h") -> None:
        """Como o Options › Windows do SAP2000: "1" = uma vista; "h" = duas lado a lado; "v" = uma sobre a outra.
        A 2ª vista tem o que mostrar, a combinação e a câmera próprios."""
        from interface.vista_dupla import MODOS, VistaSecundaria
        if modo not in MODOS:
            raise ValueError(f"modo de tela inválido: {modo}")
        if modo == "1":
            if self.vista2 is not None:
                v, self.vista2 = self.vista2, None
                v.fechar()
                v.setParent(None)
                v.deleteLater()
        else:
            self.divisor.setOrientation(Qt.Horizontal if modo == "h" else Qt.Vertical)
            if self.vista2 is None:
                self.vista2 = VistaSecundaria(self, fora_da_tela=self._fora_da_tela)
                self.divisor.addWidget(self.vista2)
            tot = max(self.divisor.width() if modo == "h" else self.divisor.height(), 2)
            self.divisor.setSizes([tot // 2, tot - tot // 2])
            self.vista2.desenhar()
        for k, a in getattr(self, "ac_tela", {}).items():
            a.setChecked(k == modo)
        self.log(f"Tela: {MODOS[modo].lower()}.")

    def _desenhar(self, pl, vista, combo, rod, passo) -> str:
        pts_s, elem_s, fs, ids = self._geo_sap()
        if not len(elem_s) and not self.proj.sap.areas:
            if len(pts_s):
                pl.add_mesh(pv.PolyData(pts_s), color=self._cores()["texto"], point_size=8, render_points_as_spheres=True)
                self._rotulos(pl, pts_s, [str(j) for j in ids], cor="#6a1b9a")
            return "Modelo sem barras — desenhe no Esboço (S) e use Membro estrutural, ou crie na aba Barras"
        if self.ck_apoios.isChecked():
            self._apoios(pl)
        self._desenhar_links_modelo(pl, rod)                 # links (roxo) e links-cinta (rosa, com a força)
        sel = self.barra_sel if self.barra_sel in self.proj.sap.barras else None
        self.lb_passo.setText("–")

        sem_resultado = (rod is None and vista not in ("Razão (norma)",)) or (vista == "Razão (norma)" and not self.aisc)
        if vista in ("Modelo (seções)", "Cargas", "Cargas (todas)") or sem_resultado:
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
                cores_g = cores_g if getattr(self, "_tema_render", None) else __import__(
                    "interface.fundo_vista", fromlist=["x"]).contrastar(cores_g, self.cfg, self.tema)   # fundo
                grupo_f = {int(f): CM.grupo_da_barra(m_c, int(f), md) for f in set(np.asarray(fs).tolist())}
                rgb_g = {g: [int(round(255 * x)) for x in CM.rgb(cores_g[g])] for g in set(grupo_f.values())}
                malha.cell_data["cor"] = np.array([rgb_g[grupo_f[f]] for f in fs.tolist()],     # cor por grupo, 1 vez
                                                  dtype=np.uint8).reshape(-1, 3)
                pl.add_mesh(malha, scalars="cor", rgb=True, line_width=4, show_scalar_bar=False, pickable=True)
                if self.ck_perfis.isChecked():
                    self._perfis_3d(pl, cores_g, md)
                usados = [g for g in cores_g if g in set(grupo_f.values())]
                if md != "unica":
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

        # ---- resultados (malha de cálculo) ---------------------------------------------------------------------
        g = self.proj.geometria(combo)
        pts = g["pontos"].copy()
        tam = self._tam()
        escalares, titulo, cab = None, "", ""
        if rod and len(rod.passos) > 1:
            self.lb_passo.setText(f"passo {passo + 1}/{len(rod.passos)} — fator {rod.passos[passo].fator_carga:.3f}")
        rot_p, rot_t = [], []
        g_pts0 = None                                           # eixo indeformado (diagramas)

        if vista == "Razão (norma)":
            malha = self._linhas(pts, g["elementos"])
            malha.cell_data["barra"] = g["barra"]
            malha.cell_data["cor"] = np.array([pv.Color(faixa_aisc(self.aisc.get(f, {}).get("razao", 0.0))).int_rgb
                                               for f in g["barra"]], np.uint8)
            if self.ac_diagrama.isChecked():                    # razão como diagrama (faixa com as cores do SAP)
                from nucleo.diagrama import diagrama_elementos
                raz_e = np.array([self.aisc.get(f, {}).get("razao", 0.0) for f in g["barra"]])
                Pd, Fd, Vd = diagrama_elementos(self.proj.sap, pts, g["elementos"], raz_e, g["barra"], tam)
                pl.add_mesh(malha, color=self._cores()["texto"], line_width=2, pickable=True)
                if len(Fd):
                    dg = pv.PolyData(Pd, faces=Fd)
                    dg.point_data["cor"] = np.array([pv.Color(faixa_aisc(v)).int_rgb for v in Vd], np.uint8)
                    pl.add_mesh(dg, scalars="cor", rgb=True, opacity=0.9, pickable=False, name="diagrama")
            else:
                pl.add_mesh(malha, scalars="cor", rgb=True, line_width=6, pickable=True)
            LC.legenda_caixa(self, pl, [[t, c] for _, c, t in FAIXAS_AISC], "rectangle", (0.14, 0.2),
                             "legenda_razao")
            if self.ck_valores.isChecked():
                meio = pts_s[elem_s].mean(axis=1)
                raz = np.array([self.aisc.get(f, {}).get("razao", 0.0) for f in fs])
                for k in self._espalhar(meio, raz, 0.035 * tam):
                    rot_p.append(meio[k])
                    rot_t.append(fmt(raz[k], 2) if raz[k] >= 0.005 else "0")
            f_pior, pior = max(self.aisc.items(), key=lambda kv: kv[1]["razao"])
            cab = (f"Razão {pior.get('norma', 'AISC 360-16')} ({pior['metodo']}) — envoltória de {len(self.proj.combos_aco())} "
                   f"combinação(ões); máxima {fmt(pior['razao'], 2)} na barra {f_pior}")
        elif vista == "Modo de flambagem" and rod and rod.modos:
            k = max(self.cb_modo.currentIndex(), 0)
            lam, phi = rod.modos[k]
            d = np.array([np.r_[v[0], -v[2], v[1]] for v in phi])          # MASTAN → SAP (translações)
            pl.add_mesh(self._linhas(pts, g["elementos"]), color="lightgray", line_width=1)
            pts = pts + d / max(np.abs(d).max(), 1e-12) * 0.1 * tam
            cab = f"{combo} — modo {k + 1} de flambagem: fator de carga crítica = {fmt(lam, 2)}"
        elif rod and rod.final.desloc is not None:
            d = self.proj.deslocamentos_sap(rod, passo)[:, :3]
            pl.add_mesh(self._linhas(pts, g["elementos"]), color="lightgray", line_width=1)
            og = self.grafico
            fator = og.fator_deformada(float(np.linalg.norm(d, axis=1).max()), tam) if og.escala_auto else \
                self.sp_escala.value()
            fator = self.fator_animado(fator) if hasattr(self, "fator_animado") else fator
            g_pts0 = pts
            pts = pts + d * fator
            self._txt_deformacao = ("sem deformação" if fator == 0 else
                                    "deformada (escala " + fmt(fator, 1 if fator < 10 else 0) + "×)")
            if vista in TENSAO_VISTA:
                tp = TENSAO_VISTA[vista]
                escalares = og.converter(self.proj.tensao_elementos(rod, tp, passo), "tensao")
                un = og.unidade("tensao")
                titulo = f"σ ({un})" if tp != "von_mises" else f"σvM ({un})"
                cab = (f"{combo} — {ANALISES[rod.analise]} — {self.proj.TENSOES[tp]}; máxima "
                       f"{og.texto(float(escalares.max()) if len(escalares) else 0.0)} {un}")
                if self.ck_valores.isChecked():
                    meio = pts[g["elementos"]].mean(axis=1)
                    for k in self._espalhar(meio, escalares, 0.05 * tam)[:30]:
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
                    for k in self._espalhar(meio, escalares, 0.05 * tam)[:30]:
                        if escalares[k] > 0.05 * escalares.max():
                            rot_p.append(meio[k])
                            rot_t.append(og.texto(escalares[k]))
            else:
                un = og.unidade("desloc")
                escalares = og.converter(np.linalg.norm(d[g["elementos"]].mean(axis=1), axis=1), "desloc")
                titulo = f"|δ| ({un})"
                cab = (f"{combo} — {ANALISES[rod.analise]} — {'sem deformação' if fator == 0 else 'deformada (escala ' + fmt(fator, 1 if fator < 10 else 0) + '×)'}; "
                       f"deslocamento máximo {og.texto(og.converter(np.linalg.norm(d, axis=1).max(), 'desloc'))} {un}")
                if self.ck_valores.isChecked():
                    jn = [g["juntas"][j] for j in ids]
                    dj = og.converter(d[jn], "desloc")
                    tot = np.linalg.norm(dj, axis=1)
                    for k in self._espalhar(pts[jn], tot, 0.06 * tam)[:12]:
                        rot_p.append(pts[jn[k]])
                        rot_t.append(f"{og.texto(tot[k])} {un} (Uz {og.texto(dj[k, 2])})")
        solidos = None
        cas = self.proj.cascas(combo, rod, passo) if rod is not None and vista != "Razão (norma)" else None
        sv = self._valores_casca(vista, cas, rod, passo)
        if sv is not None and vista in TENSAO_VISTA:
            cab += f" — casca: {self.face_casca().lower()}"
        if (escalares is not None and vista != "Razão (norma)"
                and self.grafico.estilo(vista).modo == "fator"):        # como o SAP: valor ÷ limite, de 0 a 1
            escalares, sv, titulo, cab = self._para_fator(vista, escalares, sv, cas, g, pts, tam, rot_p, rot_t, cab)
        todos =escalares if sv is None else (sv if escalares is None or not len(escalares) else np.r_[escalares, sv])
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
                    for k in self._espalhar(meio, ab, 0.05 * tam)[:30]:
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
                lim, txt_lim = limite_resultado(self.proj.sap, vista, escalares, g["barra"], og)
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
                    from nucleo.diagrama import diagrama_elementos
                    Pd, Fd, Vd = diagrama_elementos(self.proj.sap, pts, g["elementos"], escalares, g["barra"], tam)
                    pl.add_mesh(malha, color=self._cores()["texto"], line_width=2, pickable=True)
                    if len(Fd):
                        alvo = pv.PolyData(Pd, faces=Fd)
                        alvo.point_data[titulo] = Vd
                        pl.add_mesh(alvo.extract_feature_edges(boundary_edges=True, feature_edges=False,
                                                               manifold_edges=False, non_manifold_edges=False),
                                    color="#37474f", line_width=1, pickable=False, name="diagrama_contorno")
                    cab += " — diagrama"
                if solidos is not None:
                    alvo = solidos.compute_normals(split_vertices=True, feature_angle=30.0, auto_orient_normals=False,
                                                   consistent_normals=False)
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
                                       **({"smooth_shading": True, "ambient": 0.3, "diffuse": 0.7}
                                          if solidos is not None else {}))
                    lim_tot = (None if est.modo == "fator" else
                               limite_resultado(self.proj.sap, vista, escalares, g["barra"], og)[0])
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
        self._rotulos(pl, rot_p, rot_t, cor=est.cor_texto or None, tam=int(est.tam_fonte) or None, fonte=est.fonte,
                      fora=est.rotulos_fora, arrastavel=True)
        if self.ck_rotulos.isChecked():
            self._numeros(pl, pts_s, elem_s, fs, ids)
        if sel is not None:
            s = np.where(g["barra"] == sel)[0]
            pl.add_mesh(self._linhas(pts, g["elementos"][s]), color="magenta", line_width=9, pickable=False)
        return cab
