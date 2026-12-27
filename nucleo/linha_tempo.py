"""Linha do tempo do modelo (como a árvore do SOLIDWORKS, pedido de 15/dez): cada coisa criada ganha um carimbo
crescente — esboço, barra (membro, treliça, torre, andaime, cabo), chapa, acessório, apoio e carga (por padrão de
carga). Editando um esboço, a vista mostra só o que veio ANTES dele: o perfil feito depois do esboço some (volta ao
sair do esboço); o feito antes continua. Coisa sem carimbo (arquivo antigo) conta como "antes de tudo".

Treliça/torre/andaime guardam o carimbo de quando foram criados: refazer a feature não a move no tempo (as barras
novas recebem o carimbo dela). Guardado em m.tempo = {"n": contador, "apoios": {nó: t}, "cargas": {padrão: t}} e no
"t" de cada barra, esboço, chapa, acessório e feature; no .$2k, tabela "OPENSEES INTERFACE - TEMPO"."""
from __future__ import annotations

import copy

TABELA = "OPENSEES INTERFACE - TEMPO"


def _tempo(m) -> dict:
    t = getattr(m, "tempo", None)
    if not isinstance(t, dict):
        t = m.tempo = {}
    return t


def agora(m) -> int:
    """Próximo carimbo."""
    t = _tempo(m)
    t["n"] = int(t.get("n", 0)) + 1
    return t["n"]


def apoio(m, j: int, t: int | None = None):
    _tempo(m).setdefault("apoios", {})[int(j)] = agora(m) if t is None else t


def carga(m, padrao: str):
    _tempo(m).setdefault("cargas", {})[padrao] = agora(m)


def do_esboco(m, nome: str | None) -> int | None:
    """Carimbo do esboço (None: sem carimbo — nada a esconder)."""
    e = getattr(m, "esboco", None) or {}
    s = next((s for s in e.get("esbocos", []) if s["nome"] == nome), None) if nome else None
    return s.get("t") if s else None


def ate(m, limite: int):
    """Cópia rasa do modelo só com o que veio antes do carimbo `limite` (para desenhar; não muda o modelo)."""
    t = _tempo(m)
    e0 = getattr(m, "esboco", None) or {}
    chapas = {c["nome"]: c.get("t", 0) for c in e0.get("chapas", [])}
    v = copy.copy(m)
    v.barras = {f: b for f, b in m.barras.items() if b.get("t", 0) <= limite}
    v.areas = {k: a for k, a in m.areas.items() if max(a.get("t", 0), chapas.get(a.get("chapa"), 0)) <= limite}
    ap = t.get("apoios", {})
    v.restricoes = {j: r for j, r in m.restricoes.items() if ap.get(j, 0) <= limite}
    cg = t.get("cargas", {})
    v.padroes = {}
    for nome, p in m.padroes.items():
        if cg.get(nome, 0) <= limite:
            v.padroes[nome] = p
        else:                                                  # padrão com carga posterior: vazio na vista
            q = copy.copy(p)
            q.nos, q.barras, q.pontos, q.areas, q.momentos = [], [], [], [], []
            v.padroes[nome] = q
    if e0:
        e = dict(e0)
        e["acessorios"] = [a for a in e0.get("acessorios", []) if a.get("t", 0) <= limite
                           and all(f in v.barras for f in a.get("barras", []))]
        e["chapas"] = [c for c in e0.get("chapas", []) if c.get("t", 0) <= limite]
        v.esboco = e
    return v


def linhas_s2k(m, nome_barra, nome_no) -> list[dict]:
    t = _tempo(m)
    e = getattr(m, "esboco", None) or {}
    out = [{"Tipo": "contador", "Nome": "-", "T": int(t.get("n", 0))}]
    out += [{"Tipo": "barra", "Nome": nome_barra(f), "T": b["t"]} for f, b in sorted(m.barras.items()) if b.get("t")]
    for tipo, chave in (("esboco", "esbocos"), ("chapa", "chapas"), ("acessorio", "acessorios"),
                        ("feature", "trelicas")):
        out += [{"Tipo": tipo, "Nome": x["nome"], "T": x["t"]} for x in e.get(chave, []) if x.get("t")]
    out += [{"Tipo": "apoio", "Nome": nome_no(j), "T": v} for j, v in sorted(t.get("apoios", {}).items())
            if j in m.juntas]
    out += [{"Tipo": "carga", "Nome": p, "T": v} for p, v in sorted(t.get("cargas", {}).items()) if p in m.padroes]
    return out if len(out) > 1 else []


def ler_s2k(m, linhas: list[dict] | None, barra, no) -> None:
    """Põe os carimbos de volta (depois de lidas as barras e o esboço)."""
    t = _tempo(m)
    e = getattr(m, "esboco", None) or {}
    por_nome = {tipo: {x["nome"]: x for x in e.get(chave, [])} for tipo, chave in
                (("esboco", "esbocos"), ("chapa", "chapas"), ("acessorio", "acessorios"), ("feature", "trelicas"))}
    for r in linhas or []:
        try:
            tipo, nome, v = str(r["Tipo"]), str(r["Nome"]), int(float(r["T"]))
            if tipo == "contador":
                t["n"] = max(int(t.get("n", 0)), v)
            elif tipo == "barra":
                f = barra(nome)
                if f in m.barras:
                    m.barras[f]["t"] = v
            elif tipo == "apoio":
                t.setdefault("apoios", {})[no(nome)] = v
            elif tipo == "carga":
                t.setdefault("cargas", {})[nome] = v
            elif nome in por_nome.get(tipo, {}):
                por_nome[tipo][nome]["t"] = v
        except (KeyError, ValueError):
            continue
