"""Execução de uma malha num motor de análise (Projeto._executar) — r42 de tempo/organização: saiu de nucleo/projeto.py,
que estava com 394 linhas. Quais motores existem e o que cada um faz continua em nucleo/projeto (MOTORES, ANALISES)."""
from __future__ import annotations

from . import motor_code_aster as CA, motor_pynite as PN, opensees as O
from . import opensees_cisalhamento as CC
from .modelo import Modelo
from .projeto_rodadas import flambagem_interna as _flambagem_interna
from .sap.malha_leve import MalhaLeve
from .solver import resolver_1a_ordem, resolver_2a_ordem

def executar(proj, mod: Modelo, combo: str, analise: str, motor: str) -> tuple[list, str, list]:
    """Roda o motor na malha: (passos, log, avisos). Malha leve: 1ª ordem do interno direto nos arrays de
    cargas; outro motor/análise monta o Modelo completo. Tempo r66 (achado do casca-4): falta de memória fora do
    SuperLU (montagem da rigidez das cascas, vetores do numpy — _ArrayMemoryError "Unable to allocate …") vira
    SemMemoria, com o mesmo texto claro da fatoração."""
    from .superlu_dono import SemMemoria
    try:
        return _executar(proj, mod, combo, analise, motor)
    except SemMemoria:
        raise
    except MemoryError as e:
        raise SemMemoria(_gdl(mod)) from e


def _gdl(mod) -> int:
    """Nº de equações da malha (6 por nó; malha leve: os nós do molde)."""
    if isinstance(mod, MalhaLeve):
        mod = mod.molde["modelo"]
    return 6 * len(getattr(mod, "nos", None) or ())


def _executar(proj, mod: Modelo, combo: str, analise: str, motor: str) -> tuple[list, str, list]:
    avisos = []
    log = ""
    if isinstance(mod, MalhaLeve):
        if (motor, analise) == ("interno", "1a"):
            return [mod.resolver_1a()], log, avisos
        mod = mod.modelo()
    motor, avisos = CC.motor_para(mod, motor)      # U com centro de cisalhamento: PyNite/Code_Aster → interno
    flamb_os = analise == "flamb" and motor == "opensees"     # erros-28: a flambagem do OpenSees tem o P-Δ do link
    if motor != "interno" and analise in ("2a", "flamb") and getattr(mod, "links_kg", None) and not flamb_os:
        avisos.append(f"{motor}: o modelo tem link de mola com força axial (P-Δ do link, como o SAP2000) — 2ª ordem "
                      "e flambagem rodadas no solver interno")       # erros-27: link até o chão (mod.molas)
        motor = "interno"
    if motor == "opensees":
        trab = proj.pasta_calculo
        passos = O.rodar(mod, analise, trab, proj._seguro(combo), secoes_sap=proj.sap.secoes)
        arq_log = trab / f"{proj._seguro(combo)} - {analise}.log"
        log = arq_log.read_text(encoding="utf-8", errors="replace") if arq_log.exists() else ""
        # já lidos; a inelástica deixa ~0,5 GB de texto
        for ext in (".out", ".out.K", ".out.d", ".out.r", ".out.e", ".tcl", ".log"):
            (trab / f"{proj._seguro(combo)} - {analise}{ext}").unlink(missing_ok=True)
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
        passos, log = CA.rodar(mod, analise, proj.pasta_calculo / f"{proj._seguro(combo)} - {analise} - aster")
        if analise == "flamb":
            avisos.append("Code_Aster: a rigidez geométrica inclui os momentos fletores (flambagem lateral com "
                          "torção, sem empenamento) — pode dar fator menor que o solver interno, que usa só o "
                          "esforço normal")
    else:
        raise ValueError(motor)
    return passos, log, avisos
