"""Içamento com o modelo à vista (pedido de 18/dez): painel à esquerda (interface/icamento_painel.py), clique nos nós
põe/tira olhais, a vista mostra o CG, o gancho e as lingas com ângulo e comprimento; ✓ grava o esboço 3D
"Içamento" no modelo e gera o modelo de içamento (mesmo nucleo/icamento.montar do diálogo antigo); Recarregar só
grava o esboço; reabrir o painel edita o içamento gravado. A conta fica em nucleo/icamento_geo.py."""
from __future__ import annotations

import numpy as np

from nucleo import icamento as I
from nucleo import icamento_criterios as IC
from nucleo import icamento_geo as IG

COR_OLHAL = "#ff6d00"
COR_LINGA = "#2e7d32"
COR_RUIM = "#d32f2f"
COR_CG = "#8e24aa"
ARRASTO_MIN = 5


class IcamentoVistaMixin:
    """Painel do içamento, cliques, prévia e confirmação (parte de Janela)."""

    ic_aberto = False

    def ic_ativo(self) -> bool:
        area = getattr(self, "area_ic", None)
        return (self.ic_aberto and area is not None and self.pilha.currentWidget() is area and self.proj is not None
                and self.proj.sap is getattr(self, "_ic_m", None))       # outro arquivo aberto: painel velho

    # ---- abrir / fechar ----------------------------------------------------------------------------------------
    def abrir_icamento(self):
        """Abre o painel (fecha o PropertyManager/esboço/carga por clique abertos) com o içamento gravado ou, sem
        ele, os nós selecionados (ou os 4 cantos do topo) como olhais."""
        from interface.esboco.paineis import rolagem
        from interface.icamento_painel import PainelIcamento
        if self.pm_ativo:
            self.fechar_pm(redesenhar=False)
        if self.esb.ativo:
            self.esb.sair(True)
        if getattr(self, "cc_tipo", None) is not None:
            self.cc_fechar(redesenhar=False)
        self.voltar_ao_modelo()
        m = self.proj.sap
        if getattr(self, "area_ic", None) is not None:
            self.pilha.removeWidget(self.area_ic)
            self.area_ic.deleteLater()
        self.pic = PainelIcamento(list(m.padroes), set(I.padroes_peso(m)))
        self.area_ic = rolagem(self.pic)
        self.pilha.addWidget(self.area_ic)
        prm = IG.ler_parametros(m)
        self._ic_m = m
        self._ic_cache, self._ic_ini, self._ic_erro = {}, None, ""
        if prm:
            self.pic.carregar(prm)
            self.ic_olhais = list(prm["olhais"])
            self._ic_modo, self._ic_valor = "altura", prm["altura"]
        else:
            self.ic_olhais = self._nos_escolhidos() or I.olhais_sugeridos(m)
            self._ic_modo, self._ic_valor = "angulo", 60.0
        p = self.pic
        p.criterios.carregar(IC.opcoes(m))                 # pacote completo: verificações e olhais gravados
        p.criterios.mudou.connect(self._ic_criterios_mudou)
        p.criterios.referencia.connect(self._ic_referencia)
        p.ok.connect(lambda: self.ic_confirmar(gerar=True))
        p.recarregar.connect(lambda: self.ic_confirmar(gerar=False))
        p.cancelar.connect(self.ic_fechar)
        p.mudou.connect(self._ic_mudou)
        p.gancho.connect(self._ic_gancho)
        p.olhal_digitado.connect(self.ic_digitar)
        p.remover.connect(lambda ks: self.ic_definir([j for k, j in enumerate(self.ic_olhais) if k not in ks]))
        p.sugerir.connect(lambda: self.ic_definir(I.olhais_sugeridos(self.proj.sap)))
        self.ic_aberto = True
        self.pilha.setCurrentWidget(self.area_ic)
        self._docks["Estudo"].show()
        self._docks["Estudo"].raise_()
        self.log("Içamento: " + p.lb_ajuda.text())
        self._ic_mudou(alterou=False)
        return p

    def _ic_criterios_mudou(self):
        from interface.esboco.paineis import acender_recarregar
        acender_recarregar(self.pic.bt_recarregar, True)    # só o Recarregar: a vista não muda

    def _ic_referencia(self):
        from interface.icamento_criterios_ui import TOPICO
        return self.abrir_referencia(TOPICO)

    def ic_fechar(self, redesenhar: bool = True):
        if not self.ic_aberto:
            return
        self.ic_aberto, self._ic_ini = False, None
        self.pilha.setCurrentIndex(0)
        if redesenhar:
            self.desenhar()

    # ---- olhais ------------------------------------------------------------------------------------------------
    def ic_definir(self, olhais):
        self.ic_olhais = list(dict.fromkeys(int(j) for j in olhais if j in self.proj.sap.juntas))
        self._ic_mudou()

    def ic_alternar(self, j):
        if j is None:
            return
        self.ic_definir([x for x in self.ic_olhais if x != j] if j in self.ic_olhais else self.ic_olhais + [j])

    def ic_digitar(self, texto: str):
        nomes = {self.proj.sap.nome_junta(j): j for j in self.proj.sap.juntas}
        novos, faltam = [], []
        for t in texto.replace(",", ";").split(";"):
            t = t.strip()
            if t:
                (novos.append(nomes[t]) if t in nomes else faltam.append(t))
        if faltam:
            self._ic_erro = f"nó(s) {', '.join(faltam)} não existe(m)"
        self.ic_definir(self.ic_olhais + novos)

    # ---- mouse (interface/janela/mouse.py) ---------------------------------------------------------------------
    def ic_apertou(self, x, y):
        self._ic_ini = (x, y)

    def ic_soltou(self, x, y):
        """Soltou sem arrastar = clique: o nó mais perto entra/sai dos olhais (arrastar gira a vista)."""
        ini, self._ic_ini = self._ic_ini, None
        if ini is not None and max(abs(x - ini[0]), abs(y - ini[1])) < ARRASTO_MIN:
            self.ic_alternar(self.entidade_na_tela(x, y, "nos"))

    # ---- conta -------------------------------------------------------------------------------------------------
    def _ic_peso(self):
        """(W sem contingência, CG) dos padrões marcados — só muda com os padrões (o CG não depende dos olhais)."""
        pads = tuple(self.pic.padroes())
        if not pads:
            raise ValueError("marque os padrões que formam o peso içado")
        if pads not in self._ic_cache:
            self._ic_cache[pads] = I.peso_e_cg(self.proj.sap, self.ic_olhais, list(pads), "interno")
        return self._ic_cache[pads]

    def ic_previa(self) -> dict:
        """{"W", "cg", "altura", "angulo", "comprimento", "lingas", "avisos"}; ValueError com o motivo se não dá."""
        m = self.proj.sap
        if len(self.ic_olhais) < 2:
            raise ValueError("escolha ao menos 2 olhais (clique nos nós da vista)")
        W, cg = self._ic_peso()
        P = {j: np.asarray(m.juntas[j], float) for j in self.ic_olhais}
        lig = IG.ligar(P, cg, self._ic_modo, self._ic_valor)
        g = IG.gancho(P, cg, lig["altura"])
        ls = IG.lingas({m.nome_junta(j): p for j, p in P.items()}, g)
        g_salvo = IG.gancho_do_esboco(m) if IG.ler_parametros(m) else None
        av = IG.avisos(P, cg, ls, self.pic.sp_min.value(), self.pic.cb_norma.currentText(), g_salvo)
        return dict(lig, W=W * self.pic.sp_cont.value(), cg=cg, gancho=g, lingas=ls, avisos=av)

    def _ic_gancho(self, modo: str):
        self._ic_modo, self._ic_valor = modo, self.pic.valor_ligado(modo)
        self._ic_mudou()

    def _ic_mudou(self, alterou: bool = True):
        """Refaz a prévia (texto do painel, campos ligados) e a vista."""
        from interface.esboco.paineis import acender_recarregar
        m, p = self.proj.sap, self.pic
        p.mostrar_olhais([f"nó {m.nome_junta(j)} — ({', '.join(f'{v:.0f}' for v in m.juntas[j])})"
                          for j in self.ic_olhais])
        p.criterios.definir_olhais([m.nome_junta(j) for j in self.ic_olhais])
        try:
            r = self.ic_previa()
        except (ValueError, RuntimeError, NotImplementedError) as e:
            r, txt = None, f"<span style='color:{COR_RUIM}'>⚠ {e}</span>"
        if r is not None:
            p.definir_ligados(r["altura"], r["angulo"], r["comprimento"])
            lin = "".join(f"<tr><td>{x['olhal']}</td><td align=right>{x['ang_h']:.1f}°</td>"
                          f"<td align=right>{x['ang_v']:.1f}°</td><td align=right>{x['L'] / 1e3:.3f}</td></tr>"
                          for x in r["lingas"])
            txt = (f"<b>W = {r['W'] / 1e3:.2f} kN</b> — CG em X = {r['cg'][0]:.0f}, Y = {r['cg'][1]:.0f} mm<br>"
                   f"Gancho: Z = {r['gancho'][2]:.0f} mm ({r['altura'] / 1e3:.3f} m acima do olhal mais alto)"
                   "<table cellspacing=6><tr><th>Olhal</th><th>c/ horiz.</th><th>c/ vert.</th><th>L (m)</th></tr>"
                   f"{lin}</table>")
            if r["avisos"]:
                txt += f"<span style='color:{COR_RUIM}'>⚠ " + "<br>⚠ ".join(r["avisos"]) + "</span>"
        if self._ic_erro:
            txt += f"<br><span style='color:{COR_RUIM}'>⚠ {self._ic_erro}</span>"
            self._ic_erro = ""
        p.lb_previa.setText(txt)
        self._ic_res = r
        acender_recarregar(p.bt_recarregar, alterou and r is not None)
        self.desenhar()

    # ---- confirmar ---------------------------------------------------------------------------------------------
    def ic_parametros(self) -> dict:
        """Parâmetros de nucleo/icamento.montar (os mesmos do diálogo antigo, com a altura da prévia)."""
        r = self.ic_previa()
        return dict(self.pic.parametros(), olhais=list(self.ic_olhais), altura=r["altura"])

    def ic_confirmar(self, gerar: bool = True):
        """Grava o esboço 3D "Içamento" e os parâmetros no modelo (Ctrl+Z desfaz); gerar: fecha o painel e gera o
        modelo de içamento (cópia) como antes. Devolve o arquivo do modelo de içamento, True (só esboço) ou None."""
        from PySide6.QtWidgets import QMessageBox
        try:
            prm = self.ic_parametros()
            r = self.ic_previa()
        except (ValueError, RuntimeError, NotImplementedError) as e:
            QMessageBox.warning(self, "Içamento", str(e))
            return None
        m = self.proj.sap
        antes = self.modificado
        self.marco()
        IG.gravar_parametros(m, prm, self._ic_modo, self.pic.sp_min.value(),
                             [m.nome_junta(j) for j in prm["olhais"]], r["W"])
        IG.gravar_esboco(m, r["lingas"], r["cg"])
        if prm["norma"] == IC.PACOTE:                       # verificações e olhais do pacote vão com o modelo
            IC.definir_opcoes(m, self.pic.criterios.opcoes())
        self.modificado = True
        self._titulo()
        self._ic_modo, self._ic_valor = "altura", r["altura"]
        if getattr(self, "arvore", None) is not None:
            self.arvore.carregar(m)                         # o esboço "Içamento" aparece na árvore
        self.log(f"Içamento: esboço \"{IG.ESBOCO}\" gravado — {len(r['lingas'])} lingas, gancho a "
                 f"{r['altura'] / 1e3:.3f} m acima do olhal mais alto, linga mais aberta a {r['angulo']:.1f}° "
                 "(Ctrl+Z desfaz)")
        if not gerar:
            self._ic_mudou(alterou=False)
            return True
        self.ic_fechar(redesenhar=False)
        if not antes and getattr(self.proj, "arquivo", None) and self.proj.arquivo.exists():
            self.salvar()                                   # só o esboço mudou: grava o original antes de trocar
        return self._gerar_icamento(prm)

    # ---- vista -------------------------------------------------------------------------------------------------
    def ic_desenhar(self, pl):
        """Prévia do painel (olhais, CG, gancho, lingas com ângulo e comprimento) ou, nas figuras da memória
        (self._ic_fig), as lingas do esboço "Içamento" com os mesmos rótulos."""
        if self.ic_ativo():
            r = getattr(self, "_ic_res", None)
            m = self.proj.sap
            if self.ic_olhais:
                import pyvista as pv
                pl.add_mesh(pv.PolyData(np.array([m.juntas[j] for j in self.ic_olhais], float)), color=COR_OLHAL,
                            point_size=16, render_points_as_spheres=True, pickable=False)
            if r is not None:
                self._ic_lingas(pl, r["lingas"], r["cg"], r["W"], self.pic.sp_min.value())
        elif getattr(self, "_ic_fig", False):
            d = IG.do_esboco(self.proj.sap)
            if d:
                self._ic_lingas(pl, d["lingas"], d["cg"], d["W"], d["angulo_min"])

    def _ic_lingas(self, pl, ls, cg, W, ang_min):
        import pyvista as pv
        if not ls:
            return
        tam = self._tam()
        g = np.asarray(ls[0]["a"], float)
        boas = [x for x in ls if x["ang_h"] >= ang_min - 0.05]
        for grupo, cor in ((boas, COR_LINGA), ([x for x in ls if x not in boas], COR_RUIM)):
            if grupo:
                seg = np.array([[x["a"], x["b"]] for x in grupo], float).reshape(-1, 3)
                pl.add_mesh(pv.line_segments_from_points(seg), color=cor, line_width=4, pickable=False)
        zmin = min(float(np.asarray(p, float)[2]) for p in self.proj.sap.juntas.values())
        pe = np.array([cg[0], cg[1], zmin], float)
        pl.add_mesh(pv.Line(g, pe), color=COR_CG, line_width=2, pickable=False)
        pl.add_mesh(pv.PolyData(np.array([g, pe])), color=COR_CG, point_size=14, render_points_as_spheres=True,
                    pickable=False)
        pts = [(np.asarray(x["a"]) + np.asarray(x["b"])) / 2 for x in ls]
        txt = [f"{x['ang_h']:.1f}° c/ horiz. ({x['ang_v']:.1f}° c/ vert.)\nL = {x['L'] / 1e3:.3f} m" for x in ls]
        self._rotulos(pl, np.array(pts + [g + [0, 0, 0.03 * tam]]),        # um só rótulo no alto: não se sobrepõe
                      txt + [f"Gancho na vertical do CG\nCG: X = {cg[0]:.0f}, Y = {cg[1]:.0f} mm\n"
                             f"W = {W / 1e3:.2f} kN"], cor=COR_CG)
