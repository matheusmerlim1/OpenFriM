"""Resultados em cascas e áreas e diagrama de esforços nas barras."""
from __future__ import annotations
import numpy as np
import pyvista as pv
from nucleo.projeto import ANALISES
from nucleo.grafico import COR_ACIMA_FATOR
from interface.janela.constantes import TENSAO_VISTA

# face da casca onde se lê a tensão (como o Top/Bottom do SOLIDWORKS Simulation); valor = sufixo da chave
FACES_CASCA = {"Pior das faces": "", "Superior (topo)": "_topo", "Inferior (fundo)": "_fundo", "Meio (membrana)": "_meio"}


class CascasMixin:
    """Resultados em cascas e áreas e diagrama de esforços nas barras. (parte de Janela)."""

    # ---- áreas (cascas, diafragma, corpo, só carga) ----------------------------------------------------------------
    def _para_fator(self, vista, escalares, sv, cas, g, pts, tam, rot_p, rot_t, cab):
        """Troca o resultado pelo fator valor ÷ limite de cada barra (fy, esforço de escoamento, flecha admissível),
        como a razão do SAP2000; os números escritos no modelo passam a ser o fator."""
        from nucleo.grafico import fatores, flecha_admissivel, limites_por_elemento
        og = self.grafico
        m = self.proj.sap
        f = fatores(escalares, limites_por_elemento(m, vista, g["barra"], og))
        if sv is not None:
            if vista.startswith("Tensão"):
                lims = []
                for a in cas["area"]:
                    ar = m.areas.get(int(a), {})
                    fy = m.materiais.get((m.secoes_area.get(ar.get("secao")) or {}).get("Material"), {}).get("Fy", 0)
                    lims.append(float(og.converter(fy, "tensao")) if fy else np.nan)
                sv = fatores(sv, lims)
            elif vista == "Deformada":
                adm = float(og.converter(flecha_admissivel(m, og.flecha_div, og.flecha_L)[0], "desloc"))
                sv = fatores(sv, [adm] * len(sv))
            else:
                sv = None
        if self.ck_valores.isChecked():
            rot_p.clear()
            rot_t.clear()
            meio = pts[g["elementos"]].mean(axis=1)
            for k in self._espalhar(meio, f, 0.05 * tam, maximo=30)[:30]:
                if f[k] > 0.05 * max(f.max(), 1e-12):
                    rot_p.append(meio[k])
                    rot_t.append(og.texto(f[k]))
        n_acima = int((f > 1.0).sum()) + (int((sv > 1.0).sum()) if sv is not None else 0)
        tudo = f if sv is None else np.r_[f, sv]
        cab += (f" — fator = valor ÷ limite (0 a 1, como o SAP): máx. {og.texto(tudo.max() if tudo.size else 0)}"
                + (f"; {n_acima} trecho(s) acima de 1" if n_acima else ""))
        return f, sv, "Fator (valor ÷ limite)", cab

    def _combo_face_casca(self, f):
        """Combo "Face da casca" no painel de exibição (lembrado nas configurações)."""
        from PySide6.QtWidgets import QComboBox
        self.cb_face = QComboBox()
        self.cb_face.addItems(list(FACES_CASCA))
        self.cb_face.setCurrentText(str(self.cfg.value("vista/face_casca", "Pior das faces")))
        self.cb_face.setToolTip("Tensão nas cascas/chapas: na face superior, na inferior, no meio da espessura (só "
                                "membrana) ou a pior das duas faces — como o Top/Bottom do SOLIDWORKS Simulation")
        f.addRow("Face da casca", self.cb_face)
        from interface.janela.casca_face import escolher
        self.cb_face.currentTextChanged.connect(lambda t: escolher(self, t))   # casca-4: junto do da aba 7

    def face_casca(self) -> str:
        cb = getattr(self, "cb_face", None) or getattr(self, "cb_face_res", None)
        return cb.currentText() if cb is not None else "Pior das faces"

    def _valores_casca(self, vista, cas, rod, passo):
        """Valor por elemento de casca na unidade da vista (tensão: von Mises ou normal na face escolhida em
        "Face da casca"; deformada: |δ|)."""
        if cas is None or "vm" not in cas:
            return None
        og = self.grafico
        if vista in TENSAO_VISTA:
            k = ("vm" if TENSAO_VISTA[vista] == "von_mises" else "normal") + FACES_CASCA.get(self.face_casca(), "")
            return og.converter(cas.get(k, cas["vm"]), "tensao")
        if vista == "Deformada":
            d = self.proj.deslocamentos_sap(rod, passo)[:, :3]
            return og.converter(np.linalg.norm(d[cas["quads"]].mean(axis=1), axis=1), "desloc")
        return None

    def _fy_casca(self, cas, sv, og):
        m = self.proj.sap
        k = int(np.argmax(sv))
        a = m.areas.get(int(cas["area"][k]), {})
        fy = m.materiais.get((m.secoes_area.get(a.get("secao")) or {}).get("Material"), {}).get("Fy", 0.0)
        if not fy:
            return None, "sem fy no material da casca"
        lim = float(og.converter(fy, "tensao"))
        return lim, f"fy = {og.texto(lim)} {og.unidade('tensao')} (área {cas['area'][k]})"

    @staticmethod
    def _faces(quads) -> np.ndarray:
        out = []
        for q in quads:
            u = list(dict.fromkeys(int(i) for i in q))
            out += [len(u), *u]
        return np.array(out, int)

    def _desenhar_cascas(self, pl, pts, cas, sv, titulo, faixa, est, rot_p, rot_t):
        """Malha das cascas na vista de resultado (com as cores do resultado quando houver)."""
        malha = pv.PolyData(np.asarray(pts, float), self._faces(cas["quads"]))
        if sv is None:
            pl.add_mesh(malha, color="#90a4ae", opacity=0.45, show_edges=True, edge_color="#607d8b", pickable=False)
            return None
        malha.cell_data[titulo] = sv
        ator = pl.add_mesh(malha, scalars=titulo, cmap=est.mapa, clim=faixa, n_colors=(est.n_cores or 256),
                           **({"above_color": COR_ACIMA_FATOR} if est.modo == "fator" else {}),
                           show_scalar_bar=False, show_edges=True, edge_color="#455a64", pickable=False)
        if self.ck_valores.isChecked() and len(sv):
            k = int(np.argmax(sv))
            rot_p.append(np.asarray(pts, float)[cas["quads"][k]].mean(axis=0))
            rot_t.append(f"{self.grafico.texto(sv[k])} (máx. casca)")
        return ator

    def _desenhar_areas_modelo(self, pl, combo=None, so_padroes=None):
        """Áreas do modelo (antes da análise): polígonos transparentes na cor do tipo; nas vistas de cargas, o q."""
        m = self.proj.sap
        if not m.areas:
            return
        from nucleo import areas as AR
        from interface.janela import setas_area as SA
        por_tipo: dict[str, list] = {}
        for k, a in m.areas.items():
            if a.get("chapa"):                            # chapa: o sólido dela é desenhado pelo esboço
                continue
            tipo = (m.secoes_area.get(a["secao"]) or {}).get("tipo", "carga")
            por_tipo.setdefault(tipo, []).append(k)
        for tipo, ks in por_tipo.items():
            pts, faces = [], []
            for k in ks:
                P = AR.cantos(m, k)
                faces += [len(P), *range(len(pts), len(pts) + len(P))]
                pts += list(P)
            pl.add_mesh(pv.PolyData(np.array(pts), np.array(faces)), color=self.COR_AREA.get(tipo, "#b0bec5"),
                        opacity=0.35, show_edges=True, edge_color=self.COR_AREA.get(tipo, "#b0bec5"), line_width=1,
                        pickable=False, name=f"areas_{tipo}")
        rp, rt = [], []
        if self.ck_rotulos.isChecked():
            for k in m.areas:
                rp.append(AR.cantos(m, k).mean(axis=0))
                rt.append(f"A{m.rotulos.get('areas', {}).get(k, k)}")
        if combo is not None or so_padroes is not None:
            from nucleo.conversor_sap import expandir
            try:
                casos = expandir(m, combo) if combo is not None else [(p, 1.0) for p in so_padroes]
            except (ValueError, KeyError):
                casos = [(combo, 1.0)] if combo in m.padroes else []
            soma: dict[int, float] = {}
            for nome, f in casos:
                for c in getattr(m.padroes.get(nome), "areas", []) or []:
                    soma[c.area] = soma.get(c.area, 0.0) + f * c.q
            for k, q in soma.items():
                if k in m.areas and abs(q) > 0:
                    rp.append(AR.cantos(m, k).mean(axis=0))
                    rt.append(f"{q * 1e3:.2f} kN/m²".replace(".", ","))
            itens = SA.itens_de(m, casos, self.destaque)
        else:                                             # área/chapa escolhida: as setas das cargas dela
            itens = [x for k in self._areas_escolhidas() for x in SA.da_area(m, k)]
        if itens:                                         # setas das cargas de área (como no SAP2000, 23/dez)
            SA.desenhar(pl, SA.setas_dos_itens(m, itens, self._tam()), self._tam())
        if rp:
            self._rotulos(pl, rp, rt, cor="#00695c")

    def _areas_escolhidas(self) -> list[int]:
        """Áreas do item escolhido na árvore (área, chapa) — as que mostram as setas das cargas na vista Modelo."""
        d, m = tuple(self.destaque or ()), self.proj.sap
        if len(d) >= 2 and d[0] == "area":
            return [d[1]] if d[1] in m.areas else []
        if len(d) >= 2 and d[0] == "chapa":
            return [k for k, a in m.areas.items() if a.get("chapa") == d[1]]
        return []

    def _diagrama_esforco(self, pl, rod, comp: str, passo: int, tam: float, rot_p: list, rot_t: list) -> str:
        """Diagrama do esforço como o SAP2000: faixa preenchida em cada barra (largura ∝ valor, momento do lado
        tracionado), cores pelo valor com sinal, legenda e o máximo/mínimo de cada barra escritos na ponta."""
        from nucleo.diagrama import diagrama_colunas
        from interface.janela.diagrama_vista import eixos_vista
        from nucleo.grafico import grandeza_do_componente
        og = self.grafico
        gr = grandeza_do_componente(comp)
        un = og.unidade(gr)
        titulo = f"{comp} ({un})"

        def calc():                                       # tempo-58: guardado por versão do modelo (versao_modelo)
            from nucleo.saida_sap import esforcos_colunas    # r60: em colunas (a tabela de esforcos_leitura)
            est, cols = esforcos_colunas(self.proj.sap, self.proj.mapa(rod.combo), rod.passos[passo])
            P, F, V, ext = diagrama_colunas(self.proj.sap, est["frame"], est["x"], cols[comp], comp, tam,
                                            eixos=lambda fs: eixos_vista(self, fs))     # r60: guardados
            fator_un = float(og.converter(np.array([1.0]), gr)[0]) if len(V) else 1.0
            V = V * fator_un
            borda = None
            if len(F):
                borda = borda_diagrama(P, F, V, titulo)
            return P, F, V, ext, fator_un, borda
        from interface.janela.versao_modelo import memo_varios
        P, F, V, ext, fator_un, borda = memo_varios(
            self, "diagrama_esforco", (self.proj, self.proj.sap, rod, rod.passos[passo], og),
            (comp, passo, tam, un), calc)
        cab = f"{rod.combo} — {ANALISES[rod.analise]} — diagrama de {comp} ({un})"
        if not len(F):
            return cab + " — sem esforço"
        malha = pv.PolyData(P, F)
        malha.point_data[titulo] = V
        lo, hi = float(V.min()), float(V.max())
        if hi <= lo:
            hi = lo + max(abs(lo), 1.0) * 1e-6
        est = og.estilo(f"Esforço {comp}")
        ator = pl.add_mesh(malha, scalars=titulo, cmap=est.mapa, clim=(lo, hi), n_colors=est.n_cores or 256,
                           show_scalar_bar=False, opacity=0.9, pickable=False, name="diagrama")
        pl.add_mesh(borda.copy(deep=False), color=self._cores().get("traco", "#37474f"), line_width=1,
                    pickable=False, name="diagrama_contorno")
        from nucleo.grafico import LEGENDA
        larg, alt = LEGENDA.get(est.legenda, LEGENDA["Média"])
        self._legenda(pl, ator, f"Esforço {comp}", titulo, est, (larg, alt), int(est.tam_fonte) or self._fonte(),
                      lo, hi, None, (lo, hi))
        self._faixa_atual = (lo, hi, titulo)
        if self.ck_valores.isChecked():
            pe = np.array([e[0] for e in ext]) if ext else np.zeros((0, 3))
            ve = np.array([e[1] * fator_un for e in ext])
            for k in self._espalhar(pe, np.abs(ve), 0.04 * tam, maximo=40)[:40] if len(ext) else []:
                rot_p.append(pe[k])
                rot_t.append(og.texto(ve[k]))
        k = int(np.argmax(np.abs(V)))
        return cab + f"; máximo {og.texto(V[k])} {un}"


def borda_diagrama(P, F, V, titulo: str):
    """Contorno do diagrama: as arestas de borda (nucleo/diagrama.contorno; tempo-58) ou, fora do formato das
    faixas, o extract_feature_edges do VTK de antes."""
    from nucleo.diagrama import contorno
    linhas = contorno(F, len(P))
    if linhas is not None:
        b = pv.PolyData(P, lines=linhas)
    else:
        m = pv.PolyData(P, F)
        m.point_data[titulo] = V
        return m.extract_feature_edges(boundary_edges=True, feature_edges=False, manifold_edges=False,
                                       non_manifold_edges=False)
    b.point_data[titulo] = V
    return b
