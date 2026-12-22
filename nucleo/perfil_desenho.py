"""Perfil DESENHADO (pedido de 22/dez: "na parte de editar o perfil adicione a opção de criar um perfil. E a caixa
embaixo permite desenhar um perfil com cotas igual a um esboço. E no final verifica se o perfil está fechado ou não e
seleciona a área do perfil. Imaginando um tubo que seria dois quadrados um dentro do outro").

Esboço 2D da seção no formato do esboço do programa (nucleo.esboco_rel: linhas {id, a, b}, arcos {id, c, a, b, n,
circulo}, relações e cotas), no plano XY (z = 0), para reaproveitar o resolvedor de relações e cotas
(nucleo.relacoes): cada cota é de comando — mudar o valor move o desenho. Coordenadas: x = eixo local 3 (largura),
y = eixo local 2 (altura), em mm (convenção de nucleo.perfil_3d).

Linha exatamente horizontal/vertical ganha a relação na hora (como as relações automáticas do SOLIDWORKS); o
retângulo é 4 linhas com horizontal/vertical. "regioes" = pontos-semente das regiões escolhidas (como selecionar
contornos no SOLIDWORKS); as regiões, a verificação de contorno fechado e as propriedades estão em
nucleo.perfil_desenho_secao.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

import numpy as np

from .relacoes import operacoes as OP
from .relacoes.referencias import coord, entidade, garantir, novo_id, raio

PLANO = "Plano XY (Z = 0)"
BASE = (np.zeros(3), np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))
NORMAL = np.array([0.0, 0.0, 1.0])
TOL_HV = 1e-6                     # mm: linha desenhada com dx (ou dy) menor que isto é vertical (horizontal)


def vazio() -> dict:
    return garantir({"linhas": [], "arcos": [], "pontos": [], "relacoes": [], "cotas": [], "planos": [],
                     "esbocos": [], "regioes": []})


def _modelo(e: dict):
    """O resolvedor pede um modelo: aqui só o esboço (sem nós)."""
    return SimpleNamespace(esboco=e, juntas={})


def _p3(p) -> np.ndarray:
    p = np.asarray(p, float).ravel()
    return np.array([p[0], p[1], 0.0])


def p2(q) -> np.ndarray:
    return np.asarray(q, float)[:2].copy()


# ---------------------------------------------------------------- entidades

def linha(e: dict, a, b, auto: bool = True) -> str:
    """Linha de a a b (2D); auto = relação horizontal/vertical se ela já é. Devolve a referência "L<id>"."""
    a, b = _p3(a), _p3(b)
    if np.linalg.norm(b - a) < 1e-9:
        raise ValueError("linha de comprimento zero")
    ln = {"id": novo_id(e), "a": a, "b": b, "plano": PLANO, "perfil": "", "construcao": False, "centro": False}
    e["linhas"].append(ln)
    ref = f"L{ln['id']}"
    if auto:
        d = b - a
        tipo = "horizontal" if abs(d[1]) < TOL_HV else "vertical" if abs(d[0]) < TOL_HV else None
        if tipo:
            try:
                OP.adicionar_relacao(_modelo(e), tipo, [ref], base=BASE)
            except ValueError:
                pass                                   # já definida por outras relações
    return ref


def retangulo(e: dict, p, q) -> list[str]:
    """Retângulo de cantos opostos p e q: 4 linhas (embaixo, direita, em cima, esquerda) com horizontal/vertical."""
    (x0, y0), (x1, y1) = np.asarray(p, float)[:2], np.asarray(q, float)[:2]
    if abs(x1 - x0) < 1e-6 or abs(y1 - y0) < 1e-6:
        raise ValueError("retângulo sem largura ou altura")
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [linha(e, c[k], c[(k + 1) % 4]) for k in range(4)]


def circulo(e: dict, c, r: float) -> str:
    if r <= 0:
        raise ValueError("raio tem de ser > 0")
    c = _p3(c)
    pa = c + np.array([r, 0.0, 0.0])
    o = {"id": novo_id(e), "c": c, "a": pa, "b": pa.copy(), "n": NORMAL.copy(), "circulo": True, "plano": PLANO,
         "construcao": False, "perfil": ""}
    e["arcos"].append(o)
    return f"A{o['id']}"


def arco(e: dict, c, a, b) -> str:
    """Arco de centro c, de a até b no sentido anti-horário (b vai para o raio de a)."""
    c, a, b = _p3(c), _p3(a), _p3(b)
    r = np.linalg.norm(a - c)
    if r < 1e-9 or np.linalg.norm(b - c) < 1e-9:
        raise ValueError("arco sem raio")
    b = c + (b - c) / np.linalg.norm(b - c) * r
    if np.linalg.norm(b - a) < 1e-6:
        raise ValueError("arco sem abertura (use o círculo)")
    o = {"id": novo_id(e), "c": c, "a": a, "b": b, "n": NORMAL.copy(), "circulo": False, "plano": PLANO,
         "construcao": False, "perfil": ""}
    e["arcos"].append(o)
    return f"A{o['id']}"


def apagar(e: dict, ref: str) -> None:
    """Apaga a linha/arco e as relações e cotas dela."""
    k, i = ref[0], int(ref[1:].split(".")[0])
    lista = {"L": "linhas", "A": "arcos"}.get(k)
    if lista is None:
        raise ValueError(f"referência inválida: {ref}")
    e[lista] = [o for o in e[lista] if o["id"] != i]
    garantir(e)
    OP.limpar_referencias(e)


def entidades(e: dict) -> list[str]:
    return [f"L{o['id']}" for o in e["linhas"]] + [f"A{o['id']}" for o in e["arcos"]]


# ---------------------------------------------------------------- cotas

def tipo_cota(e: dict, refs: list[str]) -> str:
    """Cota que cabe na seleção: linha → comprimento; círculo → diâmetro; arco → raio; 2 pontos → distância
    horizontal ou vertical (a maior); 2 linhas paralelas → distância entre elas."""
    if len(refs) == 1:
        o = entidade(e, refs[0])
        if refs[0][0] == "L":
            return "comprimento"
        return "diametro" if o.get("circulo") else "raio"
    tipos = OP.cotas_possiveis(_modelo(e), refs)
    if "distancia_h" in tipos:
        P = [coord(e, r) for r in refs]
        return "distancia_h" if abs(P[1][0] - P[0][0]) >= abs(P[1][1] - P[0][1]) else "distancia_v"
    if not tipos:
        raise ValueError("essa seleção não tem cota (escolha 1 linha/arco, 2 pontos ou 2 linhas paralelas)")
    return tipos[0]


def valor_cota(e: dict, tipo: str, refs: list[str]) -> float:
    return float(OP.valor_atual(_modelo(e), tipo, refs, BASE))


def cotar(e: dict, refs: list[str], valor: float | None = None, tipo: str | None = None) -> dict:
    """Cota de comando na seleção (valor = o atual se não for dado). Recusa (sem mudar nada) se conflitar."""
    tipo = tipo or tipo_cota(e, refs)
    v = valor_cota(e, tipo, refs) if valor is None else float(valor)
    if v <= 1e-9:
        raise ValueError("cota com valor zero (as entidades se tocam)")
    base = BASE if tipo in ("distancia_h", "distancia_v", "distancia_linhas", "distancia_ponto_linha") else None
    return _seguro(e, lambda: OP.adicionar_cota(_modelo(e), tipo, list(refs), v, base=base))


def _seguro(e: dict, fn):
    """Executa; se falhar, o esboço volta exatamente ao que era (a cota antiga inclusive)."""
    antes = copy.deepcopy(e)
    try:
        return fn()
    except Exception:
        e.clear()
        e.update(antes)
        raise


def mudar_cota(e: dict, k: int, valor: float) -> dict:
    """Novo valor da cota k: o desenho anda (o resto fica o mais parado possível). Conflito → ValueError, nada muda."""
    c = e["cotas"][k]
    base = BASE if c.get("base") is not None else None
    item = _seguro(e, lambda: OP.adicionar_cota(_modelo(e), c["tipo"], list(c["refs"]), float(valor), base=base))
    e["cotas"].insert(k, e["cotas"].pop())            # mesma posição na lista (a tela numera as cotas)
    return item


def remover_cota(e: dict, k: int) -> dict:
    return e["cotas"].pop(k)


def texto_cota(c: dict) -> str:
    pre = {"diametro": "Ø", "raio": "R"}.get(c["tipo"], "")
    return f"{pre}{c['valor']:g}"


def pos_cota(e: dict, c: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(a, b, ponto do texto) 2D da cota: linha de cota de a a b afastada para fora; círculo/arco: no raio."""
    t, refs = c["tipo"], c["refs"]
    if t in ("raio", "diametro"):
        o = entidade(e, refs[0])
        cc, r = p2(o["c"]), raio(o)
        d = np.array([0.7071, 0.7071])
        a = cc - d * r if t == "diametro" else cc
        return a, cc + d * r, cc + d * r * 1.1
    if t == "comprimento":
        o = entidade(e, refs[0])
        a, b = p2(o["a"]), p2(o["b"])
    elif t == "distancia_linhas":
        l1, l2 = entidade(e, refs[0]), entidade(e, refs[1])
        a = p2(l1["a"])
        u = p2(l1["b"]) - a
        u = u / max(np.linalg.norm(u), 1e-12)
        q = p2(l2["a"])
        b = a + (q - a) - u * ((q - a) @ u)               # pé da perpendicular na 2ª linha
    else:
        a, b = (p2(coord(e, r)) for r in refs[:2])
        if t == "distancia_h":
            b = np.array([b[0], a[1]])
        elif t == "distancia_v":
            b = np.array([a[0], b[1]])
    return a, b, (a + b) / 2


def cota_em(e: dict, p, tol: float) -> int | None:
    """Índice da cota cujo texto está a menos de tol do ponto (2D)."""
    p = np.asarray(p, float)
    melhor, k = tol, None
    for i, c in enumerate(e["cotas"]):
        d = float(np.linalg.norm(pos_cota(e, c)[2] - p))
        if d <= melhor:
            melhor, k = d, i
    return k


# ---------------------------------------------------------------- pontos e seleção

def pontos(e: dict) -> list[np.ndarray]:
    """Pontas e centros (2D), sem repetição — para o snap."""
    out = []
    for o in e["linhas"]:
        out += [p2(o["a"]), p2(o["b"])]
    for o in e["arcos"]:
        out += [p2(o["c"]), p2(o["a"])] + ([] if o.get("circulo") else [p2(o["b"])])
    uni = []
    for q in out:
        if not any(np.linalg.norm(q - u) < 1e-6 for u in uni):
            uni.append(q)
    return uni


def ponto_ref(e: dict, p, tol: float) -> str | None:
    """Referência ("L3.a", "A2.c"…) da ponta/centro mais perto do ponto (2D), se a menos de tol."""
    p = np.asarray(p, float)
    melhor, ref = tol, None
    for o in e["linhas"]:
        for x in ("a", "b"):
            d = float(np.linalg.norm(p2(o[x]) - p))
            if d <= melhor:
                melhor, ref = d, f"L{o['id']}.{x}"
    for o in e["arcos"]:
        for x in ("c", "a") + (() if o.get("circulo") else ("b",)):
            d = float(np.linalg.norm(p2(o[x]) - p))
            if d <= melhor:
                melhor, ref = d, f"A{o['id']}.{x}"
    return ref


def entidade_em(e: dict, p, tol: float) -> str | None:
    """Linha/arco mais perto do ponto (2D), se a menos de tol."""
    import math
    p = np.asarray(p, float)
    melhor, ref = tol, None
    for o in e["linhas"]:
        a, b = p2(o["a"]), p2(o["b"])
        d = b - a
        t = float(np.clip((p - a) @ d / max(d @ d, 1e-30), 0, 1))
        dist = float(np.linalg.norm(a + t * d - p))
        if dist <= melhor:
            melhor, ref = dist, f"L{o['id']}"
    for o in e["arcos"]:
        c, r = p2(o["c"]), raio(o)
        v = p - c
        dist = abs(float(np.linalg.norm(v)) - r)
        if not o.get("circulo"):
            t0 = math.atan2(*(p2(o["a"]) - c)[::-1])
            t1 = math.atan2(*(p2(o["b"]) - c)[::-1])
            tp = math.atan2(v[1], v[0])
            if (tp - t0) % (2 * math.pi) > (t1 - t0) % (2 * math.pi):
                continue
        if dist <= melhor:
            melhor, ref = dist, f"A{o['id']}"
    return ref


def copia(e: dict) -> dict:
    return copy.deepcopy(e)


# ---------------------------------------------------------------- gravar / abrir (JSON)

def exportar(e: dict) -> dict:
    """Esboço → JSON compacto (2D, sem base: tudo está no plano XY)."""
    def r6(q):
        return [round(float(x), 6) for x in np.asarray(q, float)[:2]]
    ls = [{"id": o["id"], "a": r6(o["a"]), "b": r6(o["b"])} for o in e["linhas"]]
    ars = [{"id": o["id"], "c": r6(o["c"]), "a": r6(o["a"]), "b": r6(o["b"]), "circulo": bool(o.get("circulo"))}
           for o in e["arcos"]]
    rel = [{"tipo": r["tipo"], "refs": list(r["refs"]), **({"base": 1} if r.get("base") is not None else {})}
           for r in e["relacoes"]]
    cot = [{"tipo": c["tipo"], "refs": list(c["refs"]), "valor": float(c["valor"]),
            **({"alvo": float(c["alvo"])} if "alvo" in c else {}), **({"base": 1} if c.get("base") is not None else {})}
           for c in e["cotas"]]
    return {"linhas": ls, "arcos": ars, "relacoes": rel, "cotas": cot, "prox_id": int(e.get("prox_id", 1)),
            "regioes": [r6(q) for q in e.get("regioes", [])]}


def importar(d: dict) -> dict:
    e = vazio()
    for o in d.get("linhas", []):
        e["linhas"].append({"id": int(o["id"]), "a": _p3(o["a"]), "b": _p3(o["b"]), "plano": PLANO, "perfil": "",
                            "construcao": False, "centro": False})
    for o in d.get("arcos", []):
        e["arcos"].append({"id": int(o["id"]), "c": _p3(o["c"]), "a": _p3(o["a"]), "b": _p3(o["b"]),
                           "n": NORMAL.copy(), "circulo": bool(o.get("circulo")), "plano": PLANO,
                           "construcao": False, "perfil": ""})
    for r in d.get("relacoes", []):
        e["relacoes"].append({"tipo": r["tipo"], "refs": list(r["refs"]),
                              "base": list(BASE) if r.get("base") else None})
    for c in d.get("cotas", []):
        item = {"tipo": c["tipo"], "refs": list(c["refs"]), "valor": float(c["valor"]),
                "base": list(BASE) if c.get("base") else None}
        if "alvo" in c:
            item["alvo"] = float(c["alvo"])
        e["cotas"].append(item)
    e["prox_id"] = int(d.get("prox_id", 1))
    e["regioes"] = [np.asarray(q, float) for q in d.get("regioes", [])]
    return garantir(e)
