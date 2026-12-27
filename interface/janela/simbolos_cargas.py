"""Setas das cargas na vista (nodais, distribuídas e concentradas na barra; de um padrão, de uma combinação ou de
vários padrões com as cores deles) — saiu de interface/janela/simbolos.py (370 linhas) na rodada 51 de
tempo/organização, o mesmo código; SimbolosMixin herda daqui e COR_SETA_FIG/COMP_SETA_FIG continuam lá."""
from __future__ import annotations
import numpy as np
import pyvista as pv
from interface.editor import fmt
from interface.estudo import cor_padrao


COR_SETA_FIG = "#d50000"         # memória: força concentrada em vermelho forte
COMP_SETA_FIG = 0.09            # comprimento da seta ≈ 9 % do tamanho do modelo (só na memória)


class SimbolosCargasMixin:
    """Setas das cargas na vista. (parte de Janela, pela SimbolosMixin)."""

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
        from interface.janela.cargas_nodais import ciano, setas_nodais
        from interface.janela.cargas_distribuidas import setas_trecho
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
                for a, bb, qa, qb in c.trechos:                 # setas do trecho numa conta (cargas_distribuidas)
                    lin, vet = setas_trecho(pi, u, c.direcao, a, bb, qa, qb, fc, qmax, tam)
                    caudas.extend(lin)
                    vetores.extend(vet)
                    linhas.append(lin)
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
            setas_nodais(m, p, fc, ciano(dst, dgr, "nodal", p), cor_de(p), (COMP_SETA_FIG if fig else 0.12) * tam,
                         COR_SETA_FIG if fig else None, g, (conc_c, conc_v), (rot_p, rot_t, rot_c),
                         self._setas_fig_info)
        for cor, (caudas, vetores, linhas) in grupos.items():
            if caudas:
                self._setas(pl, np.array(caudas), np.array(vetores), cor, 0.014 * tam)
            if linhas:                                      # todas as linhas da cor numa malha (linhas_lote)
                from interface.janela.linhas_lote import polilinhas
                pl.add_mesh(polilinhas(linhas), color=cor, line_width=5 if cor == "#00b8d4" else 2, pickable=False)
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
