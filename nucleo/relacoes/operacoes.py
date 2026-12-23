"""Operações: resolver, adicionar/remover relações e cotas, valores e possibilidades."""
from __future__ import annotations
import math
import numpy as np
from nucleo.relacoes.constantes import COTAS, RELACOES, TOL
from nucleo.relacoes.sistema import Sistema
from nucleo.relacoes.residuos import _cross2, _todas_existem, _u
from nucleo.relacoes.referencias import base_de, coord, eh_ponto, entidade, garantir, raio


def limpar_referencias(e: dict) -> int:
    """Tira relações e cotas que apontam para entidades que não existem mais. Devolve quantas saíram."""
    garantir(e)
    n0 = len(e["relacoes"]) + len(e["cotas"])
    e["relacoes"] = [r for r in e["relacoes"] if _todas_existem(e, r["refs"])]
    e["cotas"] = [c for c in e["cotas"] if _todas_existem(e, c["refs"])]
    return n0 - len(e["relacoes"]) - len(e["cotas"])


def resolver(m, fixar: dict | None = None, pesos_pontos: dict | None = None) -> list:
    """Resolve o esboço inteiro e grava. fixar {ponto 3D antigo: novo} (arrasto); pesos_pontos {ponto: peso} (âncora).
    ValueError se não houver solução (o esboço não muda)."""
    S = Sistema(m)
    fx = {}
    for antigo, novo in (fixar or {}).items():
        g = S.grupo_em(antigo)
        if g is not None:
            fx[g] = novo
    if fx:
        S = Sistema(m, fx)
    pesos = {}
    for q, w in (pesos_pontos or {}).items():
        g = S.grupo_em(q)
        if g is not None:
            pesos[g] = w
    if not S.resolver(pesos):
        raise ValueError("as relações e cotas não podem ser cumpridas juntas (superdefinido/conflito)")
    return S.aplicar()


def _testar_e_gravar(m, lista: str, item: dict, ancoras=None) -> dict:
    """Acrescenta a relação/cota, resolve; recusa (e desfaz) se conflitar ou se não acrescentar nada (redundante)."""
    import copy
    e = garantir(m.esboco)
    if not _todas_existem(e, item["refs"]):
        raise ValueError("entidade inexistente na seleção")
    copia = copy.deepcopy(e)
    gl_antes = Sistema(m).estado()["gl"]
    e[lista].append(item)
    try:
        S = Sistema(m)
        fixos = {}
        for q in (ancoras or {}):                       # âncora = ponto que fica parado nesta operação
            g = S.grupo_em(q)
            if g is not None:
                fixos[g] = S.X[g].copy()
        if fixos:
            S = Sistema(m, fixos)
        if not S.resolver():
            raise ValueError("conflita com as relações/cotas que já existem (ficaria superdefinido)")
        andou = S.aplicar()
        if not andou and lista == "relacoes" and Sistema(m).estado()["gl"] >= gl_antes and item["tipo"] != "fixa":
            raise ValueError("redundante: o esboço já cumpre essa relação por outras relações/cotas")
    except Exception:
        m.esboco.clear()
        m.esboco.update(copia)
        raise
    _mover_nos(m, andou)
    return item


def _mover_nos(m, andou):
    """Nós do modelo que estavam num ponto que andou vão junto (barras acompanham)."""
    for q0, q1 in andou:
        for j, q in m.juntas.items():
            if np.linalg.norm(q - q0) <= TOL:
                m.juntas[j] = q1.copy()


def adicionar_relacao(m, tipo: str, refs: list[str], base=None, **extra) -> dict:
    if tipo not in RELACOES:
        raise ValueError(f"relação desconhecida: {tipo}")
    e = garantir(m.esboco)
    if tipo not in relacoes_possiveis(m, refs):
        raise ValueError(f"{RELACOES[tipo]} não se aplica a essa seleção ({', '.join(refs)})")
    if len(refs) >= 3 and tipo in VARIAS_LINHAS:
        return _em_varias_linhas(m, tipo, refs, base, extra)
    if tipo in ("horizontal", "vertical", "paralela", "colinear", "simetrica", "tangente") and base is None:
        base = base_de(m, refs[0].split(".")[0]) or next((base_de(m, r.split(".")[0]) for r in refs[1:]
                                                          if base_de(m, r.split(".")[0]) is not None), None)
        if base is None and tipo in ("horizontal", "vertical"):
            raise ValueError("horizontal/vertical precisam de um plano — no esboço 3D use Ao longo de X/Y/Z")
    item = {"tipo": tipo, "refs": list(refs), "base": None if base is None else [np.asarray(x, float) for x in base]}
    item.update(extra)
    if tipo == "fixa" and refs[0][0] == "L" and "." not in refs[0]:     # linha fixa: as pontas deslizam nela (SW)
        ln = entidade(e, refs[0])
        item["linha"] = [np.asarray(ln["a"], float).copy(), np.asarray(ln["b"], float).copy()]
    if tipo == "tangente" and all(r[0] == "A" for r in refs):
        a, b = entidade(e, refs[0]), entidade(e, refs[1])
        dc = np.linalg.norm(np.asarray(a["c"]) - np.asarray(b["c"]))
        item["modo"] = "externa" if abs(dc - raio(a) - raio(b)) <= abs(dc - abs(raio(a) - raio(b))) else "interna"
    for r in e["relacoes"]:
        if r["tipo"] == tipo and sorted(r["refs"]) == sorted(refs):
            raise ValueError("essa relação já existe")
    return _testar_e_gravar(m, "relacoes", item)


# 3+ linhas (SOLIDWORKS): as de uma linha valem para cada uma; as de duas ligam a 1ª a cada uma das outras
SO_UMA = ("horizontal", "vertical", "ao_longo_x", "ao_longo_y", "ao_longo_z")
VARIAS_LINHAS = SO_UMA + ("colinear", "paralela", "igual")


def _em_varias_linhas(m, tipo, refs, base, extra) -> dict:
    """Igual/paralela/colinear/H/V/ao longo em 3+ linhas: uma relação por linha (ou por par com a 1ª). O que já
    vale (existe ou é redundante) é pulado; conflito desfaz tudo. Devolve a última gravada."""
    import copy
    e = garantir(m.esboco)
    antes = copy.deepcopy(e)
    grupos = [[r] for r in refs] if tipo in SO_UMA else [[refs[0], r] for r in refs[1:]]
    feito = None
    for g in grupos:
        try:
            feito = adicionar_relacao(m, tipo, g, base, **extra)
        except ValueError as ex:
            if "já existe" in str(ex) or "redundante" in str(ex):
                continue
            m.esboco.clear()
            m.esboco.update(antes)
            raise
    if feito is None:
        raise ValueError("redundante: as linhas já cumprem essa relação")
    return feito


def remover_relacao(m, k: int) -> dict:
    return garantir(m.esboco)["relacoes"].pop(k)


def remover_cota(m, k: int) -> dict:
    return garantir(m.esboco)["cotas"].pop(k)


def adicionar_cota(m, tipo: str, refs: list[str], valor: float, base=None, ancoras: dict | None = None,
                   alvo: float | None = None, pos=None) -> dict:
    """Cota de comando: grava e resolve (o que estiver nas âncoras anda o mínimo). Troca a cota igual que já existir."""
    if tipo not in COTAS:
        raise ValueError(f"cota desconhecida: {tipo}")
    e = garantir(m.esboco)
    if tipo in ("angulo", "angulo_eixo", "distancia_h", "distancia_v") and base is None:
        base = next((base_de(m, r.split(".")[0]) for r in refs if r != "O" and base_de(m, r.split(".")[0]) is not None),
                    None)
        if base is None:
            raise ValueError("cota de ângulo/horizontal/vertical precisa de um plano")
    if tipo not in ("angulo", "angulo_eixo") and valor <= 0:
        raise ValueError("o valor da cota tem de ser positivo")
    item = {"tipo": tipo, "refs": list(refs), "valor": float(valor),
            "base": None if base is None else [np.asarray(x, float) for x in base]}
    if tipo in ("angulo", "angulo_eixo"):
        item["alvo"] = float(valor) if alvo is None else float(alvo)
    velha = next((c for c in e["cotas"] if c["tipo"] == tipo and c["refs"] == list(refs)), None)
    if pos is not None:                                    # onde a cota foi colocada na tela (3D); mudar o valor mantém
        item["pos"] = np.asarray(pos, float)
    elif velha is not None and velha.get("pos") is not None:
        item["pos"] = velha["pos"]
    e["cotas"] = [c for c in e["cotas"] if not (c["tipo"] == tipo and c["refs"] == list(refs))]
    return _testar_e_gravar(m, "cotas", item, ancoras)


def alvo_angulo(m, refs: list[str], graus: float, base) -> float:
    """Ângulo (com sinal, graus) mais perto do atual entre ±θ e ±(180 − θ) — as linhas não têm sentido."""
    e = m.esboco
    u, v = np.asarray(base[1]), np.asarray(base[2])
    if len(refs) == 1:
        d = coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")
        atual = math.degrees(math.atan2(d @ v, d @ u))
        cands = [graus, graus - 180, graus + 180, -graus, 180 - graus, -180 - graus]
    else:
        d1 = coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")
        d2 = coord(e, refs[1] + ".b") - coord(e, refs[1] + ".a")
        atual = math.degrees(math.atan2(_cross2(d1, d2, u, v), d1 @ d2))
        cands = [graus, -graus, 180 - graus, graus - 180]
    return min(cands, key=lambda c: abs((c - atual + 180) % 360 - 180))


def valor_atual(m, tipo: str, refs: list[str], base=None) -> float:
    e = garantir(m.esboco)
    P = [coord(e, r) for r in refs] if all(eh_ponto(r) for r in refs) else None
    if tipo == "comprimento":
        return float(np.linalg.norm(coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")))
    if tipo == "distancia":
        return float(np.linalg.norm(P[1] - P[0]))
    if tipo in ("distancia_h", "distancia_v"):
        return float(abs((P[1] - P[0]) @ np.asarray(base[1 if tipo == "distancia_h" else 2])))
    if tipo in ("distancia_ponto_linha", "distancia_linhas"):
        p, ln = (refs[0], refs[1]) if tipo == "distancia_ponto_linha" else (refs[1] + ".a", refs[0])
        if not eh_ponto(p):
            p, ln = ln, p
        a, b = coord(e, ln + ".a"), coord(e, ln + ".b")
        return float(np.linalg.norm(np.cross(coord(e, p) - a, _u(b - a))))
    if tipo in ("raio", "diametro"):
        return raio(entidade(e, refs[0])) * (1 if tipo == "raio" else 2)
    if tipo == "angulo":
        u, v = np.asarray(base[1]), np.asarray(base[2])
        d1 = coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")
        d2 = coord(e, refs[1] + ".b") - coord(e, refs[1] + ".a")
        a = abs(math.degrees(math.atan2(_cross2(d1, d2, u, v), d1 @ d2)))
        return min(a, 180 - a) if a > 90 else a
    if tipo == "angulo_eixo":
        u, v = np.asarray(base[1]), np.asarray(base[2])
        d = coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")
        return math.degrees(math.atan2(d @ v, d @ u)) % 180.0
    raise ValueError(tipo)


def cotas_possiveis(m, refs: list[str]) -> list[str]:
    """Cotas inteligentes para a seleção (1 ou 2 entidades), na ordem em que o SOLIDWORKS as oferece."""
    e = garantir(m.esboco)
    tipos = [r[0] if not eh_ponto(r) else "p" for r in refs]
    if tipos == ["L"]:
        return ["comprimento", "angulo_eixo"]
    if tipos == ["A"]:
        return ["raio", "diametro"]
    if tipos == ["p", "p"]:
        return ["distancia", "distancia_h", "distancia_v"]
    if sorted(tipos) == ["L", "p"]:
        return ["distancia_ponto_linha"]
    if tipos == ["L", "L"]:
        d1 = coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")
        d2 = coord(e, refs[1] + ".b") - coord(e, refs[1] + ".a")
        par = np.linalg.norm(np.cross(_u(d1), _u(d2))) < 1e-6
        return ["distancia_linhas"] if par else ["angulo"]
    if sorted(tipos) == ["A", "p"] or tipos == ["A", "A"]:
        return ["distancia"]
    return []


def relacoes_possiveis(m, refs: list[str]) -> list[str]:
    """Relações que se aplicam à seleção (o SOLIDWORKS só mostra essas no PropertyManager Adicionar relações)."""
    e = garantir(m.esboco)
    if not refs or not _todas_existem(e, refs):
        return []
    tipos = ["p" if eh_ponto(r) else r[0] for r in refs]
    n = len(refs)
    out = []
    so_l = all(t == "L" for t in tipos)
    so_a = all(t == "A" for t in tipos)
    plano = all(base_de(m, r.split(".")[0]) is not None for r in refs if r != "O")
    if so_l and n == 1:
        out += (["horizontal", "vertical"] if plano else []) + ["ao_longo_x", "ao_longo_y", "ao_longo_z", "fixa"]
    if tipos == ["p", "p"]:
        out += (["horizontal", "vertical"] if plano else []) + ["coincidente", "ao_longo_x", "ao_longo_y",
                                                               "ao_longo_z"]
    if n == 1 and tipos[0] in ("p", "A") and refs[0] != "O":
        out.append("fixa")
    if sorted(tipos) == ["L", "p"]:
        out += ["coincidente", "ponto_medio"]
    if sorted(tipos) == ["A", "p"]:
        out += ["coincidente", "concentrica"]
    if so_l and n == 2:
        out += ["colinear", "paralela", "perpendicular", "igual"]
    if so_l and n >= 3:                                  # SOLIDWORKS: várias linhas → H/V, ao longo, colinear, ∥, =
        out += (["horizontal", "vertical"] if plano else []) + ["ao_longo_x", "ao_longo_y", "ao_longo_z",
                                                               "colinear", "paralela", "igual"]
    if so_a and n == 2:
        out += ["igual", "tangente", "concentrica", "coradial"]
    if sorted(tipos) == ["A", "L"]:
        out.append("tangente")
    if n == 3 and sorted(tipos) == ["L", "p", "p"]:
        out.append("simetrica")
    return out


def descricao(rel: dict) -> str:
    return f"{RELACOES.get(rel['tipo'], rel['tipo'])}: {', '.join(rel['refs'])}"


def descricao_cota(c: dict) -> str:
    v = c["valor"]
    un = "°" if c["tipo"] in ("angulo", "angulo_eixo") else " mm"
    return f"{COTAS.get(c['tipo'], c['tipo'])} {', '.join(c['refs'])} = {v:g}{un}"
