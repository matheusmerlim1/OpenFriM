"""Projeto aberto na interface: modelo SAP2000 (.$2k) → malha de cálculo → OpenSees → esforços no padrão SAP2000 →
verificação AISC 360-16. Sem Qt: tudo aqui é testável sozinho.

Coordenadas: a malha de cálculo segue a convenção MASTAN2 (Y vertical); para a tela tudo volta ao SAP2000 (Z vertical)
com `para_sap()`.
"""
from __future__ import annotations

import atexit
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import cache_disco as CD, motor_code_aster as CA, motor_pynite as PN, opensees as O, pasta_trabalho as PT
from . import opensees_cisalhamento as CC
from .conversor_sap import ler_sap
from .modelo import Modelo, Resultados
from .normas import NORMAS, metodo_do_modelo, norma_do_modelo, opcoes_do_modelo
from .sap.mastan_cargas import malha as malha_reaproveitada
from .projeto_rodadas import com_pronto, flambagem_interna as _flambagem_interna, ordenar as ordenar_rodadas
from .projeto_rodadas import rodar_varias
from .projeto_resultados import ResultadosSAP
from .normas.lote import combo_da_rodada, verificar_modelo
from .sap.malha_leve import MalhaLeve, completo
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
class Projeto(ResultadosSAP):
    arquivo: Path
    pasta_trabalho: Path
    sap: object = None
    _malhas: dict = field(default_factory=dict)
    _moldes: list = field(default_factory=list)        # malhas reaproveitadas entre combinações (sap/mastan_cargas)
    _cargas: dict = field(default_factory=dict)        # cargas por padrão (mastan_cargas.cargas_da_combinacao)
    rodadas: dict = field(default_factory=dict)        # (combo, analise) → Rodada
    _calc: Path | None = None                          # temporários das análises (pasta_calculo)
    _vivos: dict = field(default_factory=dict)         # padrões vivos em 1ª ordem (normas/sobrecarga_alternada)

    @classmethod
    def abrir(cls, arquivo: str | Path, pasta_trabalho: str | Path | None = None, progresso=None) -> "Projeto":
        """Lê o modelo. progresso(k, n, etapa): barra de progresso da janela (opcional)."""
        arquivo = Path(arquivo).resolve()          # caminho relativo quebrava o OpenSees (roda em outra pasta)
        pasta = Path(pasta_trabalho).resolve() if pasta_trabalho else PT.padrao(arquivo)   # não cria nada
        return cls(arquivo, pasta, ler_sap(arquivo) if progresso is None else ler_sap(arquivo, progresso=progresso))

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
                self.pasta_trabalho = PT.padrao(arquivo)
            self.arquivo = arquivo
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        return escrever_s2k(self.sap, self.arquivo)

    def atualizar(self):
        """Depois de editar o modelo: descarta malhas e resultados (ficaram velhos) — menos quando a edição foi só no
        que a verificação lê (norma, preferências do aço, marca "Verificar aço": nucleo.assinatura_analise, r41)."""
        from . import assinatura_analise as AA
        if (self.rodadas or self._malhas) and AA.mesma(self):
            return
        self.__dict__.pop(AA.CHAVE, None)
        from .saida_sap import limpar as limpar_estacoes
        from .solver_lote import aparar
        limpar_estacoes()
        self.__dict__["_versao"] = self.__dict__.get("_versao", 0) + 1    # flamb. em 2º plano (flambagem_fundo)
        self._malhas.clear()
        self.__dict__.pop("_completos", None)
        self.__dict__["_moldes_conferir"] = True        # r28: os moldes ficam se só as cargas mudaram (_entrada)
        self._cargas.clear()
        self.rodadas.clear()
        self._vivos.clear()
        self.__dict__.pop("_sup_vivos", None)          # padrões vivos da superposição (nucleo.superposicao)
        self.__dict__.pop("_geometrias", None)
        self.__dict__.pop("_geometrias_malha", None)
        aparar()                                     # rigidez/fatoração por conteúdo: carga mudou, servem (r28)

    # ---- modelo ------------------------------------------------------------------------------------------------
    @property
    def combos(self) -> list[str]:
        from .conversor_sap import combos_analisaveis
        return combos_analisaveis(self.sap) or list(self.sap.padroes)

    def combos_aco(self) -> list[str]:
        todas = self.combos                    # uma vez (antes: refeita para cada combinação — 18/dez)
        c = [k for k, d in self.sap.combos.items() if d.get("aco") == "Strength" and k in todas]
        return c or todas

    def _entrada(self, combo: str) -> tuple:
        """(Modelo ou MalhaLeve, mapa) guardado da combinação. Combinações com os mesmos pontos de carga usam a malha
        de uma já montada com outras cargas (nucleo.sap.mastan_cargas; malha leve = só as cargas, nucleo.sap.
        malha_leve). Sem nenhuma malha guardada (atualizar() ou _malhas esvaziado depois de editar o modelo) os
        moldes também saem — menos depois de atualizar() com o modelo igual fora das cargas (r28: mudar uma
        carga não remonta a malha; mastan_cargas.assinatura_estrutural, a do modelo quando os moldes foram
        feitos)."""
        if combo not in self._malhas:
            if not self._malhas:
                from .assinatura_analise import marcar
                from .sap.mastan_cargas import assinatura_estrutural
                marcar(self)                            # r41: a análise destas malhas (atualizar compara)
                conferir = self.__dict__.pop("_moldes_conferir", False)
                sig = assinatura_estrutural(self.sap)
                if not (conferir and self._moldes and sig is not None and sig == self.__dict__.get("_moldes_sig")):
                    self._moldes.clear()
                for _, _, mo in self._moldes:            # o que a malha leve guardou das cargas velhas sai
                    mo.pop("_leve", None)
                self.__dict__["_moldes_sig"] = sig
                self._cargas.clear()
            self._malhas[combo] = malha_reaproveitada(self.sap, combo, self._moldes, leve=True, cache=self._cargas)
        return self._malhas[combo]

    def malha(self, combo: str, guardar: bool = True) -> tuple[Modelo, dict]:
        """Malha de cálculo da combinação (Modelo completo, guardado; o mapa é o mesmo objeto de mapa()). r36: o
        completo fica ao lado (_completos, pela malha leve de que saiu) e _entrada continua com a malha leve — antes
        a trocava pelo completo e, depois de uma 2ª ordem, a 1ª ordem do Verificar norma não ia mais em lote
        (OpenSees em lote, superposição): 40 processos do OpenSees no andaime. guardar=False (flambagem do interno):
        o completo não fica guardado — eram ~33 MB por combinação no galpão de 16 mil elementos, 1,7 GB com 50."""
        mod, mapa = self._entrada(combo)
        if not isinstance(mod, MalhaLeve):
            return mod, mapa
        feito = self.__dict__.setdefault("_completos", {}).get(combo)
        if not guardar and (feito is None or feito[0] is not mod):   # r37: um de uso único (flambagem em lote)
            return mod.modelo(guardar=False), mapa
        if feito is None or feito[0] is not mod:
            feito = self._completos[combo] = (mod, mod.modelo())
        return feito[1], mapa

    def mapa(self, combo: str) -> dict:
        """Mapa SAP → malha da combinação, sem montar o Modelo completo."""
        return self._entrada(combo)[1]

    def malha_geo(self, combo: str) -> Modelo:
        """Modelo com a geometria da malha da combinação (nós, elementos, seções, apoios) — as cargas podem ser de
        outra combinação (malha leve: o molde)."""
        mod = self._entrada(combo)[0]
        return mod.geometria() if isinstance(mod, MalhaLeve) else mod

    def para_sap(self, combo: str, xyz_mastan: np.ndarray) -> np.ndarray:
        """Coordenadas da malha (MASTAN2, Y vertical, transladadas) → SAP2000 (Z vertical)."""
        o = np.asarray(self.mapa(combo)["origem"])
        p = np.asarray(xyz_mastan, float) + o
        return np.column_stack([p[:, 0], -p[:, 2], p[:, 1]])

    def geometria(self, combo: str | None = None) -> dict:
        """Nós (SAP), elementos (pares de índices 0-based), barra SAP de cada elemento, seção, apoios (guardada por
        malha: nucleo/geometria_malha)."""
        from .geometria_malha import geometria
        return geometria(self, combo or self.combos[0])

    def cascas(self, combo: str, rod: Rodada | None = None, passo: int = -1) -> dict | None:
        """Elementos de casca da malha (nucleo/areas.py): quads (índices 0-based nos pontos de geometria()), área de
        origem e, com rodada, tensões no centro (MPa): von Mises máx. (topo/fundo), normal máx., σ11, σ22, σ12 de
        membrana e momentos (N·mm/mm). None = modelo sem casca."""
        mod = self.malha_geo(combo)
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
        mod = self.malha_geo(self.combos[0])
        return (f"{self.arquivo.name}: {len(m.juntas)} juntas, {len(m.barras)} barras, {len(m.secoes)} seções, "
                f"{len(m.combos)} combinações — malha de cálculo {len(mod.nos)} nós / {len(mod.barras)} elementos")

    # ---- análise -----------------------------------------------------------------------------------------------
    @CD.com_cache_rodada          # memória de novo: a rodada guardada em disco (nucleo/cache_disco)
    def rodar(self, combo: str, analise: str, motor: str = "opensees", pronto: tuple | None = None) -> Rodada:
        """motor = "opensees" (OpenSees.exe), "interno" (solver próprio), "pynite" (PyNiteFEA: 1a e 2a) ou
        "code_aster" (run_aster instalado pelo usuário: 1a, 2a e flamb) — ver MOTORES / ANALISES_MOTOR. pronto =
        (passos, log) da 1ª ordem da malha da combinação já rodada (OpenSees em lote, nucleo/opensees_lote): vale
        para a 1ª rodada da malha sem mudança (cabos/cintas esticados); as outras rodam no motor."""
        from . import atrito as AT, cabos as CB, cintas as CI, equilibrio as EQ, so_tracao as ST
        leve = (motor, analise) == ("interno", "1a") or pronto is not None
        mod, mapa = self._entrada(combo) if leve else self.malha(combo, (motor, analise) != ("interno", "flamb"))
        avisos = list(mapa.get("avisos", []))
        t, aps = time.time(), AT.apoios(self.sap, mapa)
        estados = {}
        executar = self._executar if pronto is None else com_pronto(self._executar, mod, pronto)
        executar_motor = CI.envolver(CB.envolver(executar, CB.elementos(self.sap, mapa)), self.sap, mapa)  # só tração
        if not aps:
            passos, log, extra = executar_motor(mod, combo, analise, motor)
            avisos += extra
        else:                                   # apoio com atrito: estado de contato iterado por fora do motor
            mod, saida = completo(mod), {}

            def rodar_estado(md, an="1a" if analise in ("1a", "flamb", "inel") else analise):
                p, saida["log"], saida["avisos"] = executar_motor(md, combo, an, motor)
                return p
            passos, extra = AT.resolver(mod, aps, rodar_estado)
            estados = getattr(passos[-1], "atrito", {})
            if analise in ("flamb", "inel"):    # estados da 1ª ordem; a análise pedida roda com eles
                passos, saida["log"], saida["avisos"] = executar_motor(AT._modelo(mod, aps), combo, analise, motor)
                fim = ("flambagem" if analise == "flamb" else
                       "análise inelástica (forças de atrito crescem com o fator de carga)")
                extra.append("Atrito: estado dos apoios (preso, deslizando, levantado) e forças de atrito da 1ª ordem "
                             "elástica, mantidos na " + fim)
            log = saida.get("log", "")
            avisos += saida.get("avisos", []) + extra
        avisos += avisos_solver(passos, mapa, combo)   # mecanismo travado, 2ª ordem acima da crítica (solver interno)
        avisos += [] if aps else EQ.avisos(mod, passos, analise, combo)   # ΣR = ΣF (nucleo/equilibrio)
        rod = Rodada(combo, analise, motor, passos, time.time() - t, log,
                     avisos + ST.avisos(self.sap, mapa, passos, analise))   # linga comprimida
        rod.atrito = estados if aps else {}
        self.rodadas[(combo, analise)] = rod
        ordenar_rodadas(self)                   # na ordem do modelo (nucleo/projeto_rodadas.ordem)
        return rod

    def rodar_varias(self, combos: list[str], analise: str, motor: str = "opensees", progresso=None) -> list:
        """Várias combinações (em paralelo quando cabe, nucleo/projeto_rodadas): [Rodada ou exceção], na ordem."""
        return rodar_varias(self, combos, analise, motor, progresso)

    def _executar(self, mod: Modelo, combo: str, analise: str, motor: str) -> tuple[list, str, list]:
        """Roda o motor na malha: (passos, log, avisos). Malha leve: 1ª ordem do interno direto nos arrays de
        cargas; outro motor/análise monta o Modelo completo."""
        avisos = []
        log = ""
        if isinstance(mod, MalhaLeve):
            if (motor, analise) == ("interno", "1a"):
                return [mod.resolver_1a()], log, avisos
            mod = mod.modelo()
        motor, avisos = CC.motor_para(mod, motor)      # U com centro de cisalhamento: PyNite/Code_Aster → interno
        if motor == "opensees":
            trab = self.pasta_calculo
            passos = O.rodar(mod, analise, trab, self._seguro(combo), secoes_sap=self.sap.secoes)
            arq_log = trab / f"{self._seguro(combo)} - {analise}.log"
            log = arq_log.read_text(encoding="utf-8", errors="replace") if arq_log.exists() else ""
            # já lidos; a inelástica deixa ~0,5 GB de texto
            for ext in (".out", ".out.K", ".out.d", ".out.r", ".out.e", ".tcl", ".log"):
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
            passos, log = CA.rodar(mod, analise, self.pasta_calculo / f"{self._seguro(combo)} - {analise} - aster")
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

    # ---- norma -------------------------------------------------------------------------------------------------
    @CD.com_cache_verificacao
    def verificar_aisc(self, analise: str = "1a", rodar_faltantes: bool = True, motor: str = "opensees",
                       progresso=None, norma: str | None = None, metodo: str | None = None,
                       combos: list[str] | None = None, opcoes: dict | None = None) -> dict:
        """Razão de cada barra pela norma escolhida no modelo (aba Norma: AISC 360-16/-22, NBR 8800, AISC ASD 89,
        API RP 2A-WSD, DNV-OS-C101), com as combinações marcadas para verificação do aço. norma/metodo/combos/opcoes
        explícitos = outra norma sem mexer no modelo (comparação entre normas)."""
        combos = self.combos_aco() if combos is None else combos
        norma = norma or norma_do_modelo(self.sap)
        if not metodo:
            metodo = metodo_do_modelo(self.sap) if norma == norma_do_modelo(self.sap) else NORMAS[norma]["metodos"][0]
        opc = opcoes_do_modelo(self.sap) if opcoes is None else opcoes
        faltam = [c for c in combos if (c, analise) not in self.rodadas] if rodar_faltantes else []
        if len(faltam) > 1:                     # todas de uma vez (paralelo / fatoração reaproveitada)
            erro = next((r for r in self.rodar_varias(faltam, analise, motor) if isinstance(r, Exception)), None)
            if erro is not None:
                raise erro
        dados = []
        for k, c in enumerate(combos):
            rod = self.rodadas.get((c, analise))
            if rod is None:
                if not rodar_faltantes:
                    continue
                rod = self.rodar(c, analise, motor)
            if progresso:
                progresso(k + 1, len(combos), c)
            dados.append(combo_da_rodada(self, rod))
        from .normas import sobrecarga_alternada as SA     # 2º conjunto das vigas, como o SAP2000 (20/dez)
        from .normas.kl_global import preparar_opcoes
        extra = SA.combos(self, dados, norma, motor)
        opc = preparar_opcoes(self, dados, extra, opc)      # KL pela flambagem global (opção, 20/dez)
        res = verificar_modelo(self.sap, dados + extra, norma, metodo, opc)
        SA.desmarcar(res, SA.fator(self.sap))
        for f, r in res.items():
            if opc.get("kl_avisos") and r.get("combo") and "kl_global" not in (r.get("detalhes") or {}):
                r["aviso_kl"] = "; ".join(opc["kl_avisos"])
        return res

    @property
    def pasta_calculo(self) -> Path:
        """Temporários dos motores (scripts, saídas): pasta temporária do sistema, apagada em limpar_trabalho e ao sair.
        Antes era "<projeto> - opensees/trabalho", criada ao lado do arquivo do usuário a cada análise (18/dez)."""
        if self._calc is None:
            self._calc = Path(tempfile.mkdtemp(prefix="openfrim-calculo-"))
            atexit.register(shutil.rmtree, self._calc, True)
        return self._calc

    def limpar_trabalho(self):
        if self._calc is not None:
            shutil.rmtree(self._calc, ignore_errors=True)


def avisos_solver(passos: list, mapa: dict, combo: str = "") -> list[str]:
    """Avisos do solver interno: GDL de mecanismo sem carga travados (nucleo/mecanismos), com os nomes das juntas
    do modelo (nó interno da malha quando não é junta), e 2ª ordem acima da carga crítica (nucleo/inercia)."""
    from .inercia import aviso as aviso_inercia
    from .mecanismos import aviso
    t = sorted({i for p in passos for i in getattr(p, "travados", None) or []})
    nomes = {n: str(j) for j, n in (mapa.get("juntas") or {}).items()}
    neg = max((getattr(p, "negativos", None) or 0 for p in passos), default=0)
    return aviso(t, lambda n: nomes.get(n, f"nó interno {n}")) + aviso_inercia(neg, combo)
