"""Elementos de cálculo que não são fabricados — ficam fora da lista de detalhamento, da consolidada, do peso do
carimbo e dos balões (o SOLIDWORKS não os tem). Critério (o primeiro que valer):

- "cabo": barra marcada como cabo/linga (só tração, içamento), ou seção/material com nome de cabo/linga/eslinga;
- "rigido": link/barra rígida — modificador de rigidez fictício (AMod, I2Mod, I3Mod ou JMod ≥ 10), material com
  E ≥ 10× o do aço, área < 1 mm² ou nome "RIGID"/"LINK";
- "ficticio": barra de rigidez ~0 (material com E < 1 000 MPa) ou nome "DUMMY"/"FICT" — só distribui carga;
- "sem_peso": material de peso específico ~0 (barra de material sem peso: a massa já entra noutro elemento).

Só o detalhamento usa (a Lista de material das outras abas lista tudo o que o modelo tem, como antes)."""
from __future__ import annotations

import re

import numpy as np

MOD_FICTICIO = 10.0
E_RIGIDO = 2.0e6           # MPa: 10× o aço
E_FICTICIO = 1.0e3         # MPa: abaixo disso nenhum material de estrutura (madeira ~10 000)
GAMA_ZERO = 1e-9           # N/mm³ (aço ~7,7e-5)
_CABO = re.compile(r"CABO|LINGA|SLING|CABLE|WIRE", re.I)
_RIGIDO = re.compile(r"RIGID|\bRIG\b|LINK", re.I)
_FICTICIO = re.compile(r"DUMMY|FICT", re.I)


def _f(v, padrao=0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return padrao


def motivo_secao(m, nome: str) -> str | None:
    """Por que as barras desta seção não são fabricadas (None = são)."""
    s = m.secoes.get(nome) or {}
    mat_nome = str(s.get("Material") or "")
    mat = (getattr(m, "materiais", None) or {}).get(mat_nome) or {}
    if _CABO.search(nome) or _CABO.search(mat_nome):
        return "cabo"
    mods = [_f(s.get(k), 1.0) for k in ("AMod", "I2Mod", "I3Mod", "JMod")]
    if (max(mods) >= MOD_FICTICIO or _f(mat.get("E")) >= E_RIGIDO or 0 < _f(s.get("Area"), 1.0) < 1.0
            or _RIGIDO.search(nome) or _RIGIDO.search(mat_nome)):
        return "rigido"
    if 0 < _f(mat.get("E"), E_FICTICIO) < E_FICTICIO or _FICTICIO.search(nome) or _FICTICIO.search(mat_nome):
        return "ficticio"
    if mat and _f(mat.get("gama"), 1.0) <= GAMA_ZERO:
        return "sem_peso"
    return None


def motivo_barra(m, f) -> str | None:
    b = m.barras.get(f) or {}
    if b.get("cabo") or b.get("linga"):
        return "cabo"
    return motivo_secao(m, str(b.get("secao") or ""))


def classificador(m):
    """motivo(item) dos itens da lista de material (nucleo/lista_material): perfil pela seção; acessório "Linga" é
    cabo; abraçadeira num nó onde chega elemento de cálculo e os tubos reais são um só (alinhados) é dele também."""
    nos: dict = {}

    def _no(j):
        if not nos:
            for f, b in m.barras.items():
                for k in (b["i"], b["j"]):
                    nos.setdefault(k, []).append(f)
        fs = nos.get(j) or []
        aux = [motivo_barra(m, f) for f in fs if motivo_barra(m, f)]
        if not aux:
            return None
        ds = []
        for f in fs:
            s = m.secoes.get(m.barras[f].get("secao")) or {}
            if motivo_barra(m, f) or str(s.get("Shape")) != "Pipe":
                continue
            d = np.subtract(m.juntas[m.barras[f]["j"]], m.juntas[m.barras[f]["i"]])
            ds.append(d / (np.linalg.norm(d) or 1.0))
        cruz = any(abs(float(np.dot(a, c))) < 0.99 for a in ds for c in ds)
        return None if cruz else aux[0]

    def motivo(it: dict) -> str | None:
        if it.get("tipo") == "perfil":
            return motivo_secao(m, str(it.get("secao") or ""))
        if it.get("tipo") == "acessorio" and it.get("nome") == "Linga":
            return "cabo"
        if it.get("tipo") == "acessorio" and it.get("nome") == "Abraçadeira" and it.get("no") is not None:
            return _no(it["no"])
        return None
    return motivo


def desenhadas(m, barras: list) -> list:
    """As barras que aparecem nas vistas: sem cabos, links rígidos e barras fictícias; a de material sem peso
    continua (é a peça real, sem massa na lista)."""
    return [f for f in barras if motivo_barra(m, f) not in ("cabo", "rigido", "ficticio")]
