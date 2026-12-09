"""Projeto aberto na interface: modelo SAP2000 (.$2k) → malha de cálculo → OpenSees → esforços no padrão SAP2000 →
verificação AISC 360-16. Sem Qt: tudo aqui é testável sozinho.

Coordenadas: a malha de cálculo segue a convenção MASTAN2 (Y vertical); para a tela tudo volta ao SAP2000 (Z vertical)
com `para_sap()`.
"""
from __future__ import annotations

import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import opensees as O
from .conversor_sap import ler_sap, montar_mastan
from .modelo import Modelo, Resultados
from .normas import NORMAS, metodo_do_modelo, norma_do_modelo, opcoes_do_modelo
from .normas.aisc360_16 import Secao
from .saida_sap import mastan_para_sap6, tabela_deslocamentos, tabela_esforcos, tabela_reacoes
from .solver import resolver_1a_ordem, resolver_2a_ordem

ANALISES = {"1a": "1ª ordem elástica", "2a": "2ª ordem elástica", "flamb": "Flambagem elástica",
            "inel2": "2ª ordem inelástica (fibras)"}


def opensees_disponivel() -> bool:
    return O.OPENSEES.exists()


def definir_opensees(caminho: str | Path):
    O.OPENSEES = Path(caminho)


@dataclass
class Rodada:
    combo: str
    analise: str
    motor: str
    passos: list[Resultados]
    segundos: float
    log: str = ""
    avisos: list = field(default_factory=list)      # o que a malha de cálculo aproximou (links com mola, gap…)

    @property
    def final(self) -> Resultados:
        return self.passos[-1]

    @property
    def modos(self) -> list:
        return getattr(self.final, "modos", None) or []

    def fator_limite(self) -> float | None:
        if self.analise != "inel2":
            return None
        return O.fator_limite([r.fator_carga for r in self.passos],
                              [np.abs(r.desloc[:, :3]).max() for r in self.passos])


@dataclass
class Projeto:
    arquivo: Path
    pasta_trabalho: Path
    sap: object = None
    _malhas: dict = field(default_factory=dict)
    rodadas: dict = field(default_factory=dict)        # (combo, analise) → Rodada

    @classmethod
    def abrir(cls, arquivo: str | Path, pasta_trabalho: str | Path | None = None) -> "Projeto":
        arquivo = Path(arquivo).resolve()          # caminho relativo quebrava o OpenSees (roda em outra pasta)
        pasta = Path(pasta_trabalho).resolve() if pasta_trabalho else arquivo.parent / f"{arquivo.stem} - opensees"
        return cls(arquivo, pasta, ler_sap(arquivo))

    @classmethod
    def novo(cls, pasta_trabalho: str | Path | None = None) -> "Projeto":
        from .modelador import novo_modelo
        pasta = Path(pasta_trabalho).resolve() if pasta_trabalho else Path.home() / "Documents" / "opensees-interface"
        return cls(pasta / "sem título.$2k", pasta, novo_modelo())

    def salvar(self, arquivo: str | Path | None = None) -> Path:
        from .modelador import escrever_s2k
        if arquivo:
            arquivo = Path(arquivo)
            if arquivo != self.arquivo:
                self.pasta_trabalho = arquivo.parent / f"{arquivo.stem} - opensees"
            self.arquivo = arquivo
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        return escrever_s2k(self.sap, self.arquivo)

    def atualizar(self):
        """Depois de editar o modelo: descarta malhas e resultados (ficaram velhos)."""
        self._malhas.clear()
        self.rodadas.clear()

    # ---- modelo ------------------------------------------------------------------------------------------------
    @property
    def combos(self) -> list[str]:
        from .conversor_sap import combos_analisaveis
        return combos_analisaveis(self.sap) or list(self.sap.padroes)

    def combos_aco(self) -> list[str]:
        c = [k for k, d in self.sap.combos.items() if d.get("aco") == "Strength" and k in self.combos]
        return c or self.combos

    def malha(self, combo: str) -> tuple[Modelo, dict]:
        if combo not in self._malhas:
            self._malhas[combo] = montar_mastan(self.sap, combo)
        return self._malhas[combo]

    def para_sap(self, combo: str, xyz_mastan: np.ndarray) -> np.ndarray:
        """Coordenadas da malha (MASTAN2, Y vertical, transladadas) → SAP2000 (Z vertical)."""
        o = np.asarray(self.malha(combo)[1]["origem"])
        p = np.asarray(xyz_mastan, float) + o
        return np.column_stack([p[:, 0], -p[:, 2], p[:, 1]])

    def geometria(self, combo: str | None = None) -> dict:
        """Nós (SAP), elementos (pares de índices 0-based), barra SAP de cada elemento, seção, apoios."""
        combo = combo or self.combos[0]
        mod, mapa = self.malha(combo)
        pts = self.para_sap(combo, np.array([[n.x, n.y, n.z] for n in mod.nos]))
        elem = np.array([[b.ni - 1, b.nj - 1] for b in mod.barras], int)
        barra_de = np.zeros(len(mod.barras), int)
        for f, info in mapa["barras"].items():
            for e in info["elementos"]:
                barra_de[e - 1] = f
        secao = [mod.secoes[b.secao - 1].nome for b in mod.barras]
        apoios = [k for k, n in enumerate(mod.nos) if any(n.restricao)]
        return {"pontos": pts, "elementos": elem, "barra": barra_de, "secao": secao, "apoios": apoios,
                "juntas": {j: mapa["juntas"][j] - 1 for j in self.sap.juntas}}

    def resumo(self) -> str:
        m = self.sap
        mod, _ = self.malha(self.combos[0])
        return (f"{self.arquivo.name}: {len(m.juntas)} juntas, {len(m.barras)} barras, {len(m.secoes)} seções, "
                f"{len(m.combos)} combinações — malha de cálculo {len(mod.nos)} nós / {len(mod.barras)} elementos")

    # ---- análise -----------------------------------------------------------------------------------------------
    def rodar(self, combo: str, analise: str, motor: str = "opensees") -> Rodada:
        """motor = "opensees" (OpenSees.exe instalado pelo usuário) ou "interno" (solver próprio: só 1a e 2a)."""
        mod, mapa = self.malha(combo)
        t = time.time()
        log = ""
        if motor == "opensees":
            trab = self.pasta_trabalho / "trabalho"
            passos = O.rodar(mod, analise, trab, self._seguro(combo), secoes_sap=self.sap.secoes)
            arq_log = trab / f"{self._seguro(combo)} - {analise}.log"
            log = arq_log.read_text(encoding="utf-8", errors="replace") if arq_log.exists() else ""
            for ext in (".out", ".out.K"):          # já lidos; a inelástica deixa ~0,5 GB de texto
                (trab / f"{self._seguro(combo)} - {analise}{ext}").unlink(missing_ok=True)
        elif motor == "interno":
            if analise == "1a":
                passos = [resolver_1a_ordem(mod)]
            elif analise == "2a":
                passos = [resolver_2a_ordem(mod)]
            else:
                raise ValueError("o solver interno só faz 1ª e 2ª ordem elástica — use o OpenSees. (A flambagem dele deu "
                                 "λ1 = 133 num pórtico de teste cuja carga crítica à mão, no eixo fraco, dá 43,6 — o OpenSees dá 43,7; "
                                 "a coincidência no C7 do caso de validação foi acaso, 08/dez)")
        else:
            raise ValueError(motor)
        rod = Rodada(combo, analise, motor, passos, time.time() - t, log, list(mapa.get("avisos", [])))
        self.rodadas[(combo, analise)] = rod
        return rod

    @staticmethod
    def _seguro(nome: str) -> str:
        return "".join(c if c.isalnum() or c in "-_ " else "_" for c in nome)

    # ---- resultados no padrão SAP2000 --------------------------------------------------------------------------
    def deslocamentos_sap(self, rod: Rodada, passo: int = -1) -> np.ndarray:
        """(n_nos, 6) da malha em eixos SAP (U1 U2 U3 R1 R2 R3), mm/rad."""
        d = rod.passos[passo].desloc
        return np.array([mastan_para_sap6(v) for v in d])

    def esforcos_barra(self, rod: Rodada, frame: int, passo: int = -1) -> list[dict]:
        mod, mapa = self.malha(rod.combo)
        return [r for r in tabela_esforcos(self.sap, mapa, rod.passos[passo], rod.combo) if r["Frame"] == frame]

    def esforcos(self, rod: Rodada, passo: int = -1) -> list[dict]:
        _, mapa = self.malha(rod.combo)
        return tabela_esforcos(self.sap, mapa, rod.passos[passo], rod.combo)

    def reacoes(self, rod: Rodada, passo: int = -1) -> list[dict]:
        _, mapa = self.malha(rod.combo)
        return tabela_reacoes(self.sap, mapa, rod.passos[passo], rod.combo)

    def deslocamentos_juntas(self, rod: Rodada, passo: int = -1) -> list[dict]:
        _, mapa = self.malha(rod.combo)
        return tabela_deslocamentos(self.sap, mapa, rod.passos[passo], rod.combo)

    def momento_elementos(self, rod: Rodada, comp: str = "M3", passo: int = -1) -> np.ndarray:
        """Maior |esforço| (padrão SAP, kN ou kN·m) em cada elemento da malha — para colorir a vista."""
        F = rod.passos[passo].esforcos
        col = {"P": (0, 6, 1e3), "V2": (1, 7, 1e3), "V3": (2, 8, 1e3), "T": (3, 9, 1e6), "M2": (4, 10, 1e6),
               "M3": (5, 11, 1e6)}[comp]
        return np.maximum(np.abs(F[:, col[0]]), np.abs(F[:, col[1]])) / col[2]

    # ---- norma -------------------------------------------------------------------------------------------------
    def verificar_aisc(self, analise: str = "1a", rodar_faltantes: bool = True, motor: str = "opensees",
                       progresso=None, norma: str | None = None, metodo: str | None = None,
                       combos: list[str] | None = None, opcoes: dict | None = None) -> dict:
        """Razão de cada barra pela norma escolhida no modelo (aba Norma: AISC 360-16/-22, NBR 8800, AISC ASD 89,
        API RP 2A-WSD, DNV-OS-C101), com as combinações marcadas para verificação do aço. norma/metodo/combos/opcoes
        explícitos = outra norma sem mexer no modelo (comparação entre normas)."""
        combos = self.combos_aco() if combos is None else combos
        norma = norma or norma_do_modelo(self.sap)
        metodo = metodo or (metodo_do_modelo(self.sap) if norma == norma_do_modelo(self.sap) else NORMAS[norma]["metodos"][0])
        opc = opcoes_do_modelo(self.sap) if opcoes is None else opcoes
        func = NORMAS[norma]["func"]
        por_barra: dict[int, dict] = {f: {} for f in self.sap.barras}
        for k, c in enumerate(combos):
            rod = self.rodadas.get((c, analise))
            if rod is None:
                if not rodar_faltantes:
                    continue
                rod = self.rodar(c, analise, motor)
            if progresso:
                progresso(k + 1, len(combos), c)
            for lin in self.esforcos(rod):
                por_barra[lin["Frame"]].setdefault(c, []).append(
                    {"x": lin["Station"], "P": lin["P"] * 1e3, "V2": lin["V2"] * 1e3, "V3": lin["V3"] * 1e3,
                     "T": lin["T"] * 1e6, "M2": lin["M2"] * 1e6, "M3": lin["M3"] * 1e6})
        saida = {}
        for f, b in sorted(self.sap.barras.items()):
            if not por_barra[f]:
                continue
            s = self.sap.secoes[b["secao"]]
            mat = self.sap.materiais[s["Material"]]
            L = float(np.linalg.norm(self.sap.juntas[b["j"]] - self.sap.juntas[b["i"]]))
            r = func(Secao.do_sap(s), mat["E"], mat["nu"], mat["Fy"], L, por_barra[f], metodo, **opc)
            saida[f] = {"secao": b["secao"], "L": L, "razao": r.razao, "eq": r.tipo, "combo": r.combo,
                        "estacao": r.estacao, "detalhes": r.detalhes, "metodo": metodo, "norma": norma}
        return saida

    def limpar_trabalho(self):
        shutil.rmtree(self.pasta_trabalho / "trabalho", ignore_errors=True)
