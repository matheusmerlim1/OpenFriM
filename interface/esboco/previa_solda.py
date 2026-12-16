"""Prévia ao vivo dos recursos de soldagem, como o SOLIDWORKS mostra antes do ✓: Corte extrudado e Furo — volume que
sai em amarelo semitransparente atravessando a espessura, com a seta da direção, e a chapa já furada; Chanfro — a chapa
já chanfrada; Tampa e Reforço — o sólido que vai entrar, em amarelo. ✗ tira a prévia sem mudar nada."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from nucleo import acessorios as ACC
from nucleo import chapas as CH

COR_PREVIA_SOLDA = "#fdd835"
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
        return {**c, chave: list(c.get(chave) or []) + novo}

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
        if not self.ferr_solda:
            return
        c = self.chapa_prevista()
        if c is not None:
            self._solido_chapa(pl, c, "#9fb4c7", 1.0, "chapa_prevista")
            pr = self.volume_removido()
            if pr:
                P, F = CH.malha_solido(None, prismas=pr)
                if len(P):
                    pl.add_mesh(pv.PolyData(P, faces=np.array(F)), color=COR_PREVIA_SOLDA, opacity=0.45,
                                pickable=False, name="corte_previa", smooth_shading=False)
                    s = pr[0]
                    centro = s["anel"].mean(axis=0) + s["n"] * s["ate"]
                    tam = max(30.0, 0.25 * float(np.ptp(s["anel"], axis=0).max()))
                    pl.add_mesh(pv.Arrow(start=centro, direction=-np.asarray(s["n"], float), scale=tam), color="#f9a825",
                                pickable=False, name="corte_seta")         # seta da direção do corte
            return
        self._previa_acessorio(pl)

    def _previa_acessorio(self, pl):
        """Tampa / Reforço: o sólido com os valores do PropertyManager, em amarelo."""
        modo, fs = self.ferr_solda, getattr(self, "_fs", None) or {}
        v = self.pfs.valores() if modo in ("tampa", "reforco") else {}
        try:
            if modo == "tampa" and "barra" in fs:
                a = {"tipo": "tampa", "barras": [fs["barra"]], "ponta": fs["ponta"], "espessura": v["espessura"],
                     "direcao": v["direcao"], "recuo": v["recuo"]}
                base, vet = ACC.prisma_tampa(self.m, a)
            elif modo == "reforco" and "no" in fs:
                a = {"no": fs["no"], "barras": fs["barras"], "d1": v["d1"], "d2": v["d2"], "espessura": v["espessura"]}
                _, tri = ACC.triangulo_reforco(self.m, a)
                n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
                vet = n / np.linalg.norm(n) * v["espessura"]
                base = tri - vet / 2
            else:
                return
        except (KeyError, ValueError, IndexError, ZeroDivisionError):
            return
        t = float(np.linalg.norm(vet))
        P, F = CH.malha_solido(None, prismas=[{"anel": np.asarray(base, float), "furos": [], "n": vet / t, "de": 0.0,
                                               "ate": t}])
        if len(P):
            pl.add_mesh(pv.PolyData(P, faces=np.array(F)), color=COR_PREVIA_SOLDA, opacity=0.6, pickable=False,
                        name="acessorio_previa", smooth_shading=False)

    def chapa_em_previa(self) -> str | None:
        """Nome da chapa que a prévia está substituindo (a original não é desenhada por baixo)."""
        c = self.chapa_prevista()
        return c["nome"] if c is not None else None
