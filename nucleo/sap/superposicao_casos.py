"""Combinação que soma caso NÃO LINEAR com outros casos, como o SAP2000 — caça erros-43.

No SAP2000 a combinação Linear Add SOMA OS RESULTADOS de cada caso, cada um analisado por si: o caso não linear
(NonStatic: limites de tração/compressão, P-Δ) roda sozinho, com as próprias cargas e fator 1, e o resultado é
multiplicado pelo fator da combinação; os casos lineares entram com o resultado linear (1ª ordem). Antes a
combinação rodava numa análise só, com as cargas somadas (aviso desde o erros-42): 2–6 % nos esforços e reações e
até 6 % nos deslocamentos na torre de testes/bateria_sap_erros42 (CB = 1 × NL + 1 × LV), mais com P-Δ e fatores.

Aqui, na MESMA malha da combinação (o molde da malha leve, que tem os cortes de todas as cargas): uma parte por caso
não linear (análise escolhida: 1ª ordem com os limites ou P-Δ) e uma parte com todos os lineares (1ª ordem); passo
final de cada uma × fator, somados num passo só. Só quando muda algo: análise 1ª/2ª ordem, combinação com caso não
linear e (outro caso ou fator ≠ 1) e (2ª ordem ou barra com limite). Combinação só de casos lineares, flambagem,
inelástica, apoio com atrito e malha sem molde (montagem completa) ficam como antes."""
from __future__ import annotations

import numpy as np

ANALISES = ("1a", "2a")
CAMPOS = ("desloc", "reacoes", "esforcos", "bimomento")


def partes(m, combo: str) -> tuple[list, list]:
    """([(caso não linear, fator)], [(caso linear, fator)]) da combinação (combinações dentro abertas)."""
    from nucleo.sap.limites_barra import _casos, nao_linear
    cs: dict = {}
    for c, f in _casos(m, combo):
        cs[c] = cs.get(c, 0.0) + f
    nl = [(c, f) for c, f in cs.items() if f and nao_linear(m, c)]
    return nl, [(c, f) for c, f in cs.items() if f and (c, f) not in nl]


def precisa(m, combo: str, analise: str) -> bool:
    """A combinação precisa da soma dos resultados (senão a análise única dá o mesmo)."""
    from nucleo.sap.limites_barra import barras
    if analise not in ANALISES or combo not in getattr(m, "combos", {}):
        return False
    nl, lin = partes(m, combo)
    if not nl or (len(nl) == 1 and not lin and abs(nl[0][1] - 1.0) < 1e-12):
        return False
    return analise == "2a" or bool(barras(m))


def _parte(leve, casos: list, titulo: str, completo: bool):
    """Malha da combinação com só as cargas destes casos (MalhaLeve, ou o Modelo completo dela)."""
    from nucleo.sap.malha_leve import MalhaLeve
    from nucleo.sap.mastan_cargas import cargas_da_combinacao
    from nucleo.sap.modelo_sap import expandir
    sap = leve.molde["sap"]
    lst = [x for c, f in casos for x in expandir(sap, c, f)]
    ml = MalhaLeve(leve.molde, cargas_da_combinacao(sap, lst), dict(leve.mapa), titulo)
    return ml.modelo(guardar=False) if completo else ml


def somar(finais: list) -> object:
    """Resultados = Σ fator × passo final de cada parte (o tipo e o fator de carga do 1º não linear)."""
    from nucleo.modelo import Resultados
    base = finais[0][0]
    fc = [r.fator_carga for r, _ in finais if r.fator_carga is not None]
    out = Resultados(base.tipo, min(fc) if fc else None)
    for k in CAMPOS:
        vs = [(getattr(r, k), f) for r, f in finais]
        if all(v is not None for v, _ in vs):
            setattr(out, k, sum(f * np.asarray(v, float) for v, f in vs))
    return out


def envolver(para, m, combo: str, leve):
    """para(nome) → executar(modelo, combo, analise, motor) com cabos/cintas/limites do caso `nome`. Devolve o
    executar da combinação: soma dos resultados das partes quando precisa; senão o de antes."""
    from nucleo.sap.malha_leve import MalhaLeve

    def executar(md, cb, analise, motor):
        if not isinstance(leve, MalhaLeve) or not precisa(m, combo, analise) or leve.molde["modelo"].cascas:
            return para(combo)(md, cb, analise, motor)
        nl, lin = partes(m, combo)
        completo = not isinstance(md, MalhaLeve)
        finais, logs, avisos = [], [], []
        grupos = [(c, f, [(c, 1.0)], analise) for c, f in nl] + ([(None, 1.0, lin, "1a")] if lin else [])
        for c, f, casos, an in grupos:
            nome = c if c is not None else f"{combo}~lin"
            passos, log, av = para(nome)(_parte(leve, casos, f"{leve.titulo} [{nome}]", completo),
                                         f"{cb} ({nome})", an, motor)
            finais.append((passos[-1], f))
            logs.append(log or "")
            avisos += [a for a in av if a not in avisos]
        nomes = ", ".join(c for c, _ in nl)
        avisos.append(f"Combinação {combo}: resultados de cada caso somados, como o SAP2000 (não linear: {nomes}; "
                      "casos lineares em 1ª ordem)" if lin else
                      f"Combinação {combo}: resultados de cada caso somados, como o SAP2000 (não linear: {nomes})")
        return [somar(finais)], "\n".join(x for x in logs if x), avisos
    return executar
