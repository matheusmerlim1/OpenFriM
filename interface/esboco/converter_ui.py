"""Converter entidades como no SOLIDWORKS (23/dez: "o botão converter não funciona… clicar numa linha de outro esboço
que está em outro plano… ela tem que ser planificada no plano que eu estou analisando… se eu modificar a linha de
baixo a de cima muda também"). Editando um esboço: as linhas dos OUTROS esboços se realçam ao passar o mouse e o
clique as seleciona; Converter projeta as selecionadas no plano do esboço, presas à origem (nucleo regenerar.py).
Ordem inversa: Converter sem nada selecionado entra no modo de escolha — cada clique converte; Esc/Converter sai.
Também o "Revelar" da lista de referências (realce da linha de origem)."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from interface.esboco import pick_externo as PE
from nucleo.esboco_modelo import regenerar as RG

COR_SEL = "#1e90ff"
COR_REVELAR = "#e040fb"


class ConverterMixin:
    """Linhas de outros esboços: seleção, pré-realce, Converter com vínculo e Revelar. (parte de ControleEsboco)."""

    sel_fora: list = []          # índices (em self.linhas) das linhas de outro esboço selecionadas
    sob_fora = None              # índice sob o cursor
    convertendo = False          # Converter clicado sem seleção: cada clique converte
    revelada = None              # id da linha de origem realçada pelo "Revelar"

    def _pode_converter(self) -> bool:
        return bool(self.ativo and not self.modo3d and self.plano is not None and not self.membro)

    def clique_fora(self, x, y) -> bool:
        """Clique numa linha de outro esboço/plano: seleciona (ou converte, no modo de escolha). False se não há."""
        if not self._pode_converter() or self.ferramenta not in ("selecionar",) and not self.convertendo:
            return False
        k = PE.linha_qualquer(self, x, y, so_de_fora=True)
        if k is None:
            return False
        if self.convertendo:
            self.converter_linhas([k])
            return True
        self.sel_fora = [i for i in self.sel_fora if i != k] if k in self.sel_fora else self.sel_fora + [k]
        self.j.statusBar().showMessage(f"{len(self.sel_fora)} linha(s) de outro esboço — Converter projeta neste "
                                       "plano")
        self.j.desenhar()
        return True

    def passar_fora(self, x, y):
        """Pré-realce da linha de outro esboço sob o cursor."""
        k = PE.linha_qualquer(self, x, y, so_de_fora=True) if self._pode_converter() else None
        if k != self.sob_fora:
            self.sob_fora = k
            self.j.desenhar()
        return k

    def acao_converter(self):
        """Botão Converter: as linhas de outro esboço selecionadas viram linhas deste, projetadas e presas à origem.
        Sem seleção: modo de escolha (clique nas linhas; Esc ou Converter de novo sai)."""
        if not self._pode_converter():
            return self._aviso("Converter entidades", "abra um esboço num plano (no esboço 3D não há onde projetar)")
        fora = list(self.sel_fora) + [k for k in self.sel if not self._no_plano(self.linhas[k]["a"],
                                                                                 self.linhas[k]["b"])]
        if not fora:
            self.convertendo = not self.convertendo
            self.j.log("Converter entidades: " + ("clique nas linhas de OUTRO esboço/plano (vista 3D); cada uma é "
                                                  "projetada neste plano. Esc ou Converter de novo termina."
                                                  if self.convertendo else "terminado."))
            self.j.desenhar()
            return None
        return self.converter_linhas(fora)

    def converter_linhas(self, ks) -> list[str]:
        e_nome = self.esboco_nome
        novas = self._acao("Converter entidades", lambda: RG.converter(self.m, self.plano, list(ks), e_nome)) or []
        self.sel_fora, self.sob_fora = [], None
        if not novas:
            self.j.log("Converter entidades: nada novo (projeção vira ponto ou a linha já foi convertida).")
        self.j.desenhar()
        return novas

    def sair_convertendo(self) -> bool:
        if not (self.convertendo or self.sel_fora):
            return False
        self.convertendo, self.sel_fora, self.sob_fora = False, [], None
        self.j.desenhar()
        return True

    def revelar(self, id_origem: int | None):
        """Realça a linha de origem de uma referência (lista Referências… › Revelar)."""
        self.revelada = id_origem
        self.j.desenhar()

    def desenhar_fora(self, pl):
        """Linhas de outro esboço selecionadas (azul), sob o cursor (laranja) e a revelada (magenta)."""
        ls = self.linhas
        for ks, cor, w, nome in ((self.sel_fora, COR_SEL, 5, "conv_sel"),
                                 ([self.sob_fora] if self.sob_fora is not None else [], PE.COR_SOB, 6, "conv_sob"),
                                 ([i for i, ln in enumerate(ls) if ln["id"] == self.revelada], COR_REVELAR, 7,
                                  "conv_revelar")):
            P = [(ls[k]["a"], ls[k]["b"]) for k in ks if k < len(ls)]
            if P:
                pl.add_mesh(pv.line_segments_from_points(np.array(P, float).reshape(-1, 3)), color=cor, line_width=w,
                            pickable=False, name=nome)
