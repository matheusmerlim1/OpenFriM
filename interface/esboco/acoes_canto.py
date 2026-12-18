"""Tratamento de canto como no SOLIDWORKS (Corner Treatment do Membro estrutural): o botão Canto (aba Soldagem) ou o
item "Tratamento de canto" da árvore põe uma bolinha em cada encontro de perfis; clicar na bolinha a destaca e abre um
popup junto dela (ordem de corte, meia-esquadria / topo 1 / topo 2, unir corpos, folga, ligação). A vista mostra os
perfis aparados ao vivo; ✓ grava naquele canto e as bolinhas continuam para o próximo. Esc / ✗ do canto da vista
sai."""
from __future__ import annotations

import copy

import numpy as np
import pyvista as pv

from nucleo import cantos as K
from nucleo import esboco as S

COR_BOLINHA, COR_TRATADO, COR_ATIVO = "#90a4ae", "#43a047", "#ff8f00"


class AcoesCantoMixin:
    """Tratamento de canto dos perfis. (parte de ControleEsboco)."""

    canto_pm = False              # popup aberto num canto
    escolhendo_canto = False      # ferramenta ativa: bolinhas na vista
    _canto_no = None

    # ---- ferramenta (bolinhas) ------------------------------------------------------------------------------------
    def escolher_canto(self, no: int | None = None):
        """Botão Canto / Editar da árvore: bolinhas em todos os encontros; no dado = já abre o popup nele."""
        j = self.j
        if not j.proj:
            return False
        if self.ativo:
            self.sair(True)
        if self.canto_pm:
            self._cancelar_popup()
        self.escolhendo_canto = True
        j.canto.mostrar("canto_perfil")
        n = len(K.encontros(self.m))
        j.log(f"Tratamento de canto: {n} canto(s) com bolinha — clique numa bolinha para ver e escolher a ligação "
              "(Esc sai).")
        j.desenhar()
        j.atualizar_arvore_flutuante()
        if no is not None:
            return self.canto_clicado(no)
        return True

    def clique_canto(self, x, y) -> bool:
        """Clique na vista (pixels VTK) com a ferramenta ativa: a bolinha mais perto abre o popup."""
        return self.canto_clicado(self.j.entidade_na_tela(x, y, "nos"))

    def canto_clicado(self, no) -> bool:
        """Bolinha clicada (nó): destaca e abre o popup junto dela."""
        if no is None or no not in K.encontros(self.m):
            self.j.log("Tratamento de canto: clique numa bolinha (encontro de duas ou mais barras). Esc sai.")
            return False
        if self.canto_pm:
            self._cancelar_popup()
        return self.abrir_canto(no)

    def abrir_canto(self, no: int) -> bool:
        """Abre o popup no canto do nó, com os valores gravados (ou o padrão)."""
        j, m = self.j, self.m
        if not K.e_encontro(m, no):
            j.log(f"Nó {no}: não se encontram duas barras ali.")
            return False
        self.escolhendo_canto = True
        e = S.esboco_do_modelo(m)
        c = copy.deepcopy(K.do_no(e, no) or K.padrao(m, no))
        self._canto_backup = (copy.deepcopy(K.lista(e)), {f: (b.get("rel_i", ()), b.get("rel_j", ()))
                                                          for f, b in m.barras.items()})
        nomes = {f: f"Barra {m.rotulos.get('barras', {}).get(f, f)} ({m.barras[f].get('secao', '?')})"
                 for f, _ in K.barras_no(m, no)}
        nomes["_no"] = m.rotulos.get("juntas", {}).get(no, no)
        pc = self.popup_canto()
        pc.carregar(c, nomes)
        self.canto_pm, self._canto_no = True, no
        j.canto.mostrar("canto_perfil")
        n = len(c["ordem"])
        j.log(f"Canto no nó {nomes['_no']} ({n} barras): escolha o acabamento; ✓ (Enter) grava, ✗ cancela." +
              ("" if n == 2 else " Barras em linha reta contam como um perfil que passa pelo nó (topo 1/2)."))
        self._previa_canto()
        self._posicionar_popup()
        return True

    def popup_canto(self):
        """O popup (criado na 1ª vez, filho da vista 3D)."""
        pc = getattr(self, "_popup_canto", None)
        if pc is None:
            from interface.esboco.popup_canto import PopupCanto
            pc = self._popup_canto = PopupCanto(self.j.vista)
            pc.mudou.connect(self._previa_canto)
            pc.ok.connect(self.aplicar_canto)
            pc.cancelar.connect(self.fechar_canto)
        return pc

    def _posicionar_popup(self):
        """Popup junto da bolinha (pixels VTK → Qt)."""
        if self._canto_no not in self.m.juntas:
            return
        x, y = self._tela([np.asarray(self.m.juntas[self._canto_no], float)])[0]
        v = self.j.vista
        dpr = v.devicePixelRatioF() or 1.0
        self.popup_canto().mostrar_em(x / dpr, v.height() - y / dpr)

    # ---- prévia / gravar ------------------------------------------------------------------------------------------
    def _restaurar_canto(self):
        lst, rels = self._canto_backup
        S.esboco_do_modelo(self.m)["cantos"] = lst
        for f, (ri, rj) in rels.items():
            if f in self.m.barras:
                self.m.barras[f]["rel_i"], self.m.barras[f]["rel_j"] = ri, rj

    def _previa_canto(self):
        """Mostra o canto como está no popup (sem marco de desfazer: ✗ volta ao que era)."""
        if not self.canto_pm:
            return
        self._restaurar_canto()
        self._canto_backup = (copy.deepcopy(self._canto_backup[0]), self._canto_backup[1])
        K.definir(self.m, S.esboco_do_modelo(self.m), self._canto_no, **self.popup_canto().valores())
        self.j.desenhar()

    def aplicar_canto(self):
        """✓ / Enter: grava o canto do popup (as bolinhas continuam). Sem popup aberto: sai da ferramenta."""
        if not self.canto_pm:
            return self.sair_canto()
        j = self.j
        self._restaurar_canto()
        j.marco()
        v = self.popup_canto().valores()
        e = S.esboco_do_modelo(self.m)
        no = self._canto_no
        if v["tratamento"] == "nenhum" and v["ligacao"] == "rigida" and not v["folga"]:
            K.remover(self.m, e, no)
            j.log(f"Canto no nó {no}: sem tratamento.")
        else:
            c = K.definir(self.m, e, no, **v)
            j.log(f"Canto gravado — {K.texto(self.m, c)}.")
        self._fechar_popup()
        j.editor.recarregar()
        j._modelo_mudou()
        return True

    def fechar_canto(self):
        """✗ / Esc: com popup aberto, volta o canto ao que era (bolinhas ficam); sem popup, sai da ferramenta."""
        if self.canto_pm:
            self._cancelar_popup()
            self.j.desenhar()
            return True
        return self.sair_canto()

    def sair_canto(self, gravar_aberto: bool = False):
        """Fecha a ferramenta (✓/✗ do canto da vista): grava ou descarta o popup aberto e tira as bolinhas."""
        if self.canto_pm:
            self.aplicar_canto() if gravar_aberto else self._cancelar_popup()
        self.escolhendo_canto = False
        self.j.canto.mostrar(None)
        self.j.desenhar()
        self.j.atualizar_arvore_flutuante()
        return True

    def _cancelar_popup(self):
        self._restaurar_canto()
        self._fechar_popup()

    def _fechar_popup(self):
        self.canto_pm, self._canto_no = False, None
        pc = getattr(self, "_popup_canto", None)
        if pc is not None:
            pc.hide()

    # ---- vista -----------------------------------------------------------------------------------------------------
    def desenhar_canto(self, pl):
        """Bolinhas nos encontros (verde = com tratamento, cinza = sem) e a do popup aberto em laranja."""
        if not self.escolhendo_canto:
            return
        e = S.esboco_do_modelo(self.m)
        tratados = {c["no"] for c in K.lista(e)}
        nos = [n for n in K.encontros(self.m) if n != self._canto_no]
        for nome, cor, sel in (("canto_bolas", COR_BOLINHA, [n for n in nos if n not in tratados]),
                               ("canto_bolas_ok", COR_TRATADO, [n for n in nos if n in tratados])):
            if sel:
                P = np.array([self.m.juntas[n] for n in sel], float)
                pl.add_mesh(pv.PolyData(P), color=cor, point_size=14, render_points_as_spheres=True,
                            pickable=False, name=nome)
        if self.canto_pm and self._canto_no in self.m.juntas:
            P = np.asarray(self.m.juntas[self._canto_no], float)
            pl.add_mesh(pv.PolyData(P[None, :]), color=COR_ATIVO, point_size=20, render_points_as_spheres=True,
                        pickable=False, name="canto_no")

    def bolinhas_canto(self) -> list[int]:
        """Nós com bolinha agora (para testes e para a árvore)."""
        return K.encontros(self.m) if self.escolhendo_canto else []
