"""Chapa / Área (Ressalto extrudado do SOLIDWORKS + a antiga Área, unificadas em 16/dez): abre o PropertyManager num
esboço com contorno fechado ou, sem esboço, com barras clicadas; o clique dentro de uma região escolhe/tira o contorno;
mostra a prévia amarela (interface/previa.py) e, no ✓, grava a definição e refaz as áreas da análise."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo.esboco_modelo import esbocos as ES
from interface.esboco.painel_chapa import BARRAS

COR_CHAPA = "#9fb4c7"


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

    def abrir_carga_area(self) -> bool:
        """Botão "Carga de área" (5 Fixações e cargas): o PM Chapa / Área já como área que só leva a carga às barras
        (tipo "carga") com a carga de área ligada — clicar nas barras que fecham o contorno (pode ter nós no meio dos
        lados) e dar o valor (19/dez: o botão só abria a aba Áreas, onde não dava para clicar no modelo)."""
        vivos = [n for n, p in self.m.padroes.items() if getattr(p, "tipo", "") == "Live"] if self.j.proj else []
        return self.abrir_chapa(barras=[], extra={"tipo": "carga", "carga": {
            "padrao": vivos[0] if vivos else "SC", "dir": "Gravidade (−Z)", "q": 0.002}}, titulo="Carga de área")

    def abrir_chapa(self, esboco: str | None = None, editar: str | None = None, barras=None,
                    extra: dict | None = None, titulo: str | None = None) -> bool:
        """PM Chapa / Área: no esboço dado (ou o aberto/marcado/último com contorno); sem nenhum, ou com barras=[…],
        De = barras clicadas (a antiga Área). extra = campos que já vêm preenchidos (tipo, carga)."""
        j = self.j
        if not j.proj:
            j.novo()
        e = S.esboco_do_modelo(self.m)
        if editar is not None:
            c = dict(next(x for x in CH.lista(e) if x["nome"] == editar))
            titulo = f"Chapa — editar {editar}"
        else:
            esboco = None if barras is not None else esboco or self._esboco_para_chapa()
            ant = CH.lista(e)[-1] if CH.lista(e) else {}
            from nucleo.edicao.secoes import material_padrao
            c = {"nome": None, "esboco": esboco, "regioes": None, "espessura": ant.get("espessura", 9.5),
                 "direcao": "cego", "inverter": False, "material": ant.get("material") or material_padrao(self.m),
                 "tipo": "casca", "malha": 0.0, **({} if esboco else {"barras": list(barras or [])}), **(extra or {})}
            titulo = titulo or "Chapa / Área"
        if self.ativo:
            self.sair(True)
        if self.membro:
            self.fechar_membro(redesenhar=False)
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        _, rs = CH.regioes_da(self.m, c, todas=True)
        if not rs and c.get("esboco"):
            j.log(f"Chapa: o {c['esboco']} não tem contorno fechado (linhas e arcos ligados nas pontas).")
            return False
        self.pch.carregar(c, rs, titulo, self.esbocos_com_contorno(), sorted(self.m.padroes))
        self.chapa_pm, self._chapa_def = True, c
        if j.pilha.indexOf(self.area_pch) < 0:
            j.pilha.addWidget(self.area_pch)
        j.pilha.setCurrentWidget(self.area_pch)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        j.canto.mostrar("chapa")
        if getattr(j, "cm", None) is not None:
            j.cm.mostrar("2 Perfil")
        j.log((f"Chapa no {c['esboco']}" if c.get("esboco") else "Chapa / Área: clique nas barras que fecham o "
               "contorno") + "; clique dentro de uma região para escolher ou tirar; ✓ (Enter) cria, ✗ (Esc) cancela.")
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
        if nome == BARRAS:
            c = {**self._chapa_def, **self.pch.valores(), "esboco": None, "regioes": None,
                 "barras": list(self._chapa_def.get("barras") or [])}
            self._recarregar_chapa(c)
            self.j.log("Chapa / Área: clique nas barras que fecham o contorno.")
            return True
        _, rs = CH.regioes_da(self.m, {"esboco": nome}, todas=True)
        if not rs:
            self.j.log(f"Chapa: o {nome} não tem contorno fechado.")
            return False
        c = {**self._chapa_def, **self.pch.valores(), "esboco": nome, "regioes": None}
        c.pop("barras", None)
        self._recarregar_chapa(c)
        self.j.log(f"Chapa no {nome}: {len(rs)} contorno(s) fechado(s).")
        self.j.desenhar()
        return True

    def _recarregar_chapa(self, c: dict):
        """Põe a definição c no PM (regiões recalculadas) e redesenha."""
        self._chapa_def = c
        _, rs = CH.regioes_da(self.m, c, todas=True)
        self.pch.carregar(c, rs, self.pch.lb_titulo.text(), self.esbocos_com_contorno(), sorted(self.m.padroes))
        self.j.desenhar()

    def clique_chapa(self, x, y) -> bool:
        """Clique na vista com o PM aberto: em De = barras, uma barra perto entra/sai; senão a região sob o cursor
        (no plano da chapa) é escolhida ou tirada — como os Contornos selecionados do SOLIDWORKS."""
        if not self.chapa_pm or self._chapa_def is None:
            return False
        c = self._chapa_def
        if c.get("esboco") is None:
            f = self.j.entidade_na_tela(x, y, "barras", tol_px=8.0)
            if f is not None:
                bs = list(c.get("barras") or [])
                bs.remove(f) if f in bs else bs.append(f)
                self._recarregar_chapa({**c, **self.pch.valores(), "barras": bs, "regioes": None})
                return True
        p, rs = CH.regioes_da(self.m, c, todas=True)
        q = p.raio(*self._raio(x, y)) if p is not None else None
        from nucleo.chapa_barras import regiao_no_ponto
        k = regiao_no_ponto(rs, p.para_2d(q)) if q is not None else None
        if k is None:
            self.j.log("Chapa / Área: clique dentro de uma região fechada" +
                       (" ou numa barra." if c.get("esboco") is None else "."))
            return False
        return self.alternar_regiao(k)

    def alternar_regiao(self, k: int) -> bool:
        """Marca/desmarca o contorno k na lista do PM (a prévia acompanha)."""
        it = self.pch.lista.item(k)
        if it is None:
            return False
        from PySide6.QtCore import Qt
        it.setCheckState(Qt.Unchecked if it.checkState() == Qt.Checked else Qt.Checked)
        return True

    def chapa_atual(self) -> dict:
        """Definição com o que está no PropertyManager (contornos = os do padrão viram None: seguem o esboço)."""
        from nucleo.regioes_esboco import padrao
        c = {**self._chapa_def, **self.pch.valores()}
        _, rs = CH.regioes_da(self.m, c, todas=True)
        if sorted(c["regioes"]) == padrao(rs):
            c["regioes"] = None
        return c

    def aplicar_chapa(self, fechar: bool = True):
        """✓ (fechar=True) ou Recarregar (fechar=False: o PropertyManager fica aberto editando a chapa criada)."""
        if not self.chapa_pm:
            return None
        c = self.chapa_atual()
        if (c["regioes"] is not None and not c["regioes"]) or not CH.regioes_da(self.m, c)[1]:
            self.j.log("Chapa: marque ao menos um contorno fechado" +
                       (" (clique nas barras que o fecham)." if c.get("esboco") is None else "."))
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
                        c["regioes"], c["malha"], c.get("ligacao", "soldada"), t=agora(self.m),
                        barras=c.get("barras"), carga=c.get("carga"))
        novas = CH.reconstruir(self.m, c["nome"])[c["nome"]]
        if fechar:
            self.fechar_chapa(redesenhar=False)
        else:
            self._chapa_def = dict(c)
            self.pch.lb_titulo.setText(f"Chapa — editar {c['nome']}")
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
        """Sólidos das chapas (cinza-azulado) e, com o PropertyManager aberto, a prévia amarela semitransparente
        (interface/previa.py) e as barras escolhidas em amarelo."""
        e = S.esboco_do_modelo(self.m)
        editando = (self._chapa_def or {}).get("nome") if self.chapa_pm else self.chapa_em_previa()
        for c in CH.lista(e):
            if c["nome"] == editando:
                continue
            self._solido_chapa(pl, c, COR_CHAPA, 1.0, f"chapa_{c['nome']}")
        from interface import previa as PV
        from interface.janela import setas_area as SA
        SA.limpar(pl, "chapa_previa_setas")
        if not self.chapa_pm:
            for nome in ("chapa_previa", "chapa_barras"):
                PV.limpar(pl, nome)
            return
        c = self.chapa_atual()
        try:
            prismas = CH.solido(self.m, c)
            PV.desenhar_previa(pl, prismas, "chapa_previa")
            self._previa_setas_carga(pl, c, prismas)
        except ValueError:
            PV.limpar(pl, "chapa_previa")
        bs = [f for f in c.get("barras") or [] if f in self.m.barras] if c.get("esboco") is None else []
        if bs:
            P = np.array([self.m.juntas[self.m.barras[f][k]] for f in bs for k in ("i", "j")], float)
            linhas = np.hstack([[2, 2 * i, 2 * i + 1] for i in range(len(bs))])
            pl.add_mesh(pv.PolyData(P, lines=linhas), color=PV.COR_PREVIA, line_width=6, pickable=False,
                        name="chapa_barras", reset_camera=False)
        else:
            PV.limpar(pl, "chapa_barras")

    def _previa_setas_carga(self, pl, c, prismas):
        """Carga de área ligada no PropertyManager: as setas na prévia (valor e direção acompanham os campos)."""
        from interface.janela import setas_area as SA
        from nucleo import areas as AR
        cg = c.get("carga") or {}
        q = float(cg.get("q") or 0.0)
        if not prismas or not abs(q) > 0:
            return
        p = cg.get("padrao")
        cor = SA.cor_do_padrao(self.m, p) if p in self.m.padroes else SA.cor_do_padrao(self.m, None)
        tam = self.j._tam()
        grupos = ([], [])
        for s in prismas:
            d = (np.asarray(s["n"], float) if cg.get("dir") == AR.NORMAL else
                 np.asarray(AR.DIRECOES.get(cg.get("dir"), (0.0, 0.0, -1.0)), float)) * np.sign(q)
            n = np.asarray(s["n"], float)                    # a ponta na face em que a carga chega
            dz = n * (s["ate"] if d @ n < 0 else s["de"])
            cs, vs = SA.grade(s["anel"] + dz, d, SA.comprimento(q, q, tam), tam, [f + dz for f in s["furos"]])
            grupos[0].append(cs)
            grupos[1].append(vs)
        SA.desenhar(pl, {cor: (np.vstack(grupos[0]), np.vstack(grupos[1]))}, tam, "chapa_previa_setas")

    def _solido_chapa(self, pl, c, cor, opac, nome):
        try:
            P, F = CH.malha_solido(self.m, c)
        except ValueError:
            return
        if len(P):
            pl.add_mesh(pv.PolyData(np.asarray(P, float), np.array(F)), color=cor, opacity=opac, show_edges=False,
                        smooth_shading=False, pickable=False, name=nome)
