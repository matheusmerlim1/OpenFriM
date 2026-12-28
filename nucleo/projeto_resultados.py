"""Resultados de uma rodada no padrão do SAP2000 (deslocamentos, esforços, reações, tensões por elemento): métodos
do Projeto (nucleo/projeto), separados para o arquivo do projeto ficar pequeno. Precisam de self.sap e self.mapa()."""
from __future__ import annotations

import numpy as np

from .projeto_rodadas import TENSOES, esforcos_guardados, tensao_elementos
from .saida_sap import envoltoria_barras, tabela_deslocamentos, tabela_esforcos, tabela_esforcos_barra, tabela_reacoes


class ResultadosSAP:
    """Mistura do Projeto: tabelas e cores da vista a partir de uma Rodada (nucleo/projeto.Rodada)."""

    # ---- resultados no padrão SAP2000 --------------------------------------------------------------------------
    def deslocamentos_sap(self, rod, passo: int = -1) -> np.ndarray:
        """(n_nos, 6) da malha em eixos SAP (U1 U2 U3 R1 R2 R3), mm/rad."""
        d = np.asarray(rod.passos[passo].desloc, float)      # = mastan_para_sap6 em cada nó, numa conta só
        return d[:, [0, 2, 1, 3, 5, 4]] * np.array([1.0, -1.0, 1.0, 1.0, -1.0, 1.0])

    def esforcos_barra(self, rod, frame: int, passo: int = -1) -> list[dict]:
        """Linhas da tabela de esforços só da barra (r55: sem montar as das outras; as mesmas linhas)."""
        return tabela_esforcos_barra(self.sap, self.mapa(rod.combo), rod.passos[passo], rod.combo, frame)

    def esforcos(self, rod, passo: int = -1) -> list[dict]:
        """Tabela de esforços (padrão SAP2000) da rodada — guardada na rodada (nucleo/projeto_rodadas)."""
        return esforcos_guardados(self, rod, passo, tabela_esforcos)

    def esforcos_leitura(self, rod, passo: int = -1) -> list[dict]:
        """A tabela de esforços guardada, sem cópia — só para ler (tempo-58: o diagrama e o painel de resultados
        copiavam as ~50 mil linhas do andaime a cada troca de combinação)."""
        return esforcos_guardados(self, rod, passo, tabela_esforcos, copiar=False)

    def envoltoria_leitura(self, rod, passo: int = -1) -> dict:
        """envoltoria_barras da tabela guardada, guardada junto com ela na rodada (só para ler): voltar a uma
        combinação já vista não refaz a envoltória (tempo-58)."""
        linhas = self.esforcos_leitura(rod, passo)
        guard = rod.__dict__.setdefault("_envoltoria", {})
        g = guard.get(passo)
        if g is None or g[0] is not linhas:
            g = guard[passo] = (linhas, envoltoria_barras(linhas))
        return g[1]

    def reacoes(self, rod, passo: int = -1) -> list[dict]:
        mapa = self.mapa(rod.combo)
        linhas = tabela_reacoes(self.sap, mapa, rod.passos[passo], rod.combo)
        at = getattr(rod, "atrito", {}) or {}
        if at:                                  # apoio com atrito: estado do contato e μ·N disponível
            from .atrito import ESTADOS
            nomes = {str(self.sap.rotulos.get("juntas", {}).get(j, j)): j for j in at}
            for d in linhas:
                j = nomes.get(str(d.get("Joint")))
                if j is not None:
                    est, mu, N, Hh = at[j]
                    d["Contato"] = f"{ESTADOS[est]} — μ = {mu:g}, H = {Hh / 1e3:.3g} kN de μ·N = {mu * max(N, 0) / 1e3:.3g} kN"
        return linhas

    def deslocamentos_juntas(self, rod, passo: int = -1) -> list[dict]:
        mapa = self.mapa(rod.combo)
        return tabela_deslocamentos(self.sap, mapa, rod.passos[passo], rod.combo)

    def momento_elementos(self, rod, comp: str = "M3", passo: int = -1) -> np.ndarray:
        """Maior |esforço| (padrão SAP, kN ou kN·m) em cada elemento da malha — para colorir a vista."""
        F = rod.passos[passo].esforcos
        col = {"P": (0, 6, 1e3), "V2": (1, 7, 1e3), "V3": (2, 8, 1e3), "T": (3, 9, 1e6), "M2": (4, 10, 1e6),
               "M3": (5, 11, 1e6)}[comp]
        return np.maximum(np.abs(F[:, col[0]]), np.abs(F[:, col[1]])) / col[2]

    TENSOES = TENSOES

    def tensao_elementos(self, rod, tipo: str = "normal", passo: int = -1) -> np.ndarray:
        """Tensão (MPa) em cada elemento da malha (nucleo/projeto_rodadas.tensao_elementos)."""
        return tensao_elementos(self, rod, tipo, passo)
