"""Editar uma carga ou fixação que já existe pelo painel de cargas (18/dez — antes era o PropertyManager antigo):
duplo clique na árvore (Força nos nós, Distribuída, Pontual, Fixação) → ler() devolve o tipo, a seleção e os
campos do painel; ao aplicar, retirar() tira a antiga e nucleo/carga_clique grava a nova (se der erro, o modelo
volta como estava)."""
from __future__ import annotations

import numpy as np

from nucleo.carga_clique import APOIO_PERSONALIZADO, COMP, DIRECOES, comprimento, vetor
from nucleo.edicao.constantes import APOIOS
from nucleo.sap.modelo_sap import GDL, CargaBarra

TIPO_DA_CHAVE = {"fixacao": "apoio", "nodal": "no", "dist": "dist", "pontual": "ponto"}


def editavel(ch) -> bool:
    """A chave da árvore é algo que o painel de cargas edita?"""
    return bool(ch) and ch[0] in TIPO_DA_CHAVE


def _direcao_de_vetor(d) -> str:
    """Vetor unitário global → direção da tela ("Gravity" antes de "-Z"); ValueError se não é um eixo global."""
    d = np.asarray(d, float)
    for k in DIRECOES:
        if np.allclose(vetor(k), d, atol=1e-9):
            return k
    raise ValueError(f"direção {np.round(d, 3).tolist()} não é um eixo global: edite pela tabela do padrão")


def ler(m, ch) -> tuple[str, list, dict]:
    """(tipo do painel, seleção, campos) da carga/fixação ch da árvore. Força só num eixo → direção + valor; mais
    de um componente → "Componentes"."""
    t = ch[0]
    if t == "fixacao":
        j = ch[1]
        r = tuple(bool(x) for x in m.restricoes.get(j, (False,) * 6))
        mu = m.atrito.get(j)
        nome = next((k for k, v in APOIOS.items() if tuple(v) == r and k != "Livre"), None)
        if mu is not None:                                    # com atrito: o que vale são as rotações
            nome = next((k for k, v in APOIOS.items() if tuple(v)[3:] == r[3:] and all(tuple(v)[:3])), None)
        par = {"apoio": nome or APOIO_PERSONALIZADO, "gdl": " ".join(g for g, x in zip(GDL, r) if x),
               "atrito": mu is not None, "mu": mu if mu is not None else 0.3,
               "chumbador": j in getattr(m, "chumbadores", {})}
        if par["chumbador"]:
            par["chumb"] = dict(m.chumbadores[j])
        return "apoio", [j], par
    p, k = ch[1], ch[2]
    pad = m.padroes[p]
    if t == "nodal":
        j, F = pad.nos[k]
        F = np.asarray(F, float)
        nz = [i for i in range(6) if abs(F[i]) > 1e-9]
        if len(nz) == 1:
            i = nz[0]
            v = F[i] / (1e3 if i < 3 else 1e6)
            eixo = "XYZ"[i % 3]
            d = "Gravity" if i == 2 and v < 0 else ("-" if v < 0 else "") + eixo
            return ("no" if i < 3 else "momento"), [j], {"padrao": p, "direcao": d, "valor": abs(v)}
        par = {"padrao": p, "direcao": COMP}
        par.update({c: F[i] / (1e3 if i < 3 else 1e6) for i, c in enumerate(("fx", "fy", "fz", "mx", "my", "mz"))})
        return "no", [j], par
    if t == "dist":
        c = pad.barras[k]
        a, b, qa, qb = c.trechos[0]
        d = _direcao_de_vetor(c.direcao)
        if d != "Gravity" and (qa or qb) and (qa if qa else qb) < 0:   # X com q < 0 → "−X" com valor positivo
            d, qa, qb = "-" + d, -qa, -qb
        L = comprimento(m, c.barra)
        par = {"padrao": p, "direcao": d, "valor": qa, "valor_fim": qb, "variavel": abs(qa - qb) > 1e-12,
               "trecho": not (a < 0.5 and abs(b - L) < 0.5), "a": a, "b": b, "reparte": "item"}
        return "dist", [c.barra], par
    if t == "pontual":
        c = pad.pontos[k]
        return "ponto", [c.barra], {"padrao": p, "direcao": _direcao_de_vetor(c.direcao), "valor": c.P / 1e3,
                                    "dist": c.dist, "medida": "abs", "reparte": "item"}
    raise ValueError(f"o painel de cargas não edita {t}")


def retirar(m, ch, sel=()) -> None:
    """Tira a carga/fixação antiga antes de gravar a editada. Distribuída com vários trechos: só o 1º sai (os outros
    ficam como cargas separadas). Fixação: o nó que saiu da seleção fica livre."""
    from nucleo.edicao.links_cargas import definir_apoio
    t = ch[0]
    if t == "fixacao":
        if ch[1] not in sel:
            definir_apoio(m, ch[1], (False,) * 6)
        return
    pad = m.padroes[ch[1]]
    if t == "nodal":
        del pad.nos[ch[2]]
    elif t == "pontual":
        del pad.pontos[ch[2]]
    elif t == "dist":
        velha = pad.barras.pop(ch[2])
        for tr in velha.trechos[1:]:
            pad.barras.append(CargaBarra(velha.barra, velha.direcao, [tr]))
    else:
        raise ValueError(f"o painel de cargas não edita {t}")
