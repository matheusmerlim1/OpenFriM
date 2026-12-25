"""Usuários simulados — medições sobre os passos gravados pelo motor (testes/usuarios/motor.py).

(a) ORDEM DE LEITURA: dentro do mesmo painel, passo seguinte ACIMA (> 12 px) ou na mesma linha mais à ESQUERDA
    = salto contra a leitura (cima→baixo, esq.→dir.); trocas de aba da faixa; idas e voltas (A → B → A) entre abas e
    entre painéis; Tab × geometria (o foco depois do Tab foi para cima/esquerda? foi para o próximo campo usado?);
    etapas usadas × fluxo esperado (geometria → seções → apoios → cargas → combinações → análise → verificação →
    relatório): nº de pares fora de ordem.
(b) Miller/Hick — opções à vista em cada decisão (> 9 = acima de 7±2); custo de Hick Σ log2(n+1).
(c) Fitts — ID = log2(D/W + 1), D = distância do alvo anterior, W = menor lado do alvo; alvos < 24 px.
(d) Doherty — ações com resposta > 400 ms.
(e) Nielsen — achados: becos sem saída, modais, erro sem caminho, digitado duas vezes, sem desfazer.
(f) cliques e teclas por projeto.
notas() dá 0–4 por heurística a partir destes números (régua no próprio código)."""
from __future__ import annotations

import math

from testes.usuarios.perfis import FLUXO_ESPERADO

SALTO_Y, SALTO_X = 12, 4
ACOES_PAINEL = ("campo", "escolher", "botao", "ok", "item_lista")
DOHERTY_MS = 400
MILLER = 9
TRIVIAIS = {"0", "1", "2", "sim", "nao", ""}


def _saltos(passos: list[dict]) -> list[dict]:
    out = []
    for a, b in zip(passos, passos[1:]):
        if a["acao"] not in ACOES_PAINEL or b["acao"] not in ACOES_PAINEL or a["painel"] != b["painel"]:
            continue
        if b["y"] < a["y"] - SALTO_Y or (abs(b["y"] - a["y"]) <= SALTO_Y and b["x"] < a["x"] - SALTO_X):
            out.append({"de": a["alvo"], "para": b["alvo"], "passo": b["n"], "painel": b["painel"],
                        "dy": b["y"] - a["y"], "dx": b["x"] - a["x"]})
    return out


def _idas_voltas(seq: list[str]) -> int:
    s = [x for i, x in enumerate(seq) if i == 0 or x != seq[i - 1]]
    return sum(1 for i in range(2, len(s)) if s[i] == s[i - 2])


def _fora_de_ordem(etapas: list[str]) -> list[tuple[str, str]]:
    ordem = {e: k for k, e in enumerate(FLUXO_ESPERADO)}
    vistas = [e for i, e in enumerate(etapas) if e in ordem and e not in etapas[:i]]
    return [(a, b) for i, a in enumerate(vistas) for b in vistas[i + 1:] if ordem[b] < ordem[a]]


def _tab(passos: list[dict]) -> dict:
    """Depois do Tab o foco foi para o próximo campo que o usuário usou? foi para cima/esquerda?"""
    coerente = invertido = total = 0
    for i, p in enumerate(passos):
        if p["acao"] != "campo" or not p.get("tab_geo"):
            continue
        total += 1
        tx, ty = p["tab_geo"][0], p["tab_geo"][1]
        if ty < p["y"] - SALTO_Y or (abs(ty - p["y"]) <= SALTO_Y and tx < p["x"] - SALTO_X):
            invertido += 1
        prox = next((q for q in passos[i + 1:] if q["acao"] in ACOES_PAINEL), None)
        if prox is not None and abs(prox["x"] - tx) < 3 and abs(prox["y"] - ty) < 3:
            coerente += 1
    return {"campos_com_tab": total, "tab_para_o_proximo_usado": coerente, "tab_para_cima_ou_esquerda": invertido}


def _digitados_duas_vezes(u) -> list[dict]:
    out = []
    for valor, usos in u._digitados.items():
        if valor in TRIVIAIS or len(usos) < 2:
            continue
        rot = {r for _, r, _ in usos}
        if len(valor) >= 3 or len(rot) < len(usos):
            out.append({"valor": valor, "usos": [{"passo": n, "campo": r, "etapa": e} for n, r, e in usos]})
    return out


def resumo(u) -> dict:
    ps = u.passos
    saltos = _saltos(ps)
    abas = [p["aba_faixa"] for p in ps]
    paineis = [p["painel"] for p in ps if p["painel"] not in ("faixa", "vista 3D")]
    decis = [p["opcoes"] for p in ps if p["opcoes"]]
    ids = [p["fitts_id"] for p in ps if p["fitts_id"]]
    lentos = [{"passo": p["n"], "alvo": p["alvo"], "t_ms": p["t_ms"]} for p in ps if p["t_ms"] > DOHERTY_MS]
    tipos: dict[str, int] = {}
    for a in u.achados:
        tipos[a["tipo"]] = tipos.get(a["tipo"], 0) + 1
    duas = _digitados_duas_vezes(u)
    return {
        "passos": len(ps), "cliques": sum(p["cliques"] for p in ps), "teclas": sum(p["teclas"] for p in ps),
        "rolagens": sum(p.get("rolagens") or 0 for p in ps),
        "ordem": {"saltos_cima_esq": len(saltos), "saltos": saltos,
                  "trocas_aba_faixa": sum(1 for p in ps if p["acao"] == "aba_faixa"),
                  "idas_voltas_abas": _idas_voltas(abas), "trocas_painel": len(
                      [1 for i in range(1, len(paineis)) if paineis[i] != paineis[i - 1]]),
                  "idas_voltas_paineis": _idas_voltas(paineis), "tab": _tab(ps),
                  "etapas": u.etapas, "etapas_fora_de_ordem": _fora_de_ordem(u.etapas),
                  "sequencia_abas": [x for i, x in enumerate(abas) if i == 0 or x != abas[i - 1]],
                  "sequencia_paineis": [x for i, x in enumerate(paineis) if i == 0 or x != paineis[i - 1]]},
        "miller": {"decisoes": len(decis), "media_opcoes": round(sum(decis) / len(decis), 1) if decis else 0,
                   "max_opcoes": max(decis or [0]), "acima_de_9": sum(1 for d in decis if d > MILLER),
                   "hick_bits": round(sum(math.log2(d + 1) for d in decis), 1)},
        "fitts": {"media_id": round(sum(ids) / len(ids), 2) if ids else 0, "max_id": max(ids or [0]),
                  "alvos_pequenos": [{"passo": p["n"], "alvo": p["alvo"], "w": p["w"], "h": p["h"]}
                                     for p in ps if min(p["w"], p["h"]) < 24 and p["acao"] != "clique_vista"],
                  "dist_total_px": round(sum(p["dist_px"] for p in ps))},
        "doherty": {"acima_400ms": len(lentos), "lentos": lentos, "max_ms": max([p["t_ms"] for p in ps] or [0]),
                    "media_ms": round(sum(p["t_ms"] for p in ps) / len(ps), 1) if ps else 0},
        "nielsen": {"achados_por_tipo": tipos, "digitado_duas_vezes": duas,
                    "modais": sum(1 for p in ps if p["acao"].startswith("dialogo")),
                    "becos": tipos.get("beco_sem_saida", 0) + tipos.get("comando_sem_caminho", 0)},
        "notas": notas(len(ps), saltos, decis, ids, lentos, tipos, duas, u),
    }


def _faixa(v: float, limites: tuple) -> int:
    """4 se v ≤ limites[0], 3 se ≤ limites[1] … 0 acima do último."""
    for k, lim in enumerate(limites):
        if v <= lim:
            return 4 - k
    return 0


def notas(n, saltos, decis, ids, lentos, tipos, duas, u) -> dict:
    """Nota 0–4 por heurística (régua: proporção de passos com problema)."""
    n = max(1, n)
    acao_painel = max(1, sum(1 for p in u.passos if p["acao"] in ACOES_PAINEL))
    erros_caminho = sum(a.get("n", 1) for a in u.achados if a["tipo"] in ("erro_de_caminho", "usou_busca"))
    return {
        "ordem_leitura": _faixa(len(saltos) / acao_painel, (0.02, 0.06, 0.12, 0.25)),
        "fluxo_etapas": _faixa(len(_fora_de_ordem(u.etapas)), (0, 1, 3, 6)),
        "miller_hick": _faixa(sum(1 for d in decis if d > MILLER) / max(1, len(decis)), (0.1, 0.25, 0.45, 0.7)),
        "fitts": _faixa(sum(ids) / max(1, len(ids)), (2.5, 3.5, 4.5, 5.5)),
        "doherty": _faixa(len(lentos) / n, (0.02, 0.05, 0.1, 0.2)),
        "nielsen_visibilidade_caminho": _faixa(erros_caminho / n, (0.02, 0.06, 0.12, 0.25)),
        "nielsen_erros": _faixa(tipos.get("erro_sem_caminho", 0) + 2 * tipos.get("beco_sem_saida", 0) +
                                tipos.get("roteiro_quebrou", 0) * 2, (0, 1, 2, 4)),
        "nielsen_controle_desfazer": _faixa(tipos.get("sem_desfazer", 0), (0, 1, 2, 4)),
        "nielsen_modais": _faixa(sum(1 for p in u.passos if p["acao"].startswith("dialogo")) / n,
                                 (0.02, 0.05, 0.1, 0.2)),
        "nielsen_memoria_redigitar": _faixa(len(duas), (0, 1, 3, 6)),
    }
