"""Plano de referência (SOLIDWORKS: Plane): PropertyManager à esquerda com as referências, prévia do plano novo na
vista, clique em plano/nó/linha (vista ou árvore) vira referência; e excluir plano (árvore, Del)."""
from __future__ import annotations

import numpy as np
import pyvista as pv
from PySide6.QtWidgets import QMessageBox

from interface.esboco import pick_externo as PE
from interface.esboco.painel_plano import CORES
from nucleo import arvore_modelo as A
from nucleo import esboco as S
from nucleo.esboco_modelo import plano_ref as PR


class PlanoPMMixin:
    """Criar plano por referências e excluir plano. (parte de ControleEsboco)."""

    criando_plano = False
    previa_planos: list = []
    ref_sob_pm = None            # nó/ponto/linha sob o cursor (pré-realce)

    # ---- abrir / fechar ------------------------------------------------------------------------------------------
    def abrir_plano_pm(self, ref: dict | None = None):
        """Botão Plano: abre o PropertyManager. A 1ª referência já vem do plano destacado na árvore (ou do plano do
        esboço aberto), como no SW quando o plano está selecionado antes de clicar em Plane."""
        j = self.j
        if not j.proj:
            j.novo()
        if self.escolhendo:
            self.cancelar_escolha()
        if self.membro:
            self.fechar_membro()
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        if ref is None:
            dest = getattr(j, "destaque", None)
            if isinstance(dest, tuple) and len(dest) >= 2 and dest[0] == "plano" and dest[1] != S.ESBOCO_3D:
                ref = {"tipo": "plano", "nome": dest[1]}
            elif self.ativo and self.plano is not None and not self.modo3d:
                ref = {"tipo": "plano", "nome": self.plano.nome}
        self.criando_plano, self.previa_planos = True, []
        self._volta_pilha = j.pilha.currentWidget()
        self.pmp.zerar()
        if j.pilha.indexOf(self.area_pmp) < 0:
            j.pilha.addWidget(self.area_pmp)
        j.pilha.setCurrentWidget(self.area_pmp)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        self._canto_antes = j.canto.modo
        j.canto.mostrar("plano_pm")
        if ref is not None:
            self.pmp.receber(ref, PR.texto_ref(self.m, ref))
        else:
            self.atualizar_plano_pm()
        j.log("Plano: escolha as referências (plano, nó/ponto ou linha) na vista ou na árvore; ✓ cria o plano.")
        return self.pmp

    def fechar_plano_pm(self, redesenhar: bool = True):
        if not self.criando_plano:
            return
        j = self.j
        self.criando_plano, self.previa_planos, self.plano_sob, self.ref_sob_pm = False, [], None, None
        volta = getattr(self, "_volta_pilha", None)
        j.pilha.setCurrentWidget(volta if volta is not None and j.pilha.indexOf(volta) >= 0 else j.pilha.widget(0))
        j.canto.mostrar(getattr(self, "_canto_antes", None) if self.ativo else None)
        if redesenhar:
            j.desenhar()

    def aplicar_plano_pm(self):
        """✓: grava o(s) plano(s) da prévia no modelo (entra na árvore)."""
        if not self.criando_plano:
            return []
        self.atualizar_plano_pm(desenhar=False)
        novos = list(self.previa_planos)
        if not novos:
            QMessageBox.information(self.j, "Plano", self.pmp.lb_msg.text())
            return []
        self.marco()
        S.esboco_do_modelo(self.m)["planos"].extend(novos)
        self.j.modificado = True
        self.j._titulo()
        self.fechar_plano_pm(redesenhar=False)
        if self.ativo:
            self._recarregar_planos(self.plano.nome if self.plano else None)
        self.j.arvore.carregar(self.m)
        self.j.log("Plano criado: " + ", ".join(p.nome for p in novos))
        self.j.desenhar()
        return novos

    # ---- referências ---------------------------------------------------------------------------------------------
    def referencia_plano_pm(self, ref: dict):
        self.pmp.receber(ref, PR.texto_ref(self.m, ref))

    def ref_na_tela(self, x, y, so_entidade: bool = False) -> dict | None:
        """O que está sob o clique: nó do modelo > ponto de esboço (ponta de linha/arco, ponto — de qualquer esboço,
        23/dez: "fala que pode clicar no nó mas não estou conseguindo") > linha > plano (cobre a tela, por último)."""
        jn = self.j.entidade_na_tela(x, y, "nos")
        if jn is not None:
            return {"tipo": "no", "id": jn}
        pts = PE.pontos_esboco(S.esboco_do_modelo(self.m))
        if pts:
            d = np.linalg.norm(self._tela([q for q, _ in pts]) - np.array([x, y], float), axis=1)
            k = int(np.argmin(d))
            if d[k] < PE.TOL_PX:
                return {"tipo": "ponto", "ref": pts[k][1], "p": tuple(float(v) for v in pts[k][0])}
        k = PE.linha_qualquer(self, x, y)
        if k is not None:
            return {"tipo": "linha", "id": self.linhas[k]["id"]}
        if so_entidade:
            return None
        nome = self.plano_na_tela(x, y)
        return {"tipo": "plano", "nome": nome} if nome else None

    def passar_plano_pm(self, x, y) -> dict | None:
        """Mouse parado sobre nó/ponto/linha com o PropertyManager Plano aberto: pré-realce (como o SW)."""
        ref = self.ref_na_tela(x, y, so_entidade=True)
        if ref != getattr(self, "ref_sob_pm", None):
            self.ref_sob_pm = ref
            self.j.desenhar()
        return ref

    def clique_plano_pm(self, x, y):
        ref = self.ref_na_tela(x, y)
        if ref is not None:
            self.referencia_plano_pm(ref)
        return ref

    def atualizar_plano_pm(self, desenhar: bool = True):
        """Prévia do plano com as referências do painel. Os planos já criados pelo Recarregar deste painel saem do
        modelo enquanto resolve: a prévia fica com o mesmo nome (é o mesmo plano, refeito)."""
        nome = self.pmp.e_nome.text().strip() or None
        ps = S.esboco_do_modelo(self.m)["planos"]
        feitos, todos = set(self.planos_recarregados()), list(ps)
        ps[:] = [p for p in todos if p.nome not in feitos]
        try:
            self.previa_planos, msg = PR.resolver(self.m, self.pmp.itens(), self.pmp.ck_normal.isChecked(), nome)
        finally:
            ps[:] = todos
        self.pmp.mensagem(msg, bool(self.previa_planos))
        if desenhar:
            self.j.desenhar()

    def desenhar_plano_pm(self, pl):
        """Planos existentes (as referências nas cores do SW), nós/linhas escolhidos e a prévia: plano cinza
        translúcido com contorno azul, 8 alças e a seta da normal."""
        cores = CORES
        fs = max(8, self.j._fonte() - 3)
        feitos = set(self.planos_recarregados())                 # refeitos pelo Recarregar: a prévia mostra
        for p in self._planos():
            if p.nome in feitos:
                continue
            C4 = A.retangulo_plano(self.m, p)
            k = next((i for i, x in enumerate(self.pmp.refs) if x.ref and x.ref.get("nome") == p.nome), None)
            sob = p.nome == self.plano_sob
            cor = cores[k] if k is not None else ("#1e90ff" if sob else "#c5d9ec")
            segs = np.array([(C4[i], C4[(i + 1) % 4]) for i in range(4)]).reshape(-1, 3)
            pl.add_mesh(pv.line_segments_from_points(segs), color=cor, line_width=3 if (k is not None or sob) else 1.2,
                        pickable=False)
            if k is not None or sob:
                pl.add_point_labels(np.array([C4[3] + (C4[2] - C4[3]) * 0.06 + (C4[0] - C4[3]) * 0.06]), [p.nome],
                                    font_size=fs, text_color=cor, shape_opacity=0.0, show_points=False,
                                    always_visible=True, pickable=False, bold=True)
        for k, c in enumerate(self.pmp.refs):
            if not c.ref or c.ref["tipo"] == "plano":
                continue
            try:
                g = PR._geo(self.m, c.ref)
            except ValueError:
                continue
            if c.ref["tipo"] == "linha":
                pl.add_mesh(pv.Line(*g), color=cores[k], line_width=6, pickable=False)
            else:
                pl.add_mesh(pv.PolyData(np.array([g])), color=cores[k], point_size=16, render_points_as_spheres=True,
                            pickable=False)
        PE.desenhar_sob(self, pl, getattr(self, "ref_sob_pm", None))
        for p in self.previa_planos:
            C4 = A.retangulo_plano(self.m, p)
            pl.add_mesh(pv.PolyData(C4, faces=[4, 0, 1, 2, 3]), color="#9e9e9e", opacity=0.45, lighting=False,
                        pickable=False)
            segs = np.array([(C4[i], C4[(i + 1) % 4]) for i in range(4)]).reshape(-1, 3)
            pl.add_mesh(pv.line_segments_from_points(segs), color="#1e90ff", line_width=3, pickable=False)
            alcas = np.vstack([C4, (C4 + np.roll(C4, -1, axis=0)) / 2])
            pl.add_mesh(pv.PolyData(alcas), color="#1e90ff", point_size=10, render_points_as_spheres=True,
                        pickable=False)
            meia = float(np.linalg.norm(C4[1] - C4[0])) / 2
            c = C4.mean(axis=0)
            pl.add_mesh(pv.Arrow(start=c, direction=p.normal, scale=0.18 * meia), color=self._pal()["plano_texto"], pickable=False)    # normal
            pl.add_point_labels(np.array([C4[3] + (C4[2] - C4[3]) * 0.06 + (C4[0] - C4[3]) * 0.06]), [p.nome],
                                font_size=fs, text_color=self._pal()["plano_texto"], shape_opacity=0.0, show_points=False,
                                always_visible=True, pickable=False, bold=True)

    # ---- excluir -------------------------------------------------------------------------------------------------
    def excluir_plano(self, nome: str, com_entidades: bool | None = None):
        """Árvore › Excluir (ou Del): os 3 planos da origem não saem; se o plano tem esboço só dele, pergunta se apaga
        junto (Sim), se mantém como esboço 3D (Não) ou cancela. Ctrl+Z desfaz."""
        if nome in PR.BASES or nome == S.ESBOCO_3D:
            QMessageBox.information(self.j, "Excluir plano", "Os planos XY, XZ e YZ da origem não podem ser excluídos.")
            return None
        orf = PR.entidades_orfas(self.m, nome)
        n = sum(len(v) for v in orf.values())
        if com_entidades is None:
            if n:
                r = QMessageBox.question(self.j, "Excluir plano",
                                         f"O plano {nome} tem {A.resumo(orf)} de esboço que só existe(m) nele.\n\n"
                                         "Sim: excluir junto.  Não: manter como esboço 3D.",
                                         QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
                if r == QMessageBox.Cancel:
                    return None
                com_entidades = r == QMessageBox.Yes
            else:
                if QMessageBox.question(self.j, "Excluir plano", f"Excluir o plano {nome}?") != QMessageBox.Yes:
                    return None
                com_entidades = True
        self.marco()
        try:
            r = PR.excluir_plano(self.m, nome, com_entidades)
        except ValueError as e:
            self.historico.pop()
            QMessageBox.warning(self.j, "Excluir plano", str(e))
            return None
        self.j.destaque = None
        self.j.modificado = True
        self.j._titulo()
        if self.ativo:
            atual = self.plano.nome if self.plano is not None and self.plano.nome != nome else None
            self._recarregar_planos(atual)
            self._lista()
        self.j.arvore.carregar(self.m)
        self.j.log(f"Plano {nome} excluído" + (f" (com {A.resumo(r)})" if com_entidades and any(r.values()) else ""))
        self.j.desenhar()
        return r
