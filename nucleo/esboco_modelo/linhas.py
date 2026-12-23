"""Linhas do esboço no modelo: criar, ligar, ângulos, cotar e pontos."""
from __future__ import annotations
import numpy as np
from nucleo.esboco_modelo.planos import Plano, plano_base


# ---- esboço guardado no modelo -------------------------------------------------------------------------------
def esboco_vazio() -> dict:
    return {"planos": [], "linhas": [], "arcos": [], "pontos": [], "relacoes": [], "cotas": [], "prox_id": 1, "esbocos": []}


def esboco_do_modelo(m) -> dict:
    from nucleo.esboco_rel import garantir
    if not hasattr(m, "esboco") or m.esboco is None:
        m.esboco = esboco_vazio()
    e = garantir(m.esboco)
    e.setdefault("esbocos", [])
    if e.pop("_migrar", False):                  # arquivo de antes de 15/dez: um esboço por plano
        from .esbocos import migrar
        migrar(e, [plano_base(b).nome for b in ("XY", "XZ", "YZ")] + [p.nome for p in e["planos"]])
    return e


def nova_linha(e: dict, a, b, plano: str = "", perfil: str = "", construcao: bool = False, centro: bool = False) -> dict:
    from nucleo.esboco_rel import novo_id
    ln = {"id": novo_id(e), "a": np.asarray(a, float).copy(), "b": np.asarray(b, float).copy(), "plano": plano,
          "perfil": perfil, "construcao": construcao, "centro": centro}
    e["linhas"].append(ln)
    return ln


def planos_do_modelo(m) -> list[Plano]:
    return [plano_base("XY"), plano_base("XZ"), plano_base("YZ")] + list(esboco_do_modelo(m)["planos"])


def plano_sugerido(m, tol: float = 1.0) -> Plano | None:
    """Plano base (XY/XZ/YZ numa cota) que contém mais linhas do esboço — é onde o esboço abre. Se não for um dos
    planos que já existem, entra na lista de planos do modelo."""
    votos: dict = {}
    for ln in esboco_do_modelo(m)["linhas"]:
        d = np.abs(ln["a"] - ln["b"])
        for eixo, base in ((2, "XY"), (1, "XZ"), (0, "YZ")):
            if d[eixo] < tol:
                chave = (base, round(float(ln["a"][eixo]), 0))
                votos[chave] = votos.get(chave, 0) + 1
    if not votos:
        return None
    base, cota = max(votos, key=lambda k: (votos[k], k[0] == "XY"))
    p = plano_base(base, cota)
    existente = next((q for q in planos_do_modelo(m) if np.allclose(q.origem, p.origem) and
                      np.allclose(q.normal, p.normal)), None)
    if existente is not None:
        return existente
    esboco_do_modelo(m)["planos"].append(p)
    return p


def adicionar_linha(m, a, b, plano: str = "", tol: float = 0.5, construcao: bool = False,
                    centro: bool = False) -> int | None:
    """Linha de esboço nova (sem perfil). Devolve o índice; None se for repetida ou de comprimento zero."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if np.linalg.norm(b - a) <= tol:
        return None
    ls = esboco_do_modelo(m)["linhas"]
    for ln in ls:
        if (np.linalg.norm(ln["a"] - a) <= tol and np.linalg.norm(ln["b"] - b) <= tol) or \
           (np.linalg.norm(ln["a"] - b) <= tol and np.linalg.norm(ln["b"] - a) <= tol):
            return None
    nova_linha(esboco_do_modelo(m), a, b, plano, construcao=construcao or centro, centro=centro)
    return len(ls) - 1


def _ligadas(ls, k, q, tol):
    return [i for i, o in enumerate(ls) if i != k and any(np.linalg.norm(o[e] - q) <= tol for e in ("a", "b"))]


def ponta_fixa(m, k: int, tol: float = 0.5) -> str:
    """Ponta que fica parada na cota: a que está ligada a outras linhas (ou a um nó); empate → a."""
    ls = esboco_do_modelo(m)["linhas"]
    ln = ls[k]
    nos = [np.asarray(p, float) for p in getattr(m, "juntas", {}).values()]

    def peso(q):
        return len(_ligadas(ls, k, q, tol)) + sum(np.linalg.norm(n - q) <= tol for n in nos)
    return "b" if peso(ln["b"]) > peso(ln["a"]) else "a"


def angulo_linha(plano: Plano, a, b) -> float:
    """Ângulo (graus, 0–360) da direção a→b no plano, a partir do eixo u, sentido u→v."""
    d = plano.para_2d(b) - plano.para_2d(a)
    return float(np.degrees(np.arctan2(d[1], d[0])) % 360.0)


def direcao_ref(m, plano: Plano, k: int, ref: int, fixa: str, tol: float = 0.5) -> np.ndarray:
    """Direção (2D, unitária) da linha de referência, saindo do ponto em comum com a linha k (se houver)."""
    ls = esboco_do_modelo(m)["linhas"]
    r = ls[ref]
    a2, b2 = plano.para_2d(r["a"]), plano.para_2d(r["b"])
    F = ls[k][fixa]
    if np.linalg.norm(r["b"] - F) <= tol:
        a2, b2 = b2, a2
    d = b2 - a2
    return d / np.linalg.norm(d)


def angulo_entre(m, plano: Plano, k: int, ref: int, tol: float = 0.5) -> float:
    """Ângulo (graus, 0–180) entre a linha k (saindo da ponta fixa) e a linha ref."""
    ls = esboco_do_modelo(m)["linhas"]
    fixa = ponta_fixa(m, k, tol)
    livre = "b" if fixa == "a" else "a"
    d = plano.para_2d(ls[k][livre]) - plano.para_2d(ls[k][fixa])
    d /= np.linalg.norm(d)
    r = direcao_ref(m, plano, k, ref, fixa, tol)
    return float(np.degrees(np.arccos(np.clip(d @ r, -1.0, 1.0))))


def cotar_linha(m, plano: Plano, k: int, comprimento: float | None = None, angulo: float | None = None,
                ref: int | None = None, tol: float = 0.5) -> np.ndarray:
    """Cota inteligente (como no SOLIDWORKS: desenha-se a linha à mão e depois se dá a medida): a linha k passa a ter
    o comprimento e/ou o ângulo dados. Ângulo em graus: sem `ref`, a partir do eixo u do plano (direção da ponta
    fixa para a livre); com `ref`, entre a linha k e a linha ref (0–180, girando para o lado em que ela já está).
    A ponta ligada a outras linhas fica parada; a outra anda, e as pontas de outras linhas sem perfil que estavam
    nela andam junto (relação 'coincidente'). Devolve a nova posição da ponta que andou. ValueError se a ponta que
    anda estiver presa a uma linha que já é membro (barra)."""
    ls = esboco_do_modelo(m)["linhas"]
    ln = ls[k]
    if ln["perfil"]:
        raise ValueError(f"a linha L{k + 1} já é membro ({ln['perfil']})")
    fixa = ponta_fixa(m, k, tol)
    livre = "b" if fixa == "a" else "a"
    F2, M2 = plano.para_2d(ln[fixa]), plano.para_2d(ln[livre])
    n2 = float(np.linalg.norm(M2 - F2))          # linha do esboço 3D fora do plano (coluna vista do piso): 0
    d = (M2 - F2) / n2 if n2 > 1e-9 else np.array([1.0, 0.0])
    L = float(np.linalg.norm(ln[livre] - ln[fixa])) if comprimento is None else float(comprimento)
    if L <= tol:
        raise ValueError("comprimento tem de ser positivo")
    if angulo is not None:
        if ref is None:
            t = np.radians(angulo)
            d = np.array([np.cos(t), np.sin(t)])
        else:
            r = direcao_ref(m, plano, k, ref, fixa, tol)
            lado = 1.0 if (r[0] * d[1] - r[1] * d[0]) >= 0 else -1.0
            t = np.radians(angulo) * lado
            d = np.array([r[0] * np.cos(t) - r[1] * np.sin(t), r[0] * np.sin(t) + r[1] * np.cos(t)])
    antigo = ln[livre].copy()
    presas = [i for i in _ligadas(ls, k, antigo, tol) if ls[i]["perfil"]]
    if presas:
        raise ValueError(f"a ponta que anda está ligada ao membro L{presas[0] + 1}")
    # a cota fica gravada (cota de comando) e o resolvedor mantém as relações; a ponta fixa é a âncora
    from nucleo.esboco_rel import adicionar_cota
    base = (plano.origem, plano.u, plano.v)
    ref_k = f"L{ln['id']}"
    # só a ponta livre (e o que está preso nela) anda; todo o resto fica onde está nesta operação
    ancora = {tuple(np.asarray(q, float)): 1e8 for q in pontos_do_esboco(m) if np.linalg.norm(q - antigo) > tol}
    if comprimento is not None:
        adicionar_cota(m, "comprimento", [ref_k], L, ancoras=ancora)
    if angulo is not None:
        e = esboco_do_modelo(m)                  # o ângulo novo da linha substitui o anterior (com eixo ou com linha)
        e["cotas"] = [c for c in e["cotas"] if not (c["tipo"] in ("angulo", "angulo_eixo") and c["refs"][0] == ref_k)]
        if ref is None:
            ang_ab = float(np.degrees(np.arctan2(d[1], d[0])))
            if fixa == "b":
                ang_ab += 180.0
            ang_ab = (ang_ab + 180.0) % 360.0 - 180.0
            adicionar_cota(m, "angulo_eixo", [ref_k], float(angulo), base=base, ancoras=ancora, alvo=ang_ab)
        else:
            ref_r = f"L{ls[ref]['id']}"
            alvo = _alvo_entre(plano, ln, ls[ref], fixa, livre, F2 + L * d)
            adicionar_cota(m, "angulo", [ref_k, ref_r], float(angulo), base=base, ancoras=ancora, alvo=alvo)
    return ln[livre].copy()


def _alvo_entre(plano, ln, lr, fixa, livre, livre_novo2) -> float:
    """Ângulo com sinal (graus) entre as direções a→b da linha e da referência, na posição desejada."""
    a2 = plano.para_2d(ln["a"]) if fixa == "a" else livre_novo2
    b2 = livre_novo2 if fixa == "a" else plano.para_2d(ln["b"])
    d1 = b2 - a2
    d2 = plano.para_2d(lr["b"]) - plano.para_2d(lr["a"])
    return float(np.degrees(np.arctan2(d1[0] * d2[1] - d1[1] * d2[0], d1 @ d2)))


def pontos_do_esboco(m) -> list[np.ndarray]:
    e = esboco_do_modelo(m)
    return [p for ln in e["linhas"] for p in (ln["a"], ln["b"])] +            [np.asarray(o[x], float) for o in e["arcos"] for x in ("c", "a", "b")] + [o["p"] for o in e["pontos"]]
