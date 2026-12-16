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

from . import motor_code_aster as CA
from . import motor_pynite as PN
from . import opensees as O
from .conversor_sap import FORMAS_VERIFICADAS, ler_sap, montar_mastan
from .modelo import Modelo, Resultados
from .normas import NORMAS, metodo_do_modelo, norma_do_modelo, opcoes_do_modelo
from .normas.aisc360_16 import Secao
from .saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
from .projeto_rodadas import esforcos_guardados, flambagem_interna as _flambagem_interna, rodar_varias
from .solver import resolver_1a_ordem, resolver_2a_ordem

ANALISES = {"1a": "1ª ordem elástica", "2a": "2ª ordem elástica", "flamb": "Flambagem elástica",
            "inel2": "2ª ordem inelástica (fibras)"}


MOTORES = {"opensees": "OpenSees", "interno": "Solver interno", "pynite": "PyNite", "code_aster": "Code_Aster"}
ANALISES_MOTOR = {"opensees": tuple(ANALISES), "interno": ("1a", "2a", "flamb"), "pynite": PN.ANALISES,
                  "code_aster": CA.ANALISES}


def motor_disponivel(motor: str) -> bool:
    """O motor pode rodar nesta máquina? (OpenSees e Code_Aster são programas externos; PyNite é pacote Python)."""
    return {"opensees": opensees_disponivel, "interno": lambda: True, "pynite": PN.disponivel,
            "code_aster": CA.disponivel}[motor]()


def motores_instalados() -> dict[str, str]:
    """Só os motores que existem nesta máquina (o seletor do programa lista estes; o interno está sempre)."""
    return {k: v for k, v in MOTORES.items() if motor_disponivel(k)}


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
    atrito: dict = field(default_factory=dict)      # junta → (estado, μ, N, H) dos apoios com atrito (nucleo/atrito)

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
        from .solver_lote import limpar
        self._malhas.clear()
        self.rodadas.clear()
        limpar()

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

    def cascas(self, combo: str, rod: Rodada | None = None, passo: int = -1) -> dict | None:
        """Elementos de casca da malha (nucleo/areas.py): quads (índices 0-based nos pontos de geometria()), área de
        origem e, com rodada, tensões no centro (MPa): von Mises máx. (topo/fundo), normal máx., σ11, σ22, σ12 de
        membrana e momentos (N·mm/mm). None = modelo sem casca."""
        mod, mapa = self.malha(combo)
        cs = getattr(mod, "cascas", None)
        if not cs:
            return None
        from . import areas as AR
        out = {"quads": np.array([[n - 1 for n in c["nos"]] for c in cs], int),
               "area": np.array([c["area"] for c in cs], int), "tipo": [c["tipo"] for c in cs]}
        if rod is not None and rod.passos[passo].desloc is not None:
            d = rod.passos[passo].desloc
            res = []
            for c in cs:
                xyz = np.array([[mod.no(n).x, mod.no(n).y, mod.no(n).z] for n in c["nos"]])
                res.append(AR.tensoes(xyz, d[[n - 1 for n in c["nos"]]], c["E"], c["nu"], c["t"], c["tipo"]))
            for k in res[0]:                                   # vm/normal (pior face), _topo, _fundo, _meio, σ, M
                out[k] = np.array([r[k] for r in res])
        return out

    def resumo(self) -> str:
        m = self.sap
        mod, _ = self.malha(self.combos[0])
        return (f"{self.arquivo.name}: {len(m.juntas)} juntas, {len(m.barras)} barras, {len(m.secoes)} seções, "
                f"{len(m.combos)} combinações — malha de cálculo {len(mod.nos)} nós / {len(mod.barras)} elementos")

    # ---- análise -----------------------------------------------------------------------------------------------
    def rodar(self, combo: str, analise: str, motor: str = "opensees") -> Rodada:
        """motor = "opensees" (OpenSees.exe), "interno" (solver próprio), "pynite" (PyNiteFEA: 1a e 2a) ou
        "code_aster" (run_aster instalado pelo usuário: 1a, 2a e flamb) — ver MOTORES / ANALISES_MOTOR."""
        from . import atrito as AT, cabos as CB, cintas as CI
        mod, mapa = self.malha(combo)
        avisos = list(mapa.get("avisos", []))
        t = time.time()
        aps = AT.apoios(self.sap, mapa)
        estados = {}
        executar_motor = CI.envolver(CB.envolver(self._executar, CB.elementos(self.sap, mapa)), self.sap, mapa)  # só tração
        if not aps:
            passos, log, extra = executar_motor(mod, combo, analise, motor)
            avisos += extra
        else:                                   # apoio com atrito: estado de contato iterado por fora do motor
            saida = {}

            def rodar_estado(md, an="1a" if analise in ("1a", "flamb", "inel") else analise):
                p, saida["log"], saida["avisos"] = executar_motor(md, combo, an, motor)
                return p
            passos, extra = AT.resolver(mod, aps, rodar_estado)
            estados = getattr(passos[-1], "atrito", {})
            if analise in ("flamb", "inel"):    # estados da 1ª ordem; a análise pedida roda com eles
                passos, saida["log"], saida["avisos"] = executar_motor(AT._modelo(mod, aps), combo, analise, motor)
                extra.append("Atrito: estado dos apoios (preso, deslizando, levantado) e forças de atrito da 1ª ordem "
                             "elástica, mantidos na " + ("flambagem" if analise == "flamb" else
                                                         "análise inelástica (forças de atrito crescem com o fator de carga)"))
            log = saida.get("log", "")
            avisos += saida.get("avisos", []) + extra
        rod = Rodada(combo, analise, motor, passos, time.time() - t, log, avisos)
        rod.atrito = estados if aps else {}
        self.rodadas[(combo, analise)] = rod
        return rod

    def rodar_varias(self, combos: list[str], analise: str, motor: str = "opensees", progresso=None) -> list:
        """Várias combinações (em paralelo quando cabe, nucleo/projeto_rodadas): [Rodada ou exceção], na ordem."""
        return rodar_varias(self, combos, analise, motor, progresso)

    def _executar(self, mod: Modelo, combo: str, analise: str, motor: str) -> tuple[list, str, list]:
        """Roda o motor na malha: (passos, log, avisos)."""
        avisos = []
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
            elif analise == "flamb":
                passos = [_flambagem_interna(mod)]
            else:
                raise ValueError("o solver interno só faz 1ª e 2ª ordem elástica e flambagem — a análise inelástica "
                                 "é do OpenSees")
        elif motor == "pynite":
            passos, extra, log = PN.rodar(mod, analise)
            avisos += extra
        elif motor == "code_aster":
            passos, log = CA.rodar(mod, analise, self.pasta_trabalho / "trabalho" / f"{self._seguro(combo)} - {analise} - aster")
            if analise == "flamb":
                avisos.append("Code_Aster: a rigidez geométrica inclui os momentos fletores (flambagem lateral com "
                              "torção, sem empenamento) — pode dar fator menor que o solver interno, que usa só o "
                              "esforço normal")
        else:
            raise ValueError(motor)
        return passos, log, avisos

    @staticmethod
    def _seguro(nome: str) -> str:
        return "".join(c if c.isalnum() or c in "-_ " else "_" for c in nome)

    # ---- resultados no padrão SAP2000 --------------------------------------------------------------------------
    def deslocamentos_sap(self, rod: Rodada, passo: int = -1) -> np.ndarray:
        """(n_nos, 6) da malha em eixos SAP (U1 U2 U3 R1 R2 R3), mm/rad."""
        d = np.asarray(rod.passos[passo].desloc, float)      # = mastan_para_sap6 em cada nó, numa conta só
        return d[:, [0, 2, 1, 3, 5, 4]] * np.array([1.0, -1.0, 1.0, 1.0, -1.0, 1.0])

    def esforcos_barra(self, rod: Rodada, frame: int, passo: int = -1) -> list[dict]:
        mod, mapa = self.malha(rod.combo)
        return [r for r in tabela_esforcos(self.sap, mapa, rod.passos[passo], rod.combo) if r["Frame"] == frame]

    def esforcos(self, rod: Rodada, passo: int = -1) -> list[dict]:
        """Tabela de esforços (padrão SAP2000) da rodada — guardada na rodada (nucleo/projeto_rodadas)."""
        return esforcos_guardados(self, rod, passo, tabela_esforcos)

    def reacoes(self, rod: Rodada, passo: int = -1) -> list[dict]:
        _, mapa = self.malha(rod.combo)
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

    def deslocamentos_juntas(self, rod: Rodada, passo: int = -1) -> list[dict]:
        _, mapa = self.malha(rod.combo)
        return tabela_deslocamentos(self.sap, mapa, rod.passos[passo], rod.combo)

    def momento_elementos(self, rod: Rodada, comp: str = "M3", passo: int = -1) -> np.ndarray:
        """Maior |esforço| (padrão SAP, kN ou kN·m) em cada elemento da malha — para colorir a vista."""
        F = rod.passos[passo].esforcos
        col = {"P": (0, 6, 1e3), "V2": (1, 7, 1e3), "V3": (2, 8, 1e3), "T": (3, 9, 1e6), "M2": (4, 10, 1e6),
               "M3": (5, 11, 1e6)}[comp]
        return np.maximum(np.abs(F[:, col[0]]), np.abs(F[:, col[1]])) / col[2]

    TENSOES = {"normal": "Tensão normal máx. (S11 = P/A + M3/S33 + M2/S22)", "axial": "Tensão axial (P/A)",
               "flexao": "Tensão de flexão (M3/S33 + M2/S22)", "von_mises": "Tensão de von Mises (estimada)"}

    def tensao_elementos(self, rod: Rodada, tipo: str = "normal", passo: int = -1) -> np.ndarray:
        """Tensão (MPa) em cada elemento da malha, a maior das duas pontas, pelas propriedades da seção da barra
        (como o "Frame stresses" do SAP2000): normal = |P|/A + |M3|/S33 + |M2|/S22 (S = menor módulo elástico da
        seção: fibra mais solicitada); von Mises = √(σ² + 3τ²) com τ = maior corte (V/Av) + torção (T·t/J; tubo:
        T·r/J). Trechos rígidos e links (sem barra) = 0."""
        if tipo not in self.TENSOES:
            raise ValueError(f"tensão '{tipo}' desconhecida")
        F = rod.passos[passo].esforcos
        g = self.geometria(rod.combo)
        out = np.zeros(len(F))
        props = {}
        for e, f in enumerate(g["barra"]):
            b = self.sap.barras.get(int(f))
            if b is None or e >= len(F):
                continue
            nm = b["secao"]
            if nm not in props:
                props[nm] = _props_tensao(self.sap.secoes[nm])
            A, S33, S22, Av2, Av3, J, t = props[nm]
            val = 0.0
            for o in (0, 6):
                P, V2, V3, T, M2, M3 = np.abs(F[e, o:o + 6])
                ax = P / A if A else 0.0
                fl = (M3 / S33 if S33 else 0.0) + (M2 / S22 if S22 else 0.0)
                if tipo == "axial":
                    v = ax
                elif tipo == "flexao":
                    v = fl
                elif tipo == "normal":
                    v = ax + fl
                else:
                    tau = max(V2 / Av2 if Av2 else 0.0, V3 / Av3 if Av3 else 0.0) + (T * t / J if J else 0.0)
                    v = float(np.sqrt((ax + fl) ** 2 + 3 * tau ** 2))
                val = max(val, v)
            out[e] = val
        return out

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
        faltam = [c for c in combos if (c, analise) not in self.rodadas] if rodar_faltantes else []
        if len(faltam) > 1:                     # todas de uma vez (paralelo / fatoração reaproveitada)
            erro = next((r for r in self.rodar_varias(faltam, analise, motor) if isinstance(r, Exception)), None)
            if erro is not None:
                raise erro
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
            if str(s.get("Shape", "")) not in FORMAS_VERIFICADAS:     # analisada, mas sem verificação (aviso na leitura)
                continue
            mat = self.sap.materiais[s["Material"]]
            L = float(np.linalg.norm(self.sap.juntas[b["j"]] - self.sap.juntas[b["i"]]))
            r = func(Secao.do_sap(s), mat["E"], mat["nu"], mat["Fy"], L, por_barra[f], metodo, **opc)
            saida[f] = {"secao": b["secao"], "L": L, "razao": r.razao, "eq": r.tipo, "combo": r.combo,
                        "estacao": r.estacao, "detalhes": r.detalhes, "metodo": metodo, "norma": norma}
        return saida

    def limpar_trabalho(self):
        shutil.rmtree(self.pasta_trabalho / "trabalho", ignore_errors=True)


def _props_tensao(s: dict) -> tuple:
    """(A, S33, S22, Av2, Av3, J, t) em mm: S = menor módulo elástico; sem S na seção, I/(altura/2)."""
    def menor(*ks):
        v = [float(s[k]) for k in ks if s.get(k)]
        return min(v) if v else 0.0
    A = float(s.get("Area", 0.0) or 0.0)
    t3, t2 = float(s.get("t3", 0.0) or 0.0), float(s.get("t2", 0.0) or 0.0)
    S33 = menor("S33", "S33Top", "S33Bot") or (float(s.get("I33", 0.0) or 0.0) / (t3 / 2) if t3 else 0.0)
    S22 = menor("S22", "S22Left", "S22Right") or (float(s.get("I22", 0.0) or 0.0) / (t2 / 2) if t2 else 0.0)
    av2 = float(s.get("AS2", 0.0) or 0.0) or A
    av3 = float(s.get("AS3", 0.0) or 0.0) or A
    J = float(s.get("TorsConst", 0.0) or 0.0)
    fechado = str(s.get("Shape", "")) in ("Pipe", "Box/Tube", "Box", "Tube")
    t = (max(t3, t2) / 2) if fechado else max(float(s.get("tf", 0.0) or 0.0), float(s.get("tw", 0.0) or 0.0))
    return A, S33, S22, av2, av3, J, t
