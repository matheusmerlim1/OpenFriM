"""Grupos de carga / de fixação e cor dos padrões no .$2k (23/dez): tabela própria OPENSEES INTERFACE - GRUPOS DE
CARGA (o SAP2000 não a conhece e o arquivo "só SAP2000" sai sem ela; as cargas e os apoios continuam nas tabelas do
SAP2000 de sempre). Linhas: Tipo=Cor (Padrao, Cor), Tipo=Carga (Padrao, Nome, Carga, Membros, Par) e Tipo=Fixacao
(Nome, Membros, Par). Membros = nomes dos nós/barras separados por ";"; Par = JSON. Arquivo sem a tabela: os grupos
saem das configurações idênticas (nucleo/carga_grupos)."""
from __future__ import annotations

import json

TABELA = "OPENSEES INTERFACE - GRUPOS DE CARGA"


def _membros(nomes) -> str:
    return ";".join(str(n) for n in nomes) or "-"


def linhas_s2k(m, nome_junta, nome_barra) -> list[dict]:
    out = []
    for p, pad in m.padroes.items():
        if getattr(pad, "cor", ""):
            out.append({"Tipo": "Cor", "Padrao": p, "Cor": pad.cor})
        for g in getattr(pad, "grupos", None) or []:
            nm = nome_junta if g.get("tipo") in ("no", "momento") else nome_barra
            out.append({"Tipo": "Carga", "Padrao": p, "Nome": g["nome"], "Carga": g["tipo"],
                        "Membros": _membros(nm(x) for x in g.get("membros", [])), "Par": g.get("par") or {}})
    for g in getattr(m, "grupos_fixacao", None) or []:
        out.append({"Tipo": "Fixacao", "Nome": g["nome"], "Membros": _membros(nome_junta(j) for j in g["membros"]),
                    "Par": g.get("par") or {}})
    return out


def _par(v) -> dict:
    if isinstance(v, dict):
        return v
    try:
        d = json.loads(str(v))
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def _ids(txt, rot) -> list:
    """Nomes "1;3;5" → nºs internos. O leitor guarda os nomes numéricos como número (1.0); os de texto, como texto."""
    out = []
    for s in str(txt).split(";"):
        s = s.strip()
        if not s or s == "-":
            continue
        tentativas = [s]
        try:
            tentativas.insert(0, float(s.replace(",", ".")))
        except ValueError:
            pass
        for v in tentativas:
            try:
                out.append(rot(v))
                break
            except (KeyError, ValueError):
                continue
    return out


def ler_s2k(m, linhas: list[dict] | None, rj, rf) -> None:
    """Põe a cor e os grupos gravados nos padrões e em m.grupos_fixacao (o que não existe mais fica de fora)."""
    fix = []
    for r in linhas or []:
        t = str(r.get("Tipo", ""))
        pad = m.padroes.get(str(r.get("Padrao", "")))
        if t == "Cor" and pad is not None:
            pad.cor = str(r.get("Cor", ""))
        elif t == "Carga" and pad is not None:
            tipo = str(r.get("Carga", ""))
            ids = _ids(r.get("Membros", ""), rj if tipo in ("no", "momento") else rf)
            pad.grupos.append({"nome": str(r.get("Nome", "")), "tipo": tipo, "par": _par(r.get("Par")),
                               "membros": ids})
        elif t == "Fixacao":
            fix.append({"nome": str(r.get("Nome", "")), "par": _par(r.get("Par")),
                        "membros": _ids(r.get("Membros", ""), rj)})
    m.grupos_fixacao = fix
