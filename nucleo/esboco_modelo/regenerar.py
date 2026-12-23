"""Geometria de referência paramétrica, como no SOLIDWORKS (23/dez: "se eu colocar o plano como referência num ponto e
modificar o ponto o plano tem que ir junto"). Sem Qt.

- Plano criado por referências (PropertyManager Plano) guarda as referências (``Plano.refs``: os itens do painel,
  ``idx`` = qual dos n planos, ``inv`` = normal invertida). ``regenerar`` refaz cada um na ordem de criação (cadeia:
  B afastado de A, A por um ponto) e leva junto o que está no plano: linhas, arcos, pontos, lugar das cotas e os nós
  do modelo nas pontas de membro. Plano sem referências (arquivo antigo, plano de face) fica parado. Referência que
  sumiu: o plano fica onde está e ``erro_plano`` dá a mensagem (erro vermelho da árvore).
- Linha convertida (Converter entidades): ``ln["ref_linha"] = {"id": linha de origem}`` — é a projeção da origem no
  plano dela, refeita quando a origem muda ("Em aresta" do SW). Origem apagada: fica onde está, com erro.
Chamado depois de cada resolução do esboço (Sistema.aplicar), de cada arrasto e pela janela quando o modelo muda."""
from __future__ import annotations

import json
from urllib.parse import quote, unquote

import numpy as np

_OCUPADO = [False]
TOL = 1e-6


def _e(m):
    from .linhas import esboco_do_modelo
    return esboco_do_modelo(m)


# ---- planos -------------------------------------------------------------------------------------------------------
def _novo_plano(m, p):
    """O plano refeito pelas referências guardadas (ValueError se não dá)."""
    from .plano_ref import _geo, _inverter_normal, _resolver
    if any(x["ref"].get("tipo") == "plano" and x["ref"].get("nome") == p.nome for x in p.refs):
        raise ValueError("o plano é referência dele mesmo")
    geo = [_geo(m, x["ref"]) for x in p.refs]
    ps = _resolver(p.refs, geo)
    if len(ps) <= p.idx:
        raise ValueError("as referências não definem mais o plano")
    q = ps[p.idx]
    return _inverter_normal(q) if p.inv else q


def erro_plano(m, p) -> str | None:
    """Mensagem do erro da árvore se uma referência do plano não existe mais (None se está tudo lá)."""
    if not getattr(p, "refs", None):
        return None
    try:
        _novo_plano(m, p)
    except (ValueError, KeyError, IndexError) as ex:
        return f"{p.nome}: {ex}"
    return None


def _mesmo(p, q) -> bool:
    return (abs(float(p.normal @ q.normal) - 1.0) < 1e-9 and abs(p.distancia(q.origem)) < TOL
            and np.allclose(p.u, q.u, atol=1e-9))


def _levar(m, velho, novo, nome) -> list:
    """Leva o que está no plano `nome` de `velho` para `novo` (mesma posição relativa). Devolve [(antes, depois)]."""
    e = _e(m)

    def f(q):
        d = np.asarray(q, float) - velho.origem
        return novo.origem + novo.u * float(d @ velho.u) + novo.v * float(d @ velho.v) + \
            novo.normal * float(d @ velho.normal)
    andou = []
    for grupo, chaves in (("linhas", ("a", "b")), ("arcos", ("c", "a", "b")), ("pontos", ("p",))):
        for o in e[grupo]:
            if o.get("plano") != nome:
                continue
            for k in chaves:
                if abs(velho.distancia(o[k])) > 0.5:           # já saiu do plano (andou junto com a referência)
                    continue
                q1 = f(o[k])
                andou.append((np.asarray(o[k], float).copy(), q1))
                o[k] = q1
            if grupo == "arcos" and "n" in o:
                o["n"] = novo.normal * (1.0 if float(np.asarray(o["n"]) @ velho.normal) >= 0 else -1.0)
    no_plano = {f"{g[0].upper()}{o['id']}" for g in ("linhas", "arcos", "pontos") for o in e[g]
                if o.get("plano") == nome}
    for c in e.get("cotas", []):
        if c.get("pos") is not None and all(r.split(".")[0] in no_plano for r in c["refs"]):
            c["pos"] = f(c["pos"])
    return andou


def _planos(m) -> int:
    from .planos import Plano
    mudou = 0
    for p in _e(m)["planos"]:
        if not getattr(p, "refs", None):
            continue
        try:
            q = _novo_plano(m, p)
        except (ValueError, KeyError, IndexError):
            continue                                        # referência quebrada: fica (erro na árvore)
        if _mesmo(p, q):
            continue
        velho = Plano(p.nome, p.origem.copy(), p.u.copy(), p.v.copy())
        p.origem, p.u, p.v = q.origem.copy(), q.u.copy(), q.v.copy()
        _mover_nos(m, _levar(m, velho, p, p.nome))
        mudou += 1
    return mudou


# ---- linhas convertidas -------------------------------------------------------------------------------------------
def origem_da(m, ln) -> dict | None:
    r = ln.get("ref_linha")
    return None if not r else next((x for x in _e(m)["linhas"] if x["id"] == r["id"]), None)


def _convertidas(m) -> int:
    from .linhas import planos_do_modelo
    planos = {p.nome: p for p in planos_do_modelo(m)}
    mudou = 0
    for ln in _e(m)["linhas"]:
        o = origem_da(m, ln)
        p = planos.get(ln.get("plano"))
        if o is None or p is None:
            continue
        a, b = (np.asarray(o[k], float) - p.distancia(o[k]) * p.normal for k in ("a", "b"))
        if np.allclose(a, ln["a"], atol=TOL) and np.allclose(b, ln["b"], atol=TOL):
            continue
        andou = [(np.asarray(ln["a"], float).copy(), a), (np.asarray(ln["b"], float).copy(), b)]
        ln["a"], ln["b"] = a, b
        _mover_nos(m, andou)
        mudou += 1
    return mudou


def converter(m, plano, linhas: list[int], esboco: str | None = None) -> list[str]:
    """Converter entidades com vínculo: cada linha (índice) de outro plano vira a projeção dela neste plano, presa
    à origem. Linha que já foi convertida neste esboço não repete; projeção que vira ponto é pulada."""
    from .linhas import nova_linha
    e = _e(m)
    ja = {(x["ref_linha"]["id"], x.get("esboco")) for x in e["linhas"] if x.get("ref_linha")}
    novas = []
    for k in linhas:
        o = e["linhas"][k]
        a, b = (np.asarray(o[c], float) - plano.distancia(o[c]) * plano.normal for c in ("a", "b"))
        if np.linalg.norm(b - a) <= 0.5 or (o["id"], esboco) in ja:
            continue
        ln = nova_linha(e, a, b, plano.nome)
        ln["ref_linha"] = {"id": int(o["id"])}
        if esboco:
            ln["esboco"] = esboco
        novas.append(f"L{ln['id']}")
    return novas


def quebrar(m, ids) -> int:
    """Quebrar a referência (SW Break): a linha fica onde está, como linha comum."""
    n = 0
    for ln in _e(m)["linhas"]:
        if ln["id"] in set(ids) and ln.pop("ref_linha", None) is not None:
            n += 1
    return n


def referencias_do_esboco(m, nome: str) -> list[dict]:
    """Referências externas do esboço (SW List External Refs): o plano dele (se tem referências) e cada linha
    convertida → {"tipo": "plano"|"convertida", "texto", "id" (linha), "origem" (id da origem), "ok"}."""
    from .plano_ref import texto_ref
    e = _e(m)
    out = []
    s = next((x for x in e.get("esbocos", []) if x["nome"] == nome), None)
    p = next((q for q in e["planos"] if s is not None and q.nome == s["plano"]), None)
    if p is not None and getattr(p, "refs", None):
        out.append({"tipo": "plano", "texto": f"{p.nome} ← " + ", ".join(texto_ref(m, x["ref"]) for x in p.refs),
                    "nome": p.nome, "ok": erro_plano(m, p) is None})
    for ln in e["linhas"]:
        if ln.get("ref_linha") and ln.get("esboco") == nome:
            o = origem_da(m, ln)
            out.append({"tipo": "convertida", "id": ln["id"], "origem": ln["ref_linha"]["id"], "ok": o is not None,
                        "texto": f"L{ln['id']} — Em aresta de L{ln['ref_linha']['id']}"
                                 + ("" if o is not None else " (não existe mais)")})
    return out


# ---- tudo ---------------------------------------------------------------------------------------------------------
def _mover_nos(m, andou):
    from nucleo.relacoes.operacoes import _mover_nos as mover
    if getattr(m, "juntas", None) is not None:
        mover(m, andou)


def regenerar(m) -> int:
    """Refaz planos e linhas convertidas até parar de mudar (cadeias); o que depende deles no esboço (cotas,
    relações) é resolvido de novo. Devolve quantas referências mudaram."""
    if _OCUPADO[0] or getattr(m, "esboco", None) is None:
        return 0
    e = _e(m)
    if not any(getattr(p, "refs", None) for p in e["planos"]) and not any(x.get("ref_linha") for x in e["linhas"]):
        return 0
    _OCUPADO[0] = True
    total = 0
    try:
        for _ in range(len(e["planos"]) + 2):
            n = _planos(m) + _convertidas(m)
            total += n
            if not n:
                break
        if total and (e.get("relacoes") or e.get("cotas")):
            from nucleo.relacoes.operacoes import resolver
            try:
                resolver(m)
            except ValueError:
                pass
    finally:
        _OCUPADO[0] = False
    return total


# ---- arquivo (.$2k) -----------------------------------------------------------------------------------------------
def _limpo(v):
    if isinstance(v, dict):
        return {k: _limpo(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [_limpo(x) for x in v]
    if isinstance(v, (np.floating, np.integer)):
        return v.item()
    return v


def texto_refs(p) -> str:
    """Referências do plano para a tabela de planos: JSON codificado (sem espaço nem aspas) ou "-"."""
    if not getattr(p, "refs", None):
        return "-"
    return quote(json.dumps({"refs": _limpo(p.refs), "idx": p.idx, "inv": bool(p.inv)}, separators=(",", ":")),
                 safe="")


def ler_refs(p, txt) -> None:
    s = str(txt or "-")
    if s in ("-", "", "nan"):
        return
    d = json.loads(unquote(s))
    p.refs, p.idx, p.inv = d["refs"], int(d.get("idx", 0)), bool(d.get("inv", False))
