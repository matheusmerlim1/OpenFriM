"""Seleção na vista (barras, nós, painéis) e realces do PropertyManager."""
from __future__ import annotations
import numpy as np
import pyvista as pv
from interface.janela.constantes import Padrao_vazio


class SelecaoMixin:
    """Seleção na vista (barras, nós, painéis) e realces do PropertyManager. (parte de Janela)."""

    def entidade_pm(self, x, y):
        """Entidade do clique no PropertyManager (a fixação por linha ficou no painel de cargas, cc_entidade)."""
        e = self.entidade_na_tela(x, y, self.pm.alvo)
        if e is None and self.pm.modo == "area":                       # dentro de um painel fechado: o painel
            return self.painel_na_tela(x, y)
        return e

    def painel_na_tela(self, x, y):
        """Painel fechado (3 ou 4 barras, sem nó por dentro) sob o cursor → ("painel", nós) ou None."""
        from matplotlib.path import Path as _Caminho
        from nucleo.modelador import paineis_fechados
        m, ren = self.proj.sap, self.vista.renderer
        achados = []
        for c in paineis_fechados(m):
            P = []
            for j in c:
                ren.SetWorldPoint(*m.juntas[j], 1.0)
                ren.WorldToDisplay()
                P.append(ren.GetDisplayPoint()[:2])
            P = np.array(P)
            if _Caminho(P).contains_point((x, y)):
                area = 0.5 * abs(np.dot(P[:, 0], np.roll(P[:, 1], 1)) - np.dot(P[:, 1], np.roll(P[:, 0], 1)))
                achados.append((area, tuple(c)))
        return ("painel", min(achados)[1]) if achados else None

    def entidade_na_tela(self, x, y, alvo: str, tol_px: float = 12.0):
        """Nó (alvo "nos") ou barra (alvo "barras") mais perto do clique, em pixels da vista; None se longe."""
        m, ren = self.modelo_visivel(self.proj.sap), self.vista.renderer   # oculto (olho) não é clicável
        if alvo == "barras" and hasattr(self, "barra_na_tela"):
            f = self.barra_na_tela(x, y)                     # o perfil 3D (sólido) ou a linha sob o cursor (18/dez:
            if f is not None:                                # com inserção no vértice/excentricidade o sólido fica
                return f                                     # longe do eixo e o clique nele não pegava a barra)
        tela = {}
        for j, p in m.juntas.items():
            ren.SetWorldPoint(*p, 1.0)
            ren.WorldToDisplay()
            tela[j] = np.array(ren.GetDisplayPoint()[:2])
        c = np.array([x, y], float)
        melhor, dmin = None, tol_px
        if alvo == "nos":
            for j, q in tela.items():
                d = float(np.linalg.norm(q - c))
                if d < dmin:
                    melhor, dmin = j, d
            return melhor
        for f, b in m.barras.items():
            a, bb = tela[b["i"]], tela[b["j"]]
            v = bb - a
            s = float(np.clip((c - a) @ v / max(v @ v, 1e-12), 0, 1))
            d = float(np.linalg.norm(a + v * s - c))
            if d < dmin:
                melhor, dmin = f, d
        return melhor

    def _perfis_3d(self, pl, cores_g: dict, md: str = "perfil"):
        """Forma real dos perfis (mesma cor da linha/legenda: por perfil, material ou única), no ponto de inserção e
        na rotação de cada barra."""
        from nucleo import cores_modelo as CM
        from interface.perfil_ui import COR_SEL_ARESTA, COR_SEL_SOLIDO, desenhar_solido
        m = self.proj.sap
        if len(m.barras) > 3000:                                   # modelo enorme: só as linhas
            return
        sel = self.barras_realcadas()
        trocando = self.esb.barras_em_previa() | self.barras_ocultas()   # prévia do Membro / perfis ocultos
        trocando |= {f for f, b in m.barras.items() if b.get("linga")}       # linga: cabo fino, sem sólido
        sel -= trocando
        base = self._base_solidos(m)

        def fazer():
            for k, (g, cor) in enumerate(cores_g.items()):
                fs_g = [f for f in m.barras if CM.grupo_da_barra(m, f, md) == g and f not in sel and f not in trocando]
                if not fs_g:
                    continue
                desenhar_solido(pl, None, CM.rgb(cor), nome=f"perfil_{k}", pronto=self._solido(m, fs_g, base),
                                opacidade=self.OPACO_NAO_SEL if sel else 1.0)      # com seleção, o resto esmaece
            if sel:                                                # selecionados: azul claro com arestas azuis
                desenhar_solido(pl, None, COR_SEL_SOLIDO, arestas=COR_SEL_ARESTA, largura=2.0, nome="perfil_sel",
                                pronto=self._solido(m, [f for f in sel if f in m.barras], base))
        from interface.janela.plotter_lote import atores        # r49: no lote do relatório, os atores 1×
        atores(self, pl, "perfis_3d", (md, tuple(cores_g.items()), tuple(sorted(sel, key=str)),
                                       tuple(sorted(trocando, key=str)), self.OPACO_NAO_SEL), fazer)

    OPACO_CARGAS = 0.45

    def perfis_nas_cargas(self, pl):
        """Vista Cargas (23/dez: "contraventamento gerado não está mostrando os tubos"): com Estrutura: perfis ligado,
        os perfis em 3D também aparecem — esmaecidos, para as setas das cargas continuarem à vista."""
        if not self.ck_perfis.isChecked():
            return
        from nucleo import cores_modelo as CM
        from interface.perfil_ui import desenhar_solido
        m = self.proj.sap
        if len(m.barras) > 3000:
            return
        md = CM.modo(m)
        cores_g = CM.mapa(m, md, self._cores().get("barra_perfil"))
        fora = self.barras_ocultas() | {f for f, b in m.barras.items() if b.get("linga")}
        base = self._base_solidos(m)

        def fazer():
            for k, (g, cor) in enumerate(cores_g.items()):
                fs_g = [f for f in m.barras if CM.grupo_da_barra(m, f, md) == g and f not in fora]
                if fs_g:
                    desenhar_solido(pl, None, CM.rgb(cor), opacidade=self.OPACO_CARGAS, nome=f"perfil_carga_{k}",
                                    pronto=self._solido(m, fs_g, base))
        from interface.janela.plotter_lote import atores        # r49: as 21 figuras de cargas do andaime: 1×
        atores(self, pl, "perfis_cargas", (md, tuple(cores_g.items()), tuple(sorted(fora, key=str)),
                                           self.OPACO_CARGAS), fazer)

    def _solido(self, m, fs, base=None):
        """perfil_ui.solido_pronto das barras fs. Rodada 16 de tempo: nas figuras de um lote (memória, PowerPoint)
        uma vez por conjunto de barras — eram a malha, as normais e as arestas de novo a cada figura (~20 % do
        tempo da memória do andaime médio); o modelo não muda dentro do lote (plotter_lote.memo). Fora do lote,
        rodada 19: guardado pelo conteúdo do modelo (base = solidos_modelo.chave_base, calculada uma vez por
        desenho) — trocar de combinação não refaz o sólido. Sem malha: None (nada desenhado)."""
        from interface.janela import solidos_modelo as SM
        from interface.janela.plotter_lote import memo
        from interface.perfil_ui import malha_modelo, solido_pronto

        def fazer():
            return solido_pronto(malha_modelo(m, fs))
        if getattr(self, "_plotters_lote", None) is None:
            return SM.obter(self, m, fs, base, fazer)
        guardados = memo(self, "solidos_perfis", m, dict)
        chave = tuple(fs)
        if chave not in guardados:
            guardados[chave] = fazer()
        return guardados[chave]

    def _base_solidos(self, m):
        """Chave do conteúdo do modelo para os sólidos fora do lote (no lote: None, vale o plotter_lote.memo)."""
        if getattr(self, "_plotters_lote", None) is not None:
            return None
        from interface.janela.solidos_modelo import chave_base
        return chave_base(m)

    def barras_realcadas(self) -> set:
        """Barras selecionadas: a clicada na vista, a seleção do PropertyManager e o membro/seção escolhido na
        árvore."""
        if not self.proj:
            return set()
        m = self.proj.sap
        out = {self.barra_sel} if self.barra_sel in m.barras else set()
        if self.pm_ativo and self.pm.alvo != "nos":
            out |= set(self.pm.sel)
        elif self.destaque and self.destaque[0] == "secao":
            out |= {f for f, b in m.barras.items() if b["secao"] == self.destaque[1]}
        elif self.destaque and self.destaque[0] == "membro":
            from nucleo.arvore_modelo import grupos_membros
            out |= set(grupos_membros(m).get(tuple(self.destaque[1:]), []))
        elif self.destaque and self.destaque[0] == "membros":
            from nucleo.arvore_modelo import grupos_membros
            gm = grupos_membros(m)
            out |= {f for ch in self.destaque[1] for f in gm.get(tuple(ch[1:]), [])}
        return {f for f in out if f in m.barras}

    def _realce_plano(self, pl, m, cor):
        """Plano escolhido na árvore: retângulo translúcido + as linhas do esboço dele (ou a linha/arco escolhido)."""
        from nucleo import arvore_modelo as A
        from nucleo import esboco as S
        from nucleo import esboco_geo as G
        e = S.esboco_do_modelo(m)
        ch = self.destaque
        plano = next((p for p in S.planos_do_modelo(m) if p.nome == ch[1]), None)
        if ch[0] == "linha":
            ls = [ln for ln in e["linhas"] if ln["id"] == ch[2]]
            arcs = []
        elif ch[0] == "arco":
            ls, arcs = [], [o for o in e["arcos"] if o["id"] == ch[2]]
        elif plano is None:                                       # esboço 3D
            ls, arcs = [e["linhas"][k] for k in A.linhas_3d(m)], []
        else:
            ents = A.entidades_do_plano(m, plano)
            ls, arcs = [e["linhas"][k] for k in ents["linhas"]], [e["arcos"][k] for k in ents["arcos"]]
        if plano is not None:
            P = [plano.para_2d(q) for q in list(m.juntas.values()) + S.pontos_do_esboco(m)] or [np.zeros(2)]
            P = np.array(P)
            lo, hi = P.min(axis=0), P.max(axis=0)
            f = max(0.1 * float((hi - lo).max()), 500.0)
            cs = [plano.para_3d(c) for c in ((lo[0] - f, lo[1] - f), (hi[0] + f, lo[1] - f), (hi[0] + f, hi[1] + f),
                                              (lo[0] - f, hi[1] + f))]
            ret = pv.PolyData(np.array(cs), faces=[4, 0, 1, 2, 3])
            pl.add_mesh(ret, color="#4fc3f7", opacity=0.15, pickable=False)
            pl.add_mesh(ret.extract_feature_edges(boundary_edges=True, feature_edges=False, manifold_edges=False),
                        color="#0288d1", line_width=2, pickable=False)
        segs = [(ln["a"], ln["b"]) for ln in ls]
        for o in arcs:
            Q = G.pontos_arco(o, 4.0)
            segs += [(Q[i], Q[i + 1]) for i in range(len(Q) - 1)]
        if segs:
            pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=cor, line_width=6,
                        pickable=False)

    def so_tela(self, pl) -> bool:
        """pl é o plotter de uma figura (relatório, PowerPoint, "Adicionar figura": plotter próprio com _tema_render):
        realces que são só da tela (seleção, prévia, item escolhido) não vão para ela (r44)."""
        return pl is not getattr(self, "vista", None) and getattr(self, "_tema_render", None) is not None

    def _realces(self, pl):
        """Seleção do PropertyManager (laranja) e item escolhido na árvore (ciano) — só na tela; o içamento (conteúdo
        do modelo) vai também para as figuras."""
        if not self.proj:
            return
        m = self.proj.sap
        self.cc_desenhar(pl)                                    # painel de cargas e Conferir entradas (17/dez)
        from interface.janela.casca_vista import desenhar as _ver_malha
        _ver_malha(self, pl)                                    # Ver malha (27/dez; só na tela)
        self.ic_desenhar(pl)                                    # Içamento: olhais, CG, gancho e lingas (18/dez)
        if self.so_tela(pl):
            return
        nos, barras, cor = [], [], "#ff6d00"
        if self.pm_ativo:
            if self.pm.modo == "area":                         # barras do contorno + prévia das áreas fechadas
                barras.extend(e for e in self.pm.sel if not isinstance(e, tuple))
                cs, _ = self.pm.contornos_area()
                for c in cs:
                    P = np.array([m.juntas[j] for j in c])
                    pl.add_mesh(pv.PolyData(P, faces=[len(c)] + list(range(len(c)))), color="#ffb74d",
                                opacity=0.55, pickable=False)
                for e in self.pm.sel:
                    if isinstance(e, tuple) and e[0] == "painel":
                        barras.extend(f for f, b in m.barras.items() if b["i"] in e[1] and b["j"] in e[1])
            elif self.pm.modo == "link":                         # nós (soltos também) + prévia dos links em verde
                self._pontos_fixacao(pl)
                nos.extend(self.pm.sel)
                self._desenhar_links(pl, self.pm.pares_link(), cor="#43a047", nome="previa_link", largura=5)
            else:
                (nos if self.pm.alvo == "nos" else barras).extend(self.pm.sel)
                if self.pm.modo == "girar":                      # prévia do perfil girado (19/dez)
                    self.pm.desenhar_previa_girar(pl)
        elif self.destaque:
            cor = "#00b8d4"
            if self.destaque[0] == "secao":
                barras = [f for f, b in m.barras.items() if b["secao"] == self.destaque[1]]
            elif self.destaque[0] == "membro":
                from nucleo.arvore_modelo import grupos_membros
                barras = grupos_membros(m).get(tuple(self.destaque[1:]), [])
            elif self.destaque[0] == "membros":
                barras = sorted(self.barras_realcadas())
            elif self.destaque[0] in ("plano", "linha", "arco") and not self.esb.ativo:
                self._realce_plano(pl, m, cor)
            elif self.destaque[0] == "fixacao":
                nos = [self.destaque[1]]
            elif self.destaque[0] == "link" and self.destaque[1] in m.links:
                lk = m.links[self.destaque[1]]
                nos = [lk["i"], lk["j"]]
                self._desenhar_links(pl, [(lk["i"], lk["j"])], cor=cor, nome="link_destaque", largura=6)
            elif self.destaque[0] == "grupo_links":
                self._desenhar_links(pl, [(lk["i"], lk["j"]) for lk in m.links.values()], cor=cor,
                                     nome="link_destaque", largura=6)
            elif self.destaque[0] == "nodal" and self.cb_vista.currentText().startswith("Cargas"):
                p, k = self.destaque[1:]
                if k < len(m.padroes.get(p, Padrao_vazio).nos):
                    nos = [m.padroes[p].nos[k][0]]
            elif self.destaque[0] == "dist" and self.cb_vista.currentText().startswith("Cargas"):
                p, k = self.destaque[1:]
                if k < len(m.padroes.get(p, Padrao_vazio).barras):
                    barras = [m.padroes[p].barras[k].barra]
        barras = [f for f in barras if f in m.barras]
        nos = [j for j in nos if j in m.juntas]
        if barras:
            pts = np.array([[m.juntas[m.barras[f][k]] for k in ("i", "j")] for f in barras]).reshape(-1, 3)
            el = np.arange(len(pts)).reshape(-1, 2)
            pl.add_mesh(self._linhas(pts, el), color=cor, line_width=8, pickable=False)
        if nos:
            pl.add_mesh(pv.PolyData(np.array([m.juntas[j] for j in nos])), color=cor, point_size=16,
                        render_points_as_spheres=True, pickable=False)
        if self.pm_ativo:
            qtd = (f"{len(self.pm.contornos_area()[0])} área(s) fechada(s)" if self.pm.modo == "area" else
                   f"{len(self.pm.sel)} {'nó(s)' if self.pm.alvo == 'nos' else 'barra(s)'}")
            pl.add_text(f"{self.pm.lb_titulo.text()}: {qtd} selecionado(s) — clique na vista para "
                        "pôr/tirar; Enter = OK, Esc = cancelar", position="lower_left",
                        font_size=max(8, self._fonte() - 5),
                        color="#e65100")
