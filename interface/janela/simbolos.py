"""Símbolos do modelo na vista: apoios, fixações, links e setas de cargas."""
from __future__ import annotations
import numpy as np
import pyvista as pv
from interface.editor import fmt
from interface.estudo import cor_padrao
from nucleo import registro_erros as R


COR_SETA_FIG = "#d50000"         # memória: força concentrada em vermelho forte
COMP_SETA_FIG = 0.09            # comprimento da seta ≈ 9 % do tamanho do modelo (só na memória)


class SimbolosMixin:
    """Símbolos do modelo na vista: apoios, fixações, links e setas de cargas. (parte de Janela)."""

    def _geo_sap(self):
        """Barras do SAP (sem subdivisão): pontos, pares de índices, ids das barras, ids dos nós."""
        m = self.proj.sap
        ids = sorted(m.juntas)
        idx = {j: k for k, j in enumerate(ids)}
        pts = np.array([m.juntas[j] for j in ids]) if ids else np.zeros((0, 3))
        fs = sorted(m.barras)
        elem = np.array([[idx[m.barras[f]["i"]], idx[m.barras[f]["j"]]] for f in fs], int).reshape(-1, 2)
        return pts, elem, np.array(fs, int), ids

    def _tam_apoio(self, nos) -> tuple[float, float]:
        """(altura do símbolo, quanto descer a ponta): visível ao lado do modelo e, com os perfis em 3D, maior que o
        perfil e começando abaixo dele (o nó fica no eixo da barra)."""
        m = self.proj.sap
        s = 0.055 * self._tam()
        desce = 0.0
        if self._perfis_visiveis():
            alt = [float(m.secoes.get(b["secao"], {}).get("t3", 0) or 0) for b in m.barras.values()
                   if b["i"] in nos or b["j"] in nos]
            if alt:
                s = max(s, 1.3 * max(alt))
                desce = max(alt) / 2
        return s, desce

    def _apoios(self, pl):
        from interface.simbolos_apoio import desenhar_sap as desenhar_apoios
        m = self.proj.sap
        if not self.mostrando_resultado():                 # rótulas e molas das pontas de barra (só no modelo)
            from interface.janela.simbolos_molas import desenhar_liberacoes
            desenhar_liberacoes(self, pl)
        if not m.restricoes:
            return 0
        s, desce = self._tam_apoio(set(m.restricoes))
        em_previa = self.cc_nos_em_previa()                # painel de fixação aberto: a prévia fica no lugar
        return desenhar_apoios(pl, [(r, m.juntas[j] - [0, 0, desce]) for j, r in m.restricoes.items()
                                    if j in m.juntas and j not in em_previa], s, nome="apoios")

    def _pontos_fixacao(self, pl):
        """Fixação (painel de cargas) ou Link abertos: todos os nós aparecem como pontos que dá para escolher (os já
        fixados em azul), e o nó ou a linha sob o cursor fica realçado — como os vértices e arestas no SOLIDWORKS."""
        m = self.proj.sap
        livres = [m.juntas[j] for j in m.juntas if j not in m.restricoes]
        fixos = [m.juntas[j] for j in m.restricoes if j in m.juntas]
        tam = max(8, self._fonte() - 2)
        if livres:
            pl.add_mesh(pv.PolyData(np.array(livres)), color=self._cores().get("traco", "#37474f"), point_size=tam,
                        render_points_as_spheres=True, pickable=False, name="pontos_fixacao")
        if fixos:
            pl.add_mesh(pv.PolyData(np.array(fixos)), color="#1f4e9c", point_size=tam + 2,
                        render_points_as_spheres=True, pickable=False, name="pontos_fixados")
        e = self._pm_sob
        if e is None:
            return
        cor = "#ffab40"
        if isinstance(e, tuple) and e[1] in m.barras:
            b = m.barras[e[1]]
            pts = np.array([m.juntas[b["i"]], m.juntas[b["j"]]])
            pl.add_mesh(self._linhas(pts, np.array([[0, 1]])), color=cor, line_width=9, pickable=False,
                        name="sob_cursor")
            pl.add_mesh(pv.PolyData(pts), color=cor, point_size=tam + 8, render_points_as_spheres=True,
                        pickable=False, name="sob_cursor_pontas")
        elif e in m.juntas:
            pl.add_mesh(pv.PolyData(np.array([m.juntas[e]])), color=cor, point_size=tam + 12,
                        render_points_as_spheres=True, pickable=False, name="sob_cursor")

    def _desenhar_links_modelo(self, pl, rod=None) -> int:
        """Links comuns em roxo; links-cinta (nucleo/cintas) em rosa e mais grossos e, com resultado estático, o
        rótulo 'T = … — cor da cinta recomendada' no meio (força desta combinação; cinta pela envoltória da análise).
        Devolve o nº de rótulos de cinta."""
        from interface.esboco.cores import paleta
        from nucleo import cintas as CI
        from interface.lingas_ui import desenhar as desenhar_lingas      # lingas: cabo fino / frouxa tracejada
        desenhar_lingas(self, pl, rod)
        m = self.proj.sap
        if not m.links:
            return 0
        comuns = [(lk["i"], lk["j"]) for lk in m.links.values() if not lk.get("cinta")]
        if comuns:
            self._desenhar_links(pl, comuns)
        ks = [k for k in CI.cintas(m) if m.links[k]["i"] in m.juntas and m.links[k]["j"] in m.juntas]
        if not ks:
            return 0
        self._desenhar_links(pl, [(m.links[k]["i"], m.links[k]["j"]) for k in ks], cor=paleta(self)["cinta"],
                             nome="cintas", largura=5)
        if rod is None or rod.analise == "flamb" or rod.final.esforcos is None:
            return 0
        try:
            agora = {r["link"]: r for r in CI.resultados(self.proj, [rod])}
            env = {r["link"]: r for r in CI.resultados(self.proj, [r for (_, a), r in self.proj.rodadas.items()
                                                                     if a == rod.analise])}
        except Exception:  # noqa: BLE001 — rótulo é só visual
            R.anotar("rótulo das cintas")
            return 0
        pts, txt = [], []
        for k in ks:
            if k in agora and k in env:
                lk = m.links[k]
                pts.append((np.asarray(m.juntas[lk["i"]], float) + np.asarray(m.juntas[lk["j"]], float)) / 2)
                r = dict(env[k], T=agora[k]["T"])
                txt.append(CI.rotulo_vista(r, getattr(self, "grafico", None)))
        if pts:
            self._rotulos(pl, np.array(pts), txt, cor=paleta(self)["cinta"])
        return len(pts)

    def _desenhar_chumbadores(self, pl, rod=None) -> int:
        """Com resultado estático: rótulo abaixo de cada apoio com chumbador — chumbador especificado e razão do
        ACI 318-19 Cap. 17 (envoltória da análise), verde até 1,0 e vermelho acima (cores da Razão (norma)).
        Devolve o nº de rótulos. Figura (imagem_analise): só com chumbadores=True (_chumb_fig; a tela sempre mostra)."""
        from nucleo import chumbadores as CH
        from nucleo.figura_razao import CORES
        m = self.proj.sap
        if getattr(self, "_chumb_fig", None) is False:
            return 0
        if not getattr(m, "chumbadores", None) or rod is None or rod.analise == "flamb" or rod.final.reacoes is None:
            return 0
        try:
            res = CH.resultados(self.proj, [r for (_, a), r in self.proj.rodadas.items() if a == rod.analise])
        except Exception:  # noqa: BLE001 — rótulo é só visual
            R.anotar("rótulo dos chumbadores")
            return 0
        desce = np.array([0.0, 0.0, 0.06 * self._tam()])
        grupos: dict = {}
        for r in res:
            if r["junta"] in m.juntas:
                cor = CORES[1] if r["razao"] <= 1.0 else CORES[4]
                grupos.setdefault(cor, ([], []))
                grupos[cor][0].append(np.asarray(m.juntas[r["junta"]], float) - desce)
                grupos[cor][1].append(CH.rotulo_vista(r))
        for cor, (pts, txt) in grupos.items():
            self._rotulos(pl, np.array(pts), txt, cor=cor)
        return sum(len(t) for _, t in grupos.values())

    def _desenhar_links(self, pl, pares, cor=None, nome="links", largura=3):
        """Links (nós presos sem barra) em traço-tracejado roxo, como no SAP2000; nós no mesmo lugar: anel no nó."""
        from interface.esboco.cores import paleta
        m = self.proj.sap
        cor = cor or paleta(self)["link"]
        segs, nulos, n_links = [], [], 0
        for a, b in pares:
            if a not in m.juntas or b not in m.juntas:
                continue
            n_links += 1
            pa, pb = m.juntas[a], m.juntas[b]
            L = float(np.linalg.norm(pb - pa))
            if L < 0.5:
                nulos.append(pa)
                continue
            n = max(3, min(40, int(L / (0.012 * self._tam())) | 1))      # nº ímpar de trechos: começa e acaba cheio
            t = np.linspace(0, 1, n + 1)
            for k in range(0, n, 2):
                segs += [pa + (pb - pa) * t[k], pa + (pb - pa) * t[k + 1]]
        if segs:
            ator = pl.add_mesh(pv.line_segments_from_points(np.array(segs)), color=cor, line_width=largura,
                               pickable=False, name=nome)
            pontas = np.array([m.juntas[x] for a, b in pares if a in m.juntas and b in m.juntas for x in (a, b)])
            ator_p = pl.add_mesh(pv.PolyData(pontas), color=cor, point_size=6 + largura, pickable=False,
                                 render_points_as_spheres=True, name=nome + "_pontas")
            for at in (ator, ator_p):          # por cima dos perfis 3D: link curto fica dentro da alma/mesa
                self._por_cima(pl, at)
        if nulos:
            pl.add_mesh(pv.PolyData(np.array(nulos)), color=cor, point_size=14 + largura, render_points_as_spheres=False,
                        style="points", pickable=False, name=nome + "_nulos")
        return n_links

    @staticmethod
    def _camada_sobre(pl):
        """Renderer da camada de cima (mesma câmera): o que vai nele aparece sempre, mesmo dentro de um perfil 3D."""
        from vtkmodules.vtkRenderingCore import vtkRenderer   # não 'import vtk' (abertura lenta)
        ov = getattr(pl, "_ofm_sobre", None)
        cam = pl.renderer.GetActiveCamera()
        if ov is None:
            ov = vtkRenderer()
            ov.SetLayer(1)
            ov.InteractiveOff()
            ov.SetPreserveDepthBuffer(False)
            rw = pl.ren_win
            rw.SetNumberOfLayers(max(2, rw.GetNumberOfLayers()))
            rw.AddRenderer(ov)
            pl._ofm_sobre = ov
        if ov.GetActiveCamera() is not cam:
            ov.SetActiveCamera(cam)
        ov.SetViewport(*pl.renderer.GetViewport())
        return ov

    def _por_cima(self, pl, ator):
        try:
            self._camada_sobre(pl).AddActor(ator)
            pl.renderer.RemoveActor(ator)
        except Exception:  # noqa: BLE001 — só visual: fica na camada normal
            pass

    @staticmethod
    def _limpar_camada_sobre(pl):
        ov = getattr(pl, "_ofm_sobre", None)
        if ov is not None:
            ov.RemoveAllViewProps()

    def _previa_apoio(self, pl, nos, r):
        """Painel de fixação aberto: o símbolo do apoio escolhido (laranja) nos nós selecionados (muda com o tipo)."""
        from interface.simbolos_apoio import COR_PREVIA, desenhar_sap as desenhar_apoios
        m = self.proj.sap
        nos = [j for j in nos if j in m.juntas]
        if not nos or not any(r):
            return 0
        s, desce = self._tam_apoio(set(nos))
        return desenhar_apoios(pl, [(r, m.juntas[j] - [0, 0, desce]) for j in nos], s, cor=COR_PREVIA,
                               nome="previa_apoio", largura=3.0)       # prévia: laranja, mais grossa

    @staticmethod
    def _setas(pl, caudas, vetores, cor, cabeca, largura=2):
        """Setas finas como no SAP2000: haste em linha + ponta cônica de tamanho fixo."""
        n = len(caudas)
        pontas = caudas + vetores
        hastes = pv.PolyData(np.vstack([caudas, pontas]), lines=np.column_stack(
            [np.full(n, 2), np.arange(n), np.arange(n) + n]).ravel())
        pl.add_mesh(hastes, color=cor, line_width=largura, pickable=False)
        u = vetores / np.linalg.norm(vetores, axis=1)[:, None]
        nuvem = pv.PolyData(pontas - u * cabeca / 2)
        nuvem["u"] = u
        cone = pv.Cone(height=cabeca, radius=cabeca * 0.35, resolution=12)
        pl.add_mesh(nuvem.glyph(orient="u", scale=False, geom=cone), color=cor, pickable=False)

    def _numeros(self, pl, pts, elem, fs, ids):
        """Números dos nós e das barras; figura da memória (_metade_fig): só os pares ou só os ímpares."""
        from nucleo.figura_metades import na_metade
        met = getattr(self, "_metade_fig", None)
        k = na_metade(ids, met)
        self._rotulos(pl, pts[k], [str(j) for j, x in zip(ids, k) if x], cor="#6a1b9a", tam=self._fonte() - 2)
        if len(fs):                                        # barra que é feixe de N tubos: "12 ×3" (19/dez)
            from interface.janela.feixe_vista import sufixo, tubos_por_barra
            fx = tubos_por_barra(self.proj.sap)
            meio = pts[elem].mean(axis=1)
            kb = na_metade(fs, met)
            self._rotulos(pl, meio[kb], [f"{f}{sufixo(fx, f)}" for f, x in zip(fs, kb) if x], cor="#1b5e20",
                          tam=self._fonte() - 2)

    def _desenhar_cargas(self, pl, nome, padroes: list[str] | None = None):
        """Setas das cargas nodais e distribuídas: de um padrão, de uma combinação (já multiplicadas pelos fatores)
        ou, com padroes, de vários padrões ao mesmo tempo, cada um com sua cor (legenda). O item escolhido na
        árvore do estudo sai em ciano e mais grosso."""
        m, tam = self.proj.sap, self._tam()
        self.perfis_nas_cargas(pl)                          # tubos/perfis esmaecidos sob as setas (23/dez)
        if padroes is not None:
            casos = [(p, 1.0) for p in padroes if p in m.padroes]
        else:
            from nucleo.conversor_sap import expandir
            try:
                casos = expandir(m, nome)
            except ValueError:
                casos = []
            casos = [(p, f) for p, f in casos if p in m.padroes]
        cor_de = (lambda p: cor_padrao(m, p))              # a cor do padrão, a mesma do quadrado da árvore (23/dez)
        pp = [f"{fmt(f * m.padroes[p].peso_proprio)} × peso próprio ({p})" for p, f in casos
              if m.padroes[p].peso_proprio]
        qmax = max([abs(q * f) for p, f in casos for c in m.padroes[p].barras for t in c.trechos for q in t[2:]]
                   + [1e-9])
        dst = self.destaque if self.destaque and self.destaque[0] in ("nodal", "dist") else None
        from interface.estudo_pm.arvore_grupos_carga import itens_do_grupo   # grupo escolhido na árvore (23/dez)
        dgr = itens_do_grupo(m, self.destaque)
        dst = dst or (("grupo",) if dgr else None)
        grupos = {}                                          # cor → (caudas, vetores, linhas, largura)
        rot_p, rot_t, rot_c = [], [], []
        fig = bool(getattr(self, "_setas_fig", False))       # figura da memória: concentradas em destaque
        conc_c, conc_v = [], []
        self._setas_fig_info = []

        def g(cor):
            return grupos.setdefault(cor, ([], [], []))
        for p, fc in casos:
            for k, c in enumerate(m.padroes[p].barras):
                b = m.barras.get(c.barra)
                if b is None:
                    continue
                cor = "#00b8d4" if dst == ("dist", p, k) or ("dist", p, k) in dgr else cor_de(p)
                caudas, vetores, linhas = g(cor)
                pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
                L = float(np.linalg.norm(pj - pi))
                u = (pj - pi) / L
                for a, bb, qa, qb in c.trechos:
                    n = max(2, int(round((bb - a) / (tam / 45))) + 1)
                    lin = []
                    for s in np.linspace(a, bb, n):
                        q = (qa + (qb - qa) * (s - a) / (bb - a)) * fc
                        comp = (0.04 + 0.06 * abs(q) / qmax) * tam
                        d = c.direcao * (np.sign(q) or 1.0)
                        ponta = pi + u * s
                        caudas.append(ponta - d * comp)
                        vetores.append(d * comp)
                        lin.append(ponta - d * comp)
                    linhas.append(np.array(lin))
                    val = fmt(qa * fc, 2) if abs(qa - qb) < 1e-9 else f"{fmt(qa * fc, 2)} a {fmt(qb * fc, 2)}"
                    rot_p.append(lin[len(lin) // 2])
                    rot_t.append(f"{val} kN/m")
                    rot_c.append(cor)
            for c in m.padroes[p].pontos:                   # concentradas na barra (antes não apareciam, 17/dez)
                b = m.barras.get(c.barra)
                if b is None or not c.P * fc:
                    continue
                caudas, vetores, _ = (conc_c, conc_v, None) if fig else g(cor_de(p))
                pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
                d = c.direcao * np.sign(c.P * fc)
                ponta = pi + (pj - pi) * min(max(c.dist / (float(np.linalg.norm(pj - pi)) or 1.0), 0.0), 1.0)
                comp = (COMP_SETA_FIG if fig else 0.12) * tam
                caudas.append(ponta - d * comp)
                vetores.append(d * comp)
                rot_p.append(ponta - d * comp)
                rot_t.append(("Q = " if fig else "") + f"{fmt(abs(c.P * fc) / 1e3 if fig else c.P * fc / 1e3, 2)} kN")
                rot_c.append(COR_SETA_FIG if fig else cor_de(p))
                if fig:
                    self._setas_fig_info.append((ponta, rot_t[-1]))
            for k, (j, F) in enumerate(m.padroes[p].nos):
                if j not in m.juntas:
                    continue
                cor = "#00b8d4" if dst == ("nodal", p, k) or ("nodal", p, k) in dgr else cor_de(p)
                caudas, vetores, _ = (conc_c, conc_v, None) if fig else g(cor)
                Fv = np.asarray(F[:3], float) * fc
                if np.linalg.norm(Fv) > 0:
                    d = Fv / np.linalg.norm(Fv)
                    comp = (COMP_SETA_FIG if fig else 0.12) * tam
                    caudas.append(m.juntas[j] - d * comp)
                    vetores.append(d * comp)
                    rot_p.append(m.juntas[j] - d * comp)
                    rot_t.append(f"Q = {fmt(np.linalg.norm(Fv) / 1e3, 2)} kN" if fig else
                                 ", ".join(f"{e} = {fmt(v / 1e3, 2)}" for e, v in zip(("Fx", "Fy", "Fz"), Fv)
                                           if abs(v) > 1e-9) + " kN")
                    rot_c.append(COR_SETA_FIG if fig else cor)
                    if fig:
                        self._setas_fig_info.append((np.asarray(m.juntas[j], float), rot_t[-1]))
                Mv = np.asarray(F[3:], float) * fc
                if np.linalg.norm(Mv) > 0:
                    rot_p.append(m.juntas[j])
                    rot_t.append(", ".join(f"{e} = {fmt(v / 1e6, 2)}" for e, v in zip(("Mx", "My", "Mz"), Mv)
                                           if abs(v) > 1e-9) + " kN·m")
                    rot_c.append(cor)
        for cor, (caudas, vetores, linhas) in grupos.items():
            if caudas:
                self._setas(pl, np.array(caudas), np.array(vetores), cor, 0.014 * tam)
            for lin in linhas:
                pl.add_mesh(pv.lines_from_points(lin), color=cor, line_width=5 if cor == "#00b8d4" else 2,
                            pickable=False)
        if conc_c:                                           # memória: vermelho forte, grossa, ponta cheia + nó
            self._setas(pl, np.array(conc_c), np.array(conc_v), COR_SETA_FIG, 0.035 * tam, largura=6)
            pl.add_mesh(pv.PolyData(np.array(conc_c) + np.array(conc_v)), color=COR_SETA_FIG, point_size=14,
                        render_points_as_spheres=True, pickable=False, name="nos_carga_fig")
        from interface.janela.valores_cargas import mostrar
        if mostrar(self) and rot_p:                          # botão "Valores das cargas" da barra de cima
            P = np.array(rot_p)
            ordem = self._espalhar(P, [len(x) for x in rot_t], 0.05 * tam)
            if dst:                                          # o rótulo do item realçado sempre aparece
                ordem = [k for k in range(len(rot_c)) if rot_c[k] == "#00b8d4"] + \
                    [k for k in ordem if rot_c[k] != "#00b8d4"]
            for cor in dict.fromkeys(rot_c[k] for k in ordem):
                ks = [k for k in ordem if rot_c[k] == cor]
                self._rotulos(pl, P[ks], [rot_t[k] for k in ks], cor="#006064" if cor == "#00b8d4" else cor)
        if padroes is not None:
            if casos:
                pl.add_legend([[p, cor_padrao(m, p)] for p, _ in casos][:14], bcolor="white", face="rectangle",
                              size=(0.18, min(0.04 * len(casos), 0.5)), loc="lower right")
            return ("Cargas — " + (", ".join(p for p, _ in casos) if casos else "nenhum padrão marcado na árvore") +
                    (f" (+ {'; '.join(pp)})" if pp else ""))
        return f"Cargas — {nome}" + (f" (+ {'; '.join(pp)})" if pp else "")
