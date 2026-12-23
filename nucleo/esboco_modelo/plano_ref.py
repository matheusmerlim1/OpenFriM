"""Plano de referência como o do SOLIDWORKS (Insert › Reference Geometry › Plane): até 3 referências (plano, nó/ponto,
linha do esboço), cada uma com a relação (coincidente, paralelo, perpendicular, distância, ângulo, plano médio) →
o(s) plano(s) novo(s), ou a mensagem do que falta. Também excluir plano. Sem Qt.

Referência: {"tipo": "plano", "nome": str} | {"tipo": "no", "id": int} | {"tipo": "linha", "id": int (id da linha)}
            | {"tipo": "ponto", "p": (x, y, z)}.
Item da lista: {"ref": referência, "rel": "coincidente"|"paralelo"|"perpendicular"|"distancia"|"angulo"|"medio",
                "valor": mm ou graus, "inverter": bool (lado da distância / sentido do ângulo), "n": nº de planos}."""
from __future__ import annotations

import numpy as np

from .linhas import esboco_do_modelo, planos_do_modelo
from .planos import Plano, plano_3_pontos

RELACOES = {               # o que cada tipo de referência aceita (a 1ª é a padrão), como no PropertyManager do SW
    "plano": ("distancia", "paralelo", "perpendicular", "coincidente", "angulo", "medio"),
    "no": ("coincidente",),
    "ponto": ("coincidente",),
    "linha": ("coincidente", "perpendicular"),
}
NOMES_REL = {"coincidente": "Coincidente", "paralelo": "Paralelo", "perpendicular": "Perpendicular",
             "distancia": "Distância", "angulo": "Ângulo", "medio": "Plano médio"}
BASES = ("Plano XY (Z = 0)", "Plano XZ (Y = 0)", "Plano YZ (X = 0)")     # os 3 do SW (Top/Front/Right): não se apagam


def texto_ref(m, ref: dict | None) -> str:
    if not ref:
        return ""
    t = ref["tipo"]
    if t == "plano":
        return ref["nome"]
    if t == "no":
        return f"Nó {ref['id']}"
    if t == "linha":
        e = esboco_do_modelo(m)
        k = next((i for i, ln in enumerate(e["linhas"]) if ln["id"] == ref["id"]), None)
        return f"Linha L{(k if k is not None else -1) + 1}"
    if ref.get("ref"):                                   # ponto do esboço (ponta de linha, ponto): segue ele
        return "Ponto {} ({:g}, {:g}, {:g})".format(ref["ref"], *np.round(ref["p"], 1))
    return "Ponto ({:g}, {:g}, {:g})".format(*np.round(ref["p"], 1))


def _geo(m, ref):
    """Referência → Plano | ponto (3,) | (a, b) da linha."""
    t = ref["tipo"]
    if t == "plano":
        p = next((q for q in planos_do_modelo(m) if q.nome == ref["nome"]), None)
        if p is None:
            raise ValueError(f"o plano {ref['nome']} não existe mais")
        return p
    if t == "no":
        if ref["id"] not in m.juntas:
            raise ValueError(f"o nó {ref['id']} não existe")
        return np.asarray(m.juntas[ref["id"]], float)
    if t == "linha":
        ln = next((x for x in esboco_do_modelo(m)["linhas"] if x["id"] == ref["id"]), None)
        if ln is None:
            raise ValueError("a linha escolhida não existe mais")
        return np.asarray(ln["a"], float), np.asarray(ln["b"], float)
    if ref.get("ref"):
        from nucleo.relacoes.referencias import coord, entidade
        e = esboco_do_modelo(m)
        if entidade(e, ref["ref"].split(".")[0]) is None:
            raise ValueError(f"o ponto {ref['ref']} não existe mais")
        return np.asarray(coord(e, ref["ref"]), float)
    return np.asarray(ref["p"], float)


def _unit(v):
    n = float(np.linalg.norm(v))
    if n < 1e-9:
        raise ValueError("direção nula")
    return np.asarray(v, float) / n


def plano_normal(origem, normal, u_pref=None, nome="Plano") -> Plano:
    """Plano pela origem com a normal dada; u e v alinhados aos planos globais (v para cima — planos.eixos_alinhados),
    como a vista "Normal a" do SOLIDWORKS. u_pref fica só por compatibilidade (o esboço não abre mais girado)."""
    from .planos import eixos_alinhados
    n = _unit(normal)
    u, v = eixos_alinhados(n)
    return Plano(nome, np.asarray(origem, float), u, v)


def _girar(v, eixo, graus):
    """Rodrigues: v girado em torno do eixo (unitário)."""
    k, a = _unit(eixo), np.radians(graus)
    return v * np.cos(a) + np.cross(k, v) * np.sin(a) + k * (k @ v) * (1 - np.cos(a))


def _inverter_normal(p: Plano) -> Plano:
    return Plano(p.nome, p.origem, -p.u, p.v.copy())          # v continua para cima


def proximo_nome(m, usados=()) -> str:
    nomes = {p.nome for p in planos_do_modelo(m)} | set(usados)
    k = 1
    while f"Plano {k}" in nomes:
        k += 1
    return f"Plano {k}"


def resolver(m, itens: list[dict], inverter_normal: bool = False, nome: str | None = None) -> tuple[list[Plano], str]:
    """(planos novos, mensagem). Lista vazia = não definido: a mensagem diz o que falta (como o amarelo do SW)."""
    itens = [x for x in itens if x and x.get("ref")]
    if not itens:
        return [], "Selecione as referências (plano, nó/ponto ou linha) na vista ou na árvore."
    try:
        geo = [_geo(m, x["ref"]) for x in itens]
        ps = _resolver(itens, geo)
    except ValueError as e:
        return [], f"Referências não definem um plano: {e}."
    if not ps:
        return [], "Faltam referências: escolha mais uma (2ª ou 3ª referência)."
    out = []
    for k, p in enumerate(ps):                           # Plano 1, Plano 2… (o 1º pode ter o nome digitado)
        p = _inverter_normal(p) if inverter_normal else p
        p.nome = nome if (nome and k == 0) else proximo_nome(m, [q.nome for q in out])
        p.refs, p.idx, p.inv = _so_refs(itens), k, bool(inverter_normal)    # paramétrico (regenerar.py)
        out.append(p)
    return out, "Totalmente definido"


def _so_refs(itens) -> list[dict]:
    import copy
    return [{k: copy.deepcopy(v) for k, v in x.items() if k in ("ref", "rel", "valor", "inverter", "n")}
            for x in itens]


def _resolver(itens, geo) -> list[Plano]:
    tipos = [x["ref"]["tipo"] for x in itens]
    rels = [x.get("rel") or RELACOES[t][0] for x, t in zip(itens, tipos)]
    planos = [(i, g) for i, g in enumerate(geo) if tipos[i] == "plano"]
    linhas = [(i, g) for i, g in enumerate(geo) if tipos[i] == "linha"]
    pontos = [g for i, g in enumerate(geo) if tipos[i] in ("no", "ponto")]
    if planos:
        i, P = planos[0]
        x, rel = itens[i], rels[i]
        if rel == "distancia" and len(itens) == 1:
            d = float(x.get("valor", 0.0)) * (-1 if x.get("inverter") else 1)
            n = max(1, int(x.get("n", 1)))
            return [Plano("", P.origem + P.normal * d * k, P.u.copy(), P.v.copy()) for k in range(1, n + 1)]
        if rel == "coincidente" and len(itens) == 1:
            return [Plano("", P.origem.copy(), P.u.copy(), P.v.copy())]
        if rel == "medio":
            if len(planos) < 2:
                return []
            Q = planos[1][1]
            if np.linalg.norm(np.cross(P.normal, Q.normal)) > 1e-6:
                raise ValueError("plano médio só entre planos paralelos")
            o = P.origem + P.normal * (Q.distancia(P.origem) * -0.5)
            return [Plano("", o, P.u.copy(), P.v.copy())]
        if rel == "paralelo":
            if not pontos:
                return []
            return [Plano("", pontos[0].copy(), P.u.copy(), P.v.copy())]
        if rel in ("perpendicular", "angulo"):
            if linhas:
                a, b = linhas[0][1]
            elif len(pontos) >= 2:
                a, b = pontos[0], pontos[1]
            else:
                return []
            d = _unit(b - a)
            if rel == "perpendicular":
                n = np.cross(d, P.normal)
                if np.linalg.norm(n) < 1e-9:
                    raise ValueError("a linha é perpendicular ao plano (há infinitos planos)")
                return [plano_normal(a, n, d)]
            if abs(d @ P.normal) > 1e-6:
                raise ValueError("para o ângulo, a linha tem de ser paralela ao plano de referência")
            ang = float(x.get("valor", 0.0)) * (-1 if x.get("inverter") else 1)
            return [plano_normal(a, _girar(P.normal, d, ang), d)]
        return []
    if linhas:
        i, (a, b) = linhas[0]
        if rels[i] == "perpendicular":                      # normal ao longo da linha, pelo ponto (ou pela ponta a)
            return [plano_normal(pontos[0] if pontos else a, b - a)]
        if pontos:
            return [plano_3_pontos(a, b, pontos[0], "")]
        if len(linhas) >= 2:
            a2, b2 = linhas[1][1]
            c = a2 if np.linalg.norm(np.cross(b - a, a2 - a)) > 1e-6 else b2
            return [plano_3_pontos(a, b, c, "")]
        return []
    if len(pontos) >= 3:
        return [plano_3_pontos(pontos[0], pontos[1], pontos[2], "")]
    return []


# ---- excluir --------------------------------------------------------------------------------------------------
def _no_plano(p: Plano, *pts, tol: float = 1.0) -> bool:
    return all(abs(p.distancia(q)) < tol for q in pts)


def entidades_orfas(m, nome: str) -> dict:
    """Entidades do esboço no plano que não ficam em nenhum outro plano (sairiam junto com ele)."""
    e = esboco_do_modelo(m)
    alvo = next((p for p in e["planos"] if p.nome == nome), None)
    if alvo is None:
        return {"linhas": [], "arcos": [], "pontos": []}
    outros = [p for p in planos_do_modelo(m) if p.nome != nome]

    def orfa(o, *pts):
        if o.get("plano") == "Esboço 3D" or not _no_plano(alvo, *pts):
            return False
        return not any(_no_plano(q, *pts) for q in outros)
    return {"linhas": [k for k, ln in enumerate(e["linhas"]) if orfa(ln, ln["a"], ln["b"])],
            "arcos": [k for k, o in enumerate(e["arcos"]) if orfa(o, o["c"], o["a"], o["b"])],
            "pontos": [k for k, o in enumerate(e["pontos"]) if orfa(o, o["p"])]}


def excluir_plano(m, nome: str, com_entidades: bool = True) -> dict:
    """Apaga o plano. com_entidades: também o esboço que só existia nele (linhas, arcos, pontos — as barras do modelo
    ficam). Sem: elas ficam como esboço 3D. Entidades que também estão noutro plano passam para ele."""
    if nome in BASES:
        raise ValueError("os planos XY, XZ e YZ da origem não podem ser excluídos")
    e = esboco_do_modelo(m)
    if not any(p.nome == nome for p in e["planos"]):
        raise ValueError(f"plano {nome} não encontrado")
    orf = entidades_orfas(m, nome)
    outros = [p for p in planos_do_modelo(m) if p.nome != nome]
    for chave, pts in (("linhas", ("a", "b")), ("arcos", ("c", "a", "b")), ("pontos", ("p",))):
        fora = set(orf[chave]) if com_entidades else set()
        novas = []
        for k, o in enumerate(e[chave]):
            if k in fora:
                continue
            if o.get("plano") == nome:
                q = next((q for q in outros if _no_plano(q, *(o[c] for c in pts))), None)
                o["plano"] = q.nome if q is not None else "Esboço 3D"
            novas.append(o)
        e[chave] = novas
    e["planos"] = [p for p in e["planos"] if p.nome != nome]
    if com_entidades:
        from nucleo.esboco_rel import limpar_referencias
        limpar_referencias(e)
    return {k: (len(v) if com_entidades else 0) for k, v in orf.items()}
