"""Propriedades de uma entidade do esboço (como o PropertyManager "Propriedades da linha" do SOLIDWORKS): relações
existentes, estado de definição (preta = totalmente definida), opções e parâmetros (comprimento, ângulo, pontas;
raio e centro do arco; coordenadas do ponto). Os parâmetros podem ser mudados: a ponta anda respeitando as relações
(esboco_rel.arrastar) — se a entidade já está totalmente definida, só as cotas mudam a geometria."""
from __future__ import annotations

import numpy as np

from . import esboco_rel as R
from .esboco import Plano, esboco_do_modelo

ESTADO_TXT = {"sub": "Subdefinida", "def": "Totalmente definida", "conf": "Superdefinida (conflito)"}


def _base(ref: str) -> str:
    return ref.split(".")[0]


def relacoes_de(m, ref: str) -> list[tuple[str, int, str]]:
    """[('rel'|'cota', índice, texto)] das relações e cotas que envolvem a entidade (ou as pontas dela)."""
    e = R.garantir(esboco_do_modelo(m))
    b = _base(ref)
    out = []
    for k, r in enumerate(e["relacoes"]):
        if any(_base(x) == b for x in r["refs"]):
            out.append(("rel", k, f"{R.GLIFO.get(r['tipo'], '?')}  {R.descricao(r)}"))
    for k, c in enumerate(e["cotas"]):
        if any(_base(x) == b for x in c["refs"]):
            out.append(("cota", k, f"⟷  {R.descricao_cota(c)}"))
    return out


def estado_de(m, ref: str, st: dict | None = None) -> str | None:
    """'sub' | 'def' | 'conf' da entidade (None se o esboço está vazio)."""
    e = esboco_do_modelo(m)
    if st is None:
        if not (e["linhas"] or e["arcos"] or e["pontos"]):
            return None
        st = R.estado(m)
    k, i, _ = R.separar(_base(ref))
    lista = {"L": "linhas", "A": "arcos", "P": "pontos"}.get(k)
    if lista is None:
        return "def"                                                   # origem
    idx = next((n for n, o in enumerate(e[lista]) if o["id"] == i), None)
    return None if idx is None else st[lista].get(idx, "sub")


def angulo_no_plano(plano: Plano, a, b) -> float:
    """Ângulo da linha a→b com o eixo u do plano, em graus (0–360)."""
    d = plano.para_2d(np.asarray(b, float)) - plano.para_2d(np.asarray(a, float))
    return float(np.degrees(np.arctan2(d[1], d[0]))) % 360.0


def propriedades(m, plano: Plano | None, ref: str, st: dict | None = None) -> dict | None:
    """Dicionário com tudo o que o painel mostra da entidade `ref` ("L5", "A2", "P3")."""
    e = esboco_do_modelo(m)
    o = R.entidade(e, _base(ref))
    if o is None:
        return None
    k = _base(ref)[0]
    out = {"ref": _base(ref), "relacoes": relacoes_de(m, ref), "estado": estado_de(m, ref, st)}
    out["estado_txt"] = ESTADO_TXT.get(out["estado"], "—")
    para2 = (lambda q: plano.para_2d(np.asarray(q, float))) if plano is not None else (lambda q: np.asarray(q)[:2])
    if k == "L":
        a, b = np.asarray(o["a"], float), np.asarray(o["b"], float)
        out.update(tipo="linha", titulo="Propriedades da linha", comprimento=float(np.linalg.norm(b - a)),
                   angulo=angulo_no_plano(plano, a, b) if plano is not None else None,
                   a=para2(a), b=para2(b), a3=a, b3=b, construcao=bool(o.get("construcao")),
                   centro=bool(o.get("centro")), perfil=o.get("perfil") or "", plano=o.get("plano") or "")
    elif k == "A":
        out.update(tipo="arco", titulo="Propriedades do círculo" if o.get("circulo") else "Propriedades do arco",
                   raio=R.raio(o), c=para2(o["c"]), a=para2(o["a"]), b=para2(o["b"]),
                   circulo=bool(o.get("circulo")), construcao=bool(o.get("construcao")),
                   perfil=o.get("perfil") or "", plano=o.get("plano") or "")
    else:
        out.update(tipo="ponto", titulo="Propriedades do ponto", p=para2(o["p"]), p3=np.asarray(o["p"], float),
                   xyz=plano is None, plano=o.get("plano") or "")
    return out


def propriedades_ponto(m, plano: Plano | None, ref: str, st: dict | None = None) -> dict | None:
    """Ponto solto ("P3") ou ponta de linha/arco ("L5.a", "A2.c"): coordenadas como o PropertyManager "Ponto" do
    SOLIDWORKS — X, Y, Z no esboço 3D (plano None), (u, v) no esboço 2D. Ponto médio ("L5.m") não é ponto editável."""
    k, _, ext = R.separar(ref)
    if k == "P":
        return propriedades(m, plano, ref, st)
    if k not in ("L", "A") or ext not in ("a", "b", "c"):
        return None
    e = esboco_do_modelo(m)
    o = R.entidade(e, _base(ref))
    if o is None:
        return None
    q = R.coord(e, ref)
    est = estado_de(m, ref, st)
    return {"ref": ref, "nome": nome_ref(ref), "tipo": "ponto", "titulo": "Propriedades do ponto",
            "relacoes": relacoes_de(m, ref), "estado": est, "estado_txt": ESTADO_TXT.get(est, "—"),
            "p": plano.para_2d(q) if plano is not None else q[:2], "p3": q, "xyz": plano is None,
            "perfil": o.get("perfil") or "", "plano": o.get("plano") or ""}


def mover_ponto(m, plano: Plano | None, ref: str, valor) -> dict:
    """Coordenadas digitadas no painel → o ponto anda respeitando as relações (as linhas ligadas a ele vão junto).
    valor = (X, Y, Z) no esboço 3D ou (u, v) no plano. ValueError se as relações/cotas não deixam."""
    e = esboco_do_modelo(m)
    if R.entidade(e, _base(ref)) is None:
        raise ValueError(f"{ref} não existe")
    antigo = R.coord(e, ref).copy()
    novo = plano.para_3d(np.asarray(valor, float)) if plano is not None else np.asarray(valor, float)
    if np.linalg.norm(novo - antigo) <= 1e-6:
        return {"mudou": 0}
    R.arrastar(m, antigo, novo)
    return {"mudou": 1}


def mudar_linha_3d(m, ref: str, comprimento: float) -> dict:
    """Esboço 3D: comprimento digitado → a ponta b anda na direção a→b (a fica), respeitando as relações."""
    o = R.entidade(esboco_do_modelo(m), _base(ref))
    if o is None:
        raise ValueError(f"{ref} não existe")
    if o.get("perfil"):
        raise ValueError(f"{ref} já é membro ({o['perfil']}): mude a barra, não a linha")
    a, b = np.asarray(o["a"], float), np.asarray(o["b"], float)
    L0, L = float(np.linalg.norm(b - a)), float(comprimento)
    if L <= 0.5 or L0 <= 1e-9:
        raise ValueError("comprimento tem de ser positivo")
    if abs(L - L0) <= 1e-6:
        return {"mudou": 0}
    R.arrastar(m, b.copy(), a + (b - a) * (L / L0))
    return {"mudou": 1}


def mudar_linha(m, plano: Plano, ref: str, comprimento: float | None = None, angulo: float | None = None,
                a=None, b=None) -> dict:
    """Muda comprimento/ângulo (a ponta b anda; a fica) ou as pontas (uv) de uma linha, respeitando as relações.
    ValueError se as relações/cotas não deixam."""
    e = esboco_do_modelo(m)
    o = R.entidade(e, _base(ref))
    if o is None:
        raise ValueError(f"{ref} não existe")
    if o.get("perfil"):
        raise ValueError(f"{ref} já é membro ({o['perfil']}): mude a barra, não a linha")
    A2, B2 = plano.para_2d(o["a"]), plano.para_2d(o["b"])
    feitos = 0
    if a is not None and np.linalg.norm(np.asarray(a, float) - A2) > 1e-6:
        R.arrastar(m, o["a"].copy(), plano.para_3d(np.asarray(a, float)))
        feitos += 1
        o = R.entidade(esboco_do_modelo(m), _base(ref))
        A2, B2 = plano.para_2d(o["a"]), plano.para_2d(o["b"])
    if b is not None:
        B_novo = np.asarray(b, float)
    elif comprimento is not None or angulo is not None:
        L = float(np.linalg.norm(B2 - A2)) if comprimento is None else float(comprimento)
        if L <= 0.5:
            raise ValueError("comprimento tem de ser positivo")
        t = np.radians(angulo) if angulo is not None else np.arctan2(*(B2 - A2)[::-1])
        B_novo = A2 + L * np.array([np.cos(t), np.sin(t)])
    else:
        B_novo = B2
    if np.linalg.norm(B_novo - B2) > 1e-6:
        R.arrastar(m, o["b"].copy(), plano.para_3d(B_novo))
        feitos += 1
    return {"mudou": feitos}


# ---------------------------------------------------------------- várias entidades (PropertyManager "Propriedades")

PONTA = {"a": "início", "b": "fim", "c": "centro"}


def nome_ref(ref: str) -> str:
    """Nome como na lista "Entidades selecionadas" do SW: Linha3, Ponto4, Arco2, Ponto (L3 fim), Origem."""
    if ref == "O":
        return "Origem"
    base, _, ponta = ref.partition(".")
    k, i, _ = R.separar(base)
    if ponta:
        return f"Ponto ({base} {PONTA.get(ponta, ponta)})"
    return {"L": "Linha", "A": "Arco", "P": "Ponto"}.get(k, k) + str(i)


def relacoes_da_selecao(m, refs: list[str]) -> list[tuple[str, int, str]]:
    """Relações e cotas que envolvem qualquer entidade selecionada (sem repetir)."""
    out, vistos = [], set()
    for r in refs:
        if r == "O":
            continue
        for t, k, txt in relacoes_de(m, r):
            if (t, k) not in vistos:
                vistos.add((t, k))
                out.append((t, k, txt))
    return out


def estado_da_selecao(m, refs: list[str], st: dict | None = None) -> str | None:
    """Pior estado entre as entidades: conflito > subdefinida > definida (None com esboço vazio)."""
    est = [estado_de(m, r, st) for r in refs if r != "O"]
    est = [e for e in est if e is not None]
    if not est:
        return None
    return "conf" if "conf" in est else ("sub" if "sub" in est else "def")
