"""Rodadas da Análise otimizada (pedido de 22/dez: "o usuário roda várias versões tentando achar qual perfil, altura
é mais otimizada para o projeto … escolhe as normas e o fator — quero 0,8 de todas as normas").

Cada variante = cópia do modelo (variaveis.copiar) + os valores dela (variaveis.aplicar) → Projeto próprio → a mesma
verificação por várias normas do Comparar normas (nucleo/comparacao.verificar_normas: combinações de cada norma,
análise de 1ª ordem, razão por barra). Nada volta para o modelo do usuário. Uma variante por vez (memória: uma cópia
do modelo de cada vez; as combinações de cada variante usam o paralelo de nucleo/paralelo, limitado a 1/6 da RAM).

resumo da variante: massa (kg), razão máxima e barra que governa por norma, atende (todas ≤ fator), maior
deslocamento (mm), maior reação (kN) e maior tensão normal nas barras (MPa, 29/dez) nas combinações verificadas,
tempo (s) e erro (se houve).
otimo(resultados, fator): a mais leve que atende todas as normas com razão ≤ fator. Sem Qt."""
from __future__ import annotations

import time

import numpy as np

from nucleo.otimizacao import variaveis as V


class Cancelado(Exception):
    """O usuário cancelou as rodadas."""


def _max_desloc_reacao(pv) -> tuple[float, float]:
    return _maximos(pv)[:2]


def _maximos(pv) -> tuple[float, float, float]:
    """(deslocamento mm, reação kN, tensão MPa) máximos nas combinações verificadas. A tensão é a "Tensão normal
    máx." da vista de resultados (Projeto.tensao_elementos: |P|/A + |M3|/S33 + |M2|/S22, como o Frame stresses
    do SAP2000), a maior de todas as barras."""
    d = r = s = 0.0
    for rod in pv.rodadas.values():
        try:
            U = pv.deslocamentos_sap(rod)[:, :3]
            if len(U):
                d = max(d, float(np.linalg.norm(U, axis=1).max()))
            for x in pv.reacoes(rod):
                r = max(r, float(np.sqrt(sum(float(x.get(k, 0) or 0) ** 2 for k in ("F1", "F2", "F3")))))
        except (ValueError, KeyError, IndexError, TypeError):
            continue
        try:
            t = pv.tensao_elementos(rod, "normal")
            if len(t):
                s = max(s, float(np.max(t)))
            s = max(s, _tensao_cascas(pv, rod))
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            continue
    return d, r, s


def _tensao_cascas(pv, rod) -> float:
    """Maior tensão normal nas cascas (face pior, nucleo.casca_tensoes), em MPa. r49: no modelo em CASCAS as barras
    viram cascas e a malha não tem elemento de barra — a "maior tensão" da Análise otimizada saía 0 em toda variante."""
    from nucleo import casca_config as CC
    if not CC.em_cascas(pv.sap):
        return 0.0
    from nucleo.casca_tensoes import cascas
    cas = cascas(pv, rod.combo, rod)
    t = None if cas is None else cas.get("normal")
    return float(np.max(t)) if t is not None and len(t) else 0.0


def resumir(m, res: dict, fator: float) -> dict:
    """Resumo de verificar_normas para a tabela da janela."""
    normas = {}
    for n, r in res["normas"].items():
        b = r.get("barras") or {}
        if not b:
            normas[n] = {"razao": None, "barra": "", "secao": "", "combo": "", "eq": "", "acima": 0}
            continue
        f, x = max(b.items(), key=lambda kv: kv[1]["razao"])
        normas[n] = {"razao": float(x["razao"]), "barra": m.nome_barra(f), "secao": x.get("secao", ""),
                     "combo": x.get("combo", ""), "eq": x.get("eq", ""),
                     "acima": sum(1 for y in b.values() if y["razao"] > fator + 1e-9)}
    com = {n: x for n, x in normas.items() if x["razao"] is not None}
    gov = max(com, key=lambda n: com[n]["razao"]) if com else None
    return {"normas": normas, "razao_max": com[gov]["razao"] if gov else None,
            "governa": (gov, com[gov]["barra"], com[gov]["secao"]) if gov else None,
            "atende": bool(com) and all(x["razao"] <= fator + 1e-9 for x in com.values())}


def rodar_variante(proj, variaveis: list[dict], valores: dict, normas: list[str], fator: float = 1.0,
                   motor: str = "interno", fonte: str = "norma", cancelar=None) -> dict:
    """Roda uma variante numa cópia do modelo e devolve o resumo (com "erro" se falhou)."""
    from nucleo.comparacao import verificar_normas
    from nucleo.projeto import Projeto
    t0 = time.time()
    m = V.copiar(proj.sap)
    out = {"valores": dict(valores), "massa": None, "normas": {}, "razao_max": None, "governa": None,
           "atende": False, "desloc": None, "reacao": None, "tensao": None, "erro": None, "avisos": []}
    pv = None
    try:
        out["avisos"] = V.aplicar(m, variaveis, valores)
        out["massa"] = V.massa(m)
        pv = Projeto(proj.arquivo, proj.pasta_trabalho, m)

        def prog(k, n, nome):
            if cancelar is not None and cancelar():
                raise Cancelado()
        res = verificar_normas(pv, normas, "1a", motor, fonte, progresso=prog)
        out.update(resumir(m, res, fator))
        out["desloc"], out["reacao"], out["tensao"] = _maximos(pv)
    except Cancelado:
        raise
    except Exception as e:  # noqa: BLE001 — uma variante que falha não para as outras
        out["erro"] = f"{type(e).__name__}: {e}"
    finally:
        if pv is not None:
            pv.limpar_trabalho()
    out["segundos"] = time.time() - t0
    return out


def atuais(variaveis: list[dict], chaves) -> dict:
    por = {v["chave"]: v for v in variaveis}
    return {k: por[k]["atual"] for k in chaves if k in por}


def lista_variantes(variaveis: list[dict], valores_por_variavel: dict, limite: int) -> list[dict]:
    """O modelo atual primeiro (referência da comparação), depois o produto das variações, sem repetir."""
    from nucleo.otimizacao.faixas import combinacoes
    base = atuais(variaveis, valores_por_variavel)
    out = [base]
    for c in combinacoes(valores_por_variavel, limite + 1):
        if c != base and len(out) < limite:
            out.append(c)
    return out


def rodar_todas(proj, variaveis: list[dict], valores_por_variavel: dict, normas: list[str], fator: float = 1.0,
                motor: str = "interno", fonte: str = "norma", limite: int = 200, progresso=None, cancelar=None,
                cada=None) -> list[dict]:
    """Todas as variantes, em sequência. progresso(k, n, eta_s); cada(k, resumo) a cada variante pronta;
    cancelar() → True para parar (devolve as já rodadas)."""
    vs = lista_variantes(variaveis, valores_por_variavel, limite)
    out, t0 = [], time.time()
    for k, val in enumerate(vs):
        if cancelar is not None and cancelar():
            break
        if progresso:
            feito = time.time() - t0
            progresso(k, len(vs), (feito / k) * (len(vs) - k) if k else None)
        try:
            r = rodar_variante(proj, variaveis, val, normas, fator, motor, fonte, cancelar)
        except Cancelado:
            break
        r["nome"] = "Atual" if k == 0 else f"V{k}"
        out.append(r)
        if cada:
            cada(k, r)
    if progresso:
        progresso(len(out), len(vs), 0.0)
    return out


def otimo(resultados: list[dict], fator: float = 1.0) -> int | None:
    """Índice da variante mais leve que atende todas as normas (razão ≤ fator); empate: menor razão."""
    boas = [(r["massa"], r["razao_max"], k) for k, r in enumerate(resultados)
            if not r.get("erro") and r.get("massa") is not None and r.get("razao_max") is not None
            and r["razao_max"] <= fator + 1e-9]
    return min(boas)[2] if boas else None


def variacao(base: dict, r: dict, chave: str) -> float | None:
    """Variação relativa (fração) de r em relação à base no campo `chave` ("massa", "desloc", "reacao",
    "razao_max", "tensao" ou "norma:<nome>")."""
    def val(x):
        if chave.startswith("norma:"):
            return (x.get("normas", {}).get(chave[6:]) or {}).get("razao")
        return x.get(chave)
    a, b = val(base), val(r)
    if a is None or b is None or abs(a) < 1e-12:
        return None
    return (b - a) / abs(a)
