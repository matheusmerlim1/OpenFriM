"""Abraçadeiras do andaime pela EN 12811-1:2003 (parte de Janela): diálogo, verificação em segundo plano e, na vista,
o fator (razão Ed/Rd, de 0 a 1) em cada conexão — todas, só a de maior fator, ou a do ponto clicado — e tabela. O pior
caso fica só marcado, com rótulo curto arrastável; o detalhe vai para o log, a tabela e a dica do marcador."""
from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import QDialog, QMessageBox

from interface.janela.abrac_editar import AbracEditarMixin
from interface.janela.abracadeiras_vista import COR_MAIOR, COR_PONTO, AbracadeirasVistaMixin, rotulo_no, rotulo_tubo
from nucleo import abracadeiras as AB

MODOS_ABRAC = {"todas": "Todas as abraçadeiras com o fator", "maior": "Só a de maior fator",
               "ponto": "Escolher um ponto (clique na conexão)", "nenhum": "Ocultar as abraçadeiras"}


def menu_abracadeiras(j, c) -> list:
    """Seta do Analisar abraçadeiras: o que mostrar e, no fim, o modo Verificar abraçadeiras (o botão ao lado, no
    grupo Verificar da aba 3: mostrar todas, remover e adicionar — uma ferramenta só, 17/dez)."""
    return ([c("abrac_" + k, t, lambda k=k: j.mostrar_abracadeiras(k), f"Abraçadeiras: {t.lower()}",
               demo="abracadeira")
             for k, t in MODOS_ABRAC.items()]
            + [c("abrac_verificar", "Verificar abraçadeiras (remover / adicionar)…", lambda: j.verificar_abracadeiras(),
                 "Todas as abraçadeiras do modelo: clique na bolinha remove; em dois tubos adiciona")])


class AbracadeirasMixin(AbracadeirasVistaMixin, AbracEditarMixin):
    """Botão Analisar abraçadeiras da aba 3 Treliça e pau de carga (seta: o que mostrar) e o modo Verificar
    abraçadeiras."""

    def abracadeiras(self, escolher=None):
        """escolher(diálogo) → bool: testes (sem exec)."""
        from interface.abracadeiras_ui import DialogoAbracadeiras
        if not self._pode_rodar():
            return None
        lst = AB.abracadeiras(self.proj.sap)
        if not lst:
            QMessageBox.information(self, "Abraçadeiras", "O modelo não tem Andaime nem Contraventamento com tubos "
                                                          "cruzados (abraçadeiras).")
            return None
        modo = getattr(self, "abrac_modo", "todas")
        d = DialogoAbracadeiras(self, list(self.proj.combos), len(lst), "todas" if modo == "nenhum" else modo)
        ok = escolher(d) if escolher is not None else d.exec() == QDialog.Accepted
        if not ok:
            return None
        prm = d.parametros()
        if not prm["combos"]:
            self.log("Abraçadeiras: marque ao menos uma combinação.")
            return None
        self.abrac_modo, self.abrac_sel = prm["mostrar"], None
        self.log(f"Abraçadeiras ({AB.NORMA}, classe {prm['classe']}): {len(lst)} abraçadeira(s) em "
                 f"{len(prm['combos'])} combinação(ões)…")
        from nucleo.en12811_combos import verificar_abracadeiras     # combinações EN: 2ª ordem (10.3.1)
        self._em_segundo_plano(verificar_abracadeiras, self._abracadeiras_ok, self.proj, prm["combos"], prm["classe"],
                               prm["gama_f"], prm["gama_m"], self.cb_motor.currentData())
        return prm

    def _abracadeiras_ok(self, res: dict):
        self.abrac_res = res
        self.log(AB.resumo(res))
        for a in res.get("avisos_en", []):
            self.log(a)
        pior, forca = AB.mais_carregada(res)
        self.log("Abraçadeira mais carregada: " + AB.texto_abracadeira(pior))
        for lin in self.rotulo_abracadeira(pior["no"], True).splitlines():   # o detalhe que saiu da vista (16/dez)
            self.log("  " + lin)
        if forca is not pior:
            self.log("Maior força numa abraçadeira: " + AB.texto_abracadeira(forca))
        avisos = {x["aviso"] for x in res["abracadeiras"] if x["aviso"]}
        for a in sorted(avisos):
            self.log("Abraçadeiras: " + a)
        te = res.get("tubos_en")
        if te:
            from nucleo import tubos_en12811 as TE
            self.log(TE.resumo(te))
            self.log("Tubo mais carregado (equação (9)): " + TE.texto_tubo(TE.mais_carregado(te)))
        self._dica_modo()
        self.desenhar()
        self._mostrar_tabelas_extra([AB.tabela(res, self.proj.sap.nome_junta)] +
                                    ([TE.tabela(te, self.proj.sap.nome_barra)] if te else []))

    def mostrar_abracadeiras(self, modo: str, escolher=None):
        """Seta do botão: todas / só a maior / escolher um ponto / ocultar. Sem verificação ainda: verifica antes."""
        self.abrac_modo, self.abrac_sel = modo, None
        if modo != "nenhum" and not getattr(self, "abrac_res", None):
            return self.abracadeiras(escolher)
        self._dica_modo()
        self.desenhar()
        return modo

    def _dica_modo(self):
        if getattr(self, "abrac_modo", "todas") == "ponto":
            self.log("Abraçadeiras: clique numa conexão (bolinha) para ver o fator e as forças dela.")

    def _da_conexao(self, n) -> list[dict]:
        return [x for x in self.abrac_res["abracadeiras"] if x["no"] == n]

    def clique_abracadeira(self, x, y, tol_px: float = 15.0) -> bool:
        """Modo "escolher um ponto": a conexão mais perto do clique (em pixels) fica marcada com o fator e as forças."""
        res = getattr(self, "abrac_res", None)
        if getattr(self, "abrac_modo", None) != "ponto" or not res:
            return False
        m, ren = self.proj.sap, self.vista.renderer
        melhor, dmin = None, tol_px
        for n in {a["no"] for a in res["abracadeiras"] if a["no"] in m.juntas}:
            ren.SetWorldPoint(*m.juntas[n], 1.0)
            ren.WorldToDisplay()
            d = float(np.linalg.norm(np.array(ren.GetDisplayPoint()[:2]) - (x, y)))
            if d < dmin:
                melhor, dmin = n, d
        if melhor is None:
            return False
        return self.escolher_abracadeira(melhor)

    def escolher_abracadeira(self, n) -> bool:
        lst = self._da_conexao(n)
        if not lst:
            return False
        self.abrac_sel = n
        for a in sorted(lst, key=lambda a: -a["razao"]):
            self.log("Abraçadeira: " + AB.texto_abracadeira(a))
        self.desenhar()
        return True

    def desenhar_abracadeiras(self, pl, ativo=True):
        """Bolinha em cada conexão na cor da faixa da pior razão dela; o valor ao lado conforme o modo. O pior caso
        (ou a conexão clicada) ganha só o marcador e um rótulo curto fora do modelo, arrastável (16/dez). Nas figuras
        de um lote os atores são feitos 1× e reaproveitados (r36, plotter_lote.atores)."""
        from interface.janela import plotter_lote as PL
        self._limpar_marcas_abrac(pl)
        PL.atores(self, pl, "abrac", self._chave_abrac(ativo), lambda: self._desenhar_abracadeiras(pl, ativo))

    def _chave_abrac(self, ativo) -> tuple:
        """O que muda o desenho das abraçadeiras numa figura: resultado, modo, conexão escolhida, fonte e, para o
        lugar dos rótulos (posto pela vista da tela, _lugar_fora), a câmera, o tamanho e os arrastes da vista."""
        res = getattr(self, "abrac_res", None)
        v = self.vista
        return (res, id(res), self.proj.sap, bool(ativo), getattr(self, "abrac_modo", "todas"),
                getattr(self, "abrac_sel", None), self._fonte_abrac(), self.cb_vista.currentText(),
                tuple(map(tuple, v.camera_position)), tuple(v.renderer.GetSize()),
                repr(sorted(getattr(self, "_rot_desloc", {}).items(), key=repr)))

    def _desenhar_abracadeiras(self, pl, ativo):
        import pyvista as pv
        from interface.janela.constantes import faixa_aisc
        modo = getattr(self, "abrac_modo", "todas")
        if not ativo or modo == "nenhum":
            return
        m = self.proj.sap
        pior: dict = {}
        for x in self.abrac_res["abracadeiras"]:
            if x["no"] in m.juntas and x["razao"] > pior.get(x["no"], -1.0):
                pior[x["no"]] = x["razao"]
        if not pior:
            return
        maior, _ = AB.mais_carregada(self.abrac_res)
        ocupados: list = []
        if modo in ("todas", "maior"):
            self._desenhar_tubo_en(pl, ocupados)
        nos = [maior["no"]] if modo == "maior" and maior["no"] in pior else sorted(pior)
        pts = np.array([m.juntas[n] for n in nos], float)
        cores = [faixa_aisc(pior[n]) for n in nos]
        for c in dict.fromkeys(cores):
            sel = [k for k, cc in enumerate(cores) if cc == c]
            pl.add_mesh(pv.PolyData(pts[sel]), color=c, point_size=16, render_points_as_spheres=True,
                        pickable=False, name=f"abrac_{c}")
        if modo == "todas":
            pl.add_point_labels(pts, [f"{pior[n]:.2f}" for n in nos], font_size=11, point_size=1, shape_opacity=0.6,
                                always_visible=True, name="abrac_rot")
        alvo = maior["no"] if modo in ("todas", "maior") else getattr(self, "abrac_sel", None)
        if alvo not in m.juntas or alvo not in pior:
            return
        c = np.asarray(m.juntas[alvo], float)
        r = max(80.0, 0.02 * float(np.ptp(np.asarray(list(m.juntas.values()), float), axis=0).max()))
        cor = "#d50000" if modo != "ponto" else "#1565c0"
        pl.add_mesh(pv.Sphere(radius=r, center=c), color=cor, style="wireframe", line_width=2, pickable=False,
                    name="abrac_maior")
        self._rotulo_arrastavel(pl, "abrac_maior_rot", ("abrac", alvo), c, rotulo_no(m.nome_junta(alvo), pior[alvo]),
                                COR_MAIOR if modo != "ponto" else COR_PONTO,
                                self.rotulo_abracadeira(alvo, modo != "ponto"), ocupados)

    def rotulo_abracadeira(self, n, maior: bool = False) -> str:
        """Texto DETALHADO da conexão n (log e dica do marcador): fator de cada abraçadeira dela (a pior primeiro)
        com as forças de cálculo."""
        lst = sorted(self._da_conexao(n), key=lambda a: -a["razao"])
        linhas = [("MAIOR FATOR — " if maior else "")
                  + f"nó {self.proj.sap.nome_junta(n)}: fator {lst[0]['razao']:.2f}"]
        for a in lst:
            ed = a["Ed"]
            linhas.append(f"{AB.TIPOS[a['tipo']]} ({a['papel2']}): {a['razao']:.2f} — Fs1 {ed['Fs1']:.1f} · "
                          f"Fs2 {ed['Fs2']:.1f} · Fp {ed['Fp']:.1f} kN ({a['combo']}, governa {a['governa']})")
        return "\n".join(linhas)

    def _desenhar_tubo_en(self, pl, ocupados: list):
        """O tubo de maior razão pela equação (9) da EN 12811-1: barra grossa na cor da faixa e rótulo curto."""
        import pyvista as pv
        from interface.janela.constantes import faixa_aisc
        from nucleo import tubos_en12811 as TE
        x = TE.mais_carregado(self.abrac_res.get("tubos_en"))
        m = self.proj.sap
        if x is None or x["barra"] not in m.barras:
            return
        a, b = (np.asarray(m.juntas[m.barras[x["barra"]][k]], float) for k in ("i", "j"))
        pl.add_mesh(pv.Line(a, b), color=faixa_aisc(x["razao"]), line_width=7, pickable=False, name="abrac_tubo_en")
        self._rotulo_arrastavel(pl, "abrac_tubo_en_rot", ("tubo_en", x["barra"]), (a + b) / 2,
                                rotulo_tubo(m.nome_barra(x["barra"]), x["razao"]), "#4e342e",
                                "Tubo mais carregado (equação (9)): " + TE.texto_tubo(x), ocupados)
