"""Chapa (Ressalto extrudado do SOLIDWORKS): abre o PropertyManager num esboço com contorno fechado, mostra a prévia
do sólido e, no ✓, grava a definição e refaz as áreas de casca da análise."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo.esboco_modelo import esbocos as ES

COR_CHAPA = "#9fb4c7"
COR_PREVIA_CHAPA = "#f39c12"


class AcoesChapaMixin:
    """PropertyManager Chapa e desenho das chapas na vista. (parte de ControleEsboco)."""

    chapa_pm = False
    _chapa_def: dict | None = None

    def _esboco_para_chapa(self) -> str | None:
        """Esboço da chapa: o aberto, o marcado na árvore ou o último com contorno fechado."""
        if self.ativo and self.esboco_nome:
            return self.esboco_nome
        dest = getattr(self.j, "destaque", None)
        if isinstance(dest, tuple) and len(dest) >= 2 and dest[0] == "esboco":
            return dest[1]
        e = S.esboco_do_modelo(self.m)
        for nome in reversed(ES.nomes(e)):
            if CH.regioes_da(self.m, {"esboco": nome}, todas=True)[1]:
                return nome
        return None

    def abrir_chapa(self, esboco: str | None = None, editar: str | None = None) -> bool:
        j = self.j
        if not j.proj:
            j.novo()
        e = S.esboco_do_modelo(self.m)
        if editar is not None:
            c = dict(next(x for x in CH.lista(e) if x["nome"] == editar))
            titulo = f"Chapa — editar {editar}"
        else:
            esboco = esboco or self._esboco_para_chapa()
            if esboco is None:
                j.log("Chapa: desenhe um contorno fechado num esboço primeiro (ou marque o esboço na árvore).")
                return False
            ant = CH.lista(e)[-1] if CH.lista(e) else {}
            from nucleo.edicao.secoes import material_padrao
            c = {"nome": None, "esboco": esboco, "regioes": None, "espessura": ant.get("espessura", 9.5),
                 "direcao": "cego", "inverter": False, "material": ant.get("material") or material_padrao(self.m),
                 "tipo": "casca", "malha": 0.0}
            titulo = "Chapa (Ressalto extrudado)"
        if self.ativo:
            self.sair(True)
        if self.membro:
            self.fechar_membro(redesenhar=False)
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        _, rs = CH.regioes_da(self.m, c, todas=True)
        if not rs:
            j.log(f"Chapa: o {c['esboco']} não tem contorno fechado (linhas e arcos ligados nas pontas).")
            return False
        self.pch.carregar(c, rs, titulo, self.esbocos_com_contorno() or [c["esboco"]])
        self.chapa_pm, self._chapa_def = True, c
        if j.pilha.indexOf(self.area_pch) < 0:
            j.pilha.addWidget(self.area_pch)
        j.pilha.setCurrentWidget(self.area_pch)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        j.canto.mostrar("chapa")
        if getattr(j, "cm", None) is not None:
            j.cm.mostrar("2 Perfil")
        j.log(f"Chapa no {c['esboco']}: ajuste a espessura e a direção; ✓ (Enter) cria, ✗ (Esc) cancela.")
        j.desenhar()
        return True

    def esbocos_com_contorno(self) -> list[str]:
        """Esboços que têm contorno fechado (os que podem ir no "De" da chapa), na ordem da árvore."""
        return [n for n in ES.nomes(S.esboco_do_modelo(self.m))
                if CH.regioes_da(self.m, {"esboco": n}, todas=True)[1]]

    def trocar_esboco_chapa(self, nome: str) -> bool:
        """Outro esboço no "De": os contornos selecionados passam a ser os dele (padrão) e a prévia acompanha."""
        if not self.chapa_pm or self._chapa_def is None:
            return False
        _, rs = CH.regioes_da(self.m, {"esboco": nome}, todas=True)
        if not rs:
            self.j.log(f"Chapa: o {nome} não tem contorno fechado.")
            return False
        c = {**self._chapa_def, **self.pch.valores(), "esboco": nome, "regioes": None}
        self._chapa_def = c
        self.pch.carregar(c, rs, self.pch.lb_titulo.text(), self.esbocos_com_contorno() or [nome])
        self.j.log(f"Chapa no {nome}: {len(rs)} contorno(s) fechado(s).")
        self.j.desenhar()
        return True

    def chapa_atual(self) -> dict:
        """Definição com o que está no PropertyManager (contornos = os do padrão viram None: seguem o esboço)."""
        from nucleo.regioes_esboco import padrao
        c = {**self._chapa_def, **self.pch.valores()}
        _, rs = CH.regioes_da(self.m, c, todas=True)
        if sorted(c["regioes"]) == padrao(rs):
            c["regioes"] = None
        return c

    def aplicar_chapa(self):
        if not self.chapa_pm:
            return None
        c = self.chapa_atual()
        if c["regioes"] is not None and not c["regioes"]:
            self.j.log("Chapa: marque ao menos um contorno.")
            return None
        from nucleo.edicao.secoes import garantir_material
        self.j.marco()
        garantir_material(self.m, c["material"], self.pch.material_props())
        e = S.esboco_do_modelo(self.m)
        if c.get("nome"):
            for k, x in enumerate(CH.lista(e)):
                if x["nome"] == c["nome"]:
                    CH.lista(e)[k] = c
        else:
            from nucleo.linha_tempo import agora
            c = CH.nova(e, c["esboco"], c["espessura"], c["material"], c["direcao"], c["inverter"], c["tipo"],
                        c["regioes"], c["malha"], c.get("ligacao", "soldada"), t=agora(self.m))
        novas = CH.reconstruir(self.m, c["nome"])[c["nome"]]
        self.fechar_chapa(redesenhar=False)
        self.j.log(f"{c['nome']}: {c['espessura']:g} mm, {c['material']} — {len(novas)} área(s) de "
                   f"{c['tipo']} na análise.")
        self.j.editor.recarregar()
        self.j._modelo_mudou()
        return c["nome"]

    def fechar_chapa(self, redesenhar: bool = True):
        self.chapa_pm, self._chapa_def = False, None
        self.j.pilha.setCurrentIndex(0)
        self.j.canto.mostrar(None)
        self.j.arvore.carregar(self.m)
        if redesenhar:
            self.j.desenhar()

    def desenhar_chapas(self, pl):
        """Sólidos das chapas (cinza-azulado) e, com o PropertyManager aberto, a prévia em laranja."""
        e = S.esboco_do_modelo(self.m)
        editando = (self._chapa_def or {}).get("nome") if self.chapa_pm else self.chapa_em_previa()
        for c in CH.lista(e):
            if c["nome"] == editando:
                continue
            self._solido_chapa(pl, c, COR_CHAPA, 1.0, f"chapa_{c['nome']}")
        if self.chapa_pm:
            self._solido_chapa(pl, self.chapa_atual(), COR_PREVIA_CHAPA, 0.55, "chapa_previa")

    def _solido_chapa(self, pl, c, cor, opac, nome):
        try:
            P, F = CH.malha_solido(self.m, c)
        except ValueError:
            return
        if len(P):
            pl.add_mesh(pv.PolyData(np.asarray(P, float), np.array(F)), color=cor, opacity=opac, show_edges=False,
                        smooth_shading=False, pickable=False, name=nome)
