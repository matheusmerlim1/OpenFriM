"""Tratamento de canto: botão na aba 2 Perfil → clique no nó onde os perfis se encontram → PropertyManager com o
acabamento (meia-esquadria, topo…), a folga e a ligação (rígida/rotulada); a vista mostra o resultado ao vivo."""
from __future__ import annotations

import copy

import numpy as np
import pyvista as pv

from nucleo import cantos as K
from nucleo import esboco as S


class AcoesCantoMixin:
    """Tratamento de canto dos perfis. (parte de ControleEsboco)."""

    canto_pm = False
    escolhendo_canto = False
    _canto_no = None

    def escolher_canto(self):
        """Botão Tratamento de canto: espera o clique num nó com 2 ou mais barras."""
        j = self.j
        if not j.proj:
            return False
        if self.ativo:
            self.sair(True)
        if self.canto_pm:
            self.fechar_canto()
        self.escolhendo_canto = True
        j.log("Tratamento de canto: clique no nó onde os perfis se encontram (Esc cancela).")
        return True

    def canto_clicado(self, no) -> bool:
        """Clique na vista enquanto escolhe o canto."""
        if no is None or not K.e_encontro(self.m, no):
            self.j.log("Tratamento de canto: clique num nó onde chegam duas ou mais barras (Esc cancela).")
            return False
        self.escolhendo_canto = False
        return self.abrir_canto(no)

    def abrir_canto(self, no: int) -> bool:
        j, m = self.j, self.m
        if not K.e_encontro(m, no):
            j.log(f"Nó {no}: não se encontram duas barras ali.")
            return False
        e = S.esboco_do_modelo(m)
        c = copy.deepcopy(K.do_no(e, no) or K.padrao(m, no))
        self._canto_backup = (copy.deepcopy(K.lista(e)), {f: (b.get("rel_i", ()), b.get("rel_j", ()))
                                                          for f, b in m.barras.items()})
        nomes = {f: f"Barra {m.rotulos.get('barras', {}).get(f, f)} ({m.barras[f].get('secao', '?')})"
                 for f, _ in K.barras_no(m, no)}
        nomes["_no"] = m.rotulos.get("juntas", {}).get(no, no)
        self.pcn.carregar(c, nomes)
        self.canto_pm, self._canto_no = True, no
        if j.pilha.indexOf(self.area_pcn) < 0:
            j.pilha.addWidget(self.area_pcn)
        j.pilha.setCurrentWidget(self.area_pcn)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        j.canto.mostrar("canto_perfil")
        n = len(c["ordem"])
        j.log(f"Canto no nó {nomes['_no']} ({n} barras): escolha o acabamento e a ligação; ✓ (Enter) aplica, "
              "✗ (Esc) cancela." + ("" if n == 2 else " O acabamento 3D só vale para 2 barras; a ligação vale para todas."))
        self._previa_canto()
        return True

    def _restaurar_canto(self):
        lst, rels = self._canto_backup
        S.esboco_do_modelo(self.m)["cantos"] = lst
        for f, (ri, rj) in rels.items():
            if f in self.m.barras:
                self.m.barras[f]["rel_i"], self.m.barras[f]["rel_j"] = ri, rj

    def _previa_canto(self):
        """Mostra o canto como está no PropertyManager (sem marco de desfazer: ✗ volta ao que era)."""
        if not self.canto_pm:
            return
        self._restaurar_canto()
        self._canto_backup = (copy.deepcopy(self._canto_backup[0]), self._canto_backup[1])
        K.definir(self.m, S.esboco_do_modelo(self.m), self._canto_no, **self.pcn.valores())
        self.j.desenhar()

    def aplicar_canto(self):
        if not self.canto_pm:
            return False
        j = self.j
        self._restaurar_canto()
        j.marco()
        v = self.pcn.valores()
        e = S.esboco_do_modelo(self.m)
        if v["tratamento"] == "nenhum" and v["ligacao"] == "rigida":
            K.remover(self.m, e, self._canto_no)
        else:
            K.definir(self.m, e, self._canto_no, **v)
        j.log(f"Canto no nó {self._canto_no}: {K.TRATAMENTOS[v['tratamento']]}, folga {v['folga']:g} mm, "
              f"{K.LIGACOES[v['ligacao']].lower()}.")
        self._fechar_pm_canto()
        j.editor.recarregar()
        j._modelo_mudou()
        return True

    def fechar_canto(self):
        """✗: volta ao que era."""
        if self.canto_pm:
            self._restaurar_canto()
            self._fechar_pm_canto()
            self.j.desenhar()
        self.escolhendo_canto = False

    def _fechar_pm_canto(self):
        self.canto_pm, self._canto_no = False, None
        self.j.canto.mostrar(None)
        self.j.pilha.setCurrentIndex(0)

    def desenhar_canto(self, pl):
        """Nó do canto em edição realçado (laranja)."""
        if not self.canto_pm or self._canto_no not in self.m.juntas:
            return
        P = np.asarray(self.m.juntas[self._canto_no], float)
        pl.add_mesh(pv.PolyData(P[None, :]), color="#ff8f00", point_size=16, render_points_as_spheres=True,
                    pickable=False, name="canto_no")
