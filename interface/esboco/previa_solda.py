"""Prévia ao vivo dos recursos de soldagem, como o SOLIDWORKS mostra antes do ✓: Corte extrudado e Furo — volume que
sai em amarelo semitransparente atravessando a espessura, com a seta da direção, e a chapa já furada; Chanfro — a chapa
já chanfrada; Tampa — o sólido que vai entrar, em amarelo (utilitário comum: interface/previa.py).
✗ tira a prévia sem mudar nada."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from nucleo import acessorios as ACC
from nucleo import chapas as CH
from interface.previa import desenhar_previa, prisma

RECURSOS_CHAPA = {"corte": "cortes", "furo": "furos_assist", "chanfro": "chanfros"}


class PreviaSoldaMixin:
    """Prévia das ferramentas de soldagem. (parte de ControleEsboco)."""

    def chapa_prevista(self) -> dict | None:
        """Definição da chapa como ficará com o recurso do PropertyManager (None se ainda falta escolher)."""
        modo = self.ferr_solda
        nome = (getattr(self, "_fs", None) or {}).get("chapa")
        if modo not in RECURSOS_CHAPA or not nome:
            return None
        c = next((x for x in CH.lista(self.m.esboco or {}) if x["nome"] == nome), None)
        if c is None:
            return None
        v = self.pfs.valores()
        novo = self._recurso_previsto(modo, v)
        if not novo:
            return None
        chave = RECURSOS_CHAPA[modo]
        antes = list(c.get(chave) or [])[:self._fs.get("n_antes")]     # já recarregado: troca o que foi aplicado
        return {**c, chave: antes + novo}

    def _recurso_previsto(self, modo, v) -> list:
        if modo == "corte":
            return [v["esboco"]] if v.get("esboco") else []
        pts = getattr(self, "_fs_pts", None) or []
        d = v.get("diametro") if modo == "furo" else v.get("d")
        return [[*map(float, p), float(d)] for p in pts] if d else []

    def volume_removido(self) -> list[dict]:
        """Prismas (formato de chapas.solido) do que o corte/furo tira — a espessura toda, com 1 mm de sobra."""
        c = self.chapa_prevista()
        if c is None or self.ferr_solda == "chanfro":
            return []
        from nucleo.chapa_recursos import regioes_de_corte
        p = CH.plano_da(self.m, c)
        if p is None:
            return []
        chave = RECURSOS_CHAPA[self.ferr_solda]
        so = {chave: c[chave][len(c[chave]) - len(self._recurso_previsto(self.ferr_solda, self.pfs.valores())):]}
        rs, _ = regioes_de_corte(self.m, so, p)
        de, ate = CH.faixa(c)
        return [{"anel": np.array([p.para_3d(q) for q in r["anel"]]),
                 "furos": [np.array([p.para_3d(q) for q in f]) for f in r["furos"]],
                 "n": p.normal, "de": de - 1.0, "ate": ate + 1.0} for r in rs]

    def desenhar_previa_solda(self, pl):
        """Desenha a prévia da ferramenta aberta (chamado com os acessórios)."""
        self.desenhar_previa_furo(pl)
        if not self.ferr_solda:
            return
        c = self.chapa_prevista()
        if c is not None:
            self._solido_chapa(pl, c, "#9fb4c7", 1.0, "chapa_prevista")
            pr = self.volume_removido()
            if pr and desenhar_previa(pl, pr, "corte_previa"):
                s = pr[0]
                centro = s["anel"].mean(axis=0) + s["n"] * s["ate"]
                tam = max(30.0, 0.25 * float(np.ptp(s["anel"], axis=0).max()))
                pl.add_mesh(pv.Arrow(start=centro, direction=-np.asarray(s["n"], float), scale=tam), color="#f9a825",
                            pickable=False, name="corte_seta")             # seta da direção do corte
            return
        self._previa_acessorio(pl)

    def _previa_acessorio(self, pl):
        """Tampa: o sólido com os valores do PropertyManager, em amarelo."""
        fs = getattr(self, "_fs", None) or {}
        if self.ferr_solda != "tampa" or "barra" not in fs:
            return
        v = self.pfs.valores()
        a = {"tipo": "tampa", "barras": [fs["barra"]], "ponta": fs["ponta"], "espessura": v["espessura"],
             "direcao": v["direcao"], "recuo": v["recuo"]}
        try:
            base, vet = ACC.prisma_tampa(self.m, a)
        except (KeyError, ValueError, IndexError, ZeroDivisionError):
            return
        desenhar_previa(pl, [prisma(base, vet)], "acessorio_previa", 0.6)

    def chapa_em_previa(self) -> str | None:
        """Nome da chapa que a prévia está substituindo (a original não é desenhada por baixo)."""
        c = self.chapa_prevista()
        return c["nome"] if c is not None else None
