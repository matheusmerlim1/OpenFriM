"""Referências do esboço (L5.a, P3, A2…): ids, coordenadas, raio e base das relações."""
from __future__ import annotations
import numpy as np


_FEITO: dict = {}          # id(esboço) → assinatura da última vez que garantir() completou tudo


def _assinatura(e: dict) -> tuple:
    """Listas (objeto e tamanho), última entidade de cada e prox_id: muda quando entra entidade nova."""
    return tuple((id(e[k]), len(e[k]), id(e[k][-1]) if e[k] else 0, e[k][-1].get("id") if e[k] else 0)
                 for k in ("linhas", "arcos", "pontos")) + \
        (e.get("prox_id"),)


def garantir(e: dict) -> dict:
    """Completa o esboço com as listas novas e dá id às entidades que não têm (arquivos antigos). Chamado a cada
    esboco_do_modelo (milhares de vezes ao abrir um conjunto grande): se nada entrou desde a última vez, volta logo
    (16/dez: era O(n) a cada chamada → O(n²) ao abrir modelo do SOLIDWORKS)."""
    for k in ("planos", "linhas", "arcos", "pontos", "relacoes", "cotas"):
        e.setdefault(k, [])
    if _FEITO.get(id(e)) == _assinatura(e):
        return e
    usados = [o["id"] for k in ("linhas", "arcos", "pontos") for o in e[k] if "id" in o]
    e["prox_id"] = max([e.get("prox_id", 1)] + [i + 1 for i in usados])
    for k in ("linhas", "arcos", "pontos"):
        for o in e[k]:
            if "id" not in o:
                o["id"] = e["prox_id"]
                e["prox_id"] += 1
            o.setdefault("plano", "")
            if k != "pontos":
                o.setdefault("construcao", False)
                o.setdefault("perfil", "")
            if k == "linhas":
                o.setdefault("centro", False)
    if len(_FEITO) > 64:
        _FEITO.clear()
    _FEITO[id(e)] = _assinatura(e)
    return e


def novo_id(e: dict) -> int:
    garantir(e)
    i = e["prox_id"]
    e["prox_id"] += 1
    return i


def _indice(e) -> dict:
    return {("L", o["id"]): o for o in e["linhas"]} | {("A", o["id"]): o for o in e["arcos"]} | \
           {("P", o["id"]): o for o in e["pontos"]}


def separar(ref: str) -> tuple[str, int | None, str]:
    """'L5.a' → ('L', 5, 'a'); 'A2' → ('A', 2, ''); 'O' → ('O', None, '')."""
    if ref == "O":
        return "O", None, ""
    base, _, ext = ref.partition(".")
    return base[0], int(base[1:]), ext


def ref_linha(o) -> str:
    return f"L{o['id']}"


def eh_ponto(ref: str) -> bool:
    k, _, ext = separar(ref)
    return k in ("O", "P") or bool(ext)


def entidade(e, ref):
    k, i, _ = separar(ref)
    return None if k == "O" else _indice(e).get((k, i))


def existe(e, ref) -> bool:
    return ref == "O" or entidade(e, ref) is not None


def coord(e, ref) -> np.ndarray:
    k, i, ext = separar(ref)
    if k == "O":
        return np.zeros(3)
    o = _indice(e)[(k, i)]
    if k == "P":
        return np.asarray(o["p"], float)
    if ext == "m" and k == "L":
        return (np.asarray(o["a"], float) + np.asarray(o["b"], float)) / 2
    return np.asarray(o[ext or "a"], float)


def raio(arco) -> float:
    return float(np.linalg.norm(np.asarray(arco["a"], float) - np.asarray(arco["c"], float)))


def base_de(m, ref_ou_nome) -> tuple | None:
    """(origem, u, v) do plano da entidade (pelo nome do plano dela); None se for do esboço 3D/modelo/IGES."""
    from nucleo.esboco import planos_do_modelo
    e = m.esboco
    nome = ref_ou_nome
    if isinstance(ref_ou_nome, str) and ref_ou_nome and (ref_ou_nome == "O" or ref_ou_nome[0] in "LAP") and \
            ref_ou_nome[1:2].isdigit():
        o = entidade(e, ref_ou_nome)
        nome = o.get("plano", "") if o else ""
    for p in planos_do_modelo(m):
        if p.nome == nome:
            return (np.asarray(p.origem, float), np.asarray(p.u, float), np.asarray(p.v, float))
    return None


def _base(m, rel_ou_cota):
    b = rel_ou_cota.get("base")
    if b is not None:
        return tuple(np.asarray(x, float) for x in b)
    for r in rel_ou_cota["refs"]:
        bb = base_de(m, r.split(".")[0] if r != "O" else r)
        if bb is not None:
            return bb
    return None
