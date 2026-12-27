"""Mostrar / ocultar itens da árvore na vista (o "olho" do FeatureManager, como Show/Hide do SOLIDWORKS — 23/dez).

m.ocultos_vista = {chave da árvore} — as mesmas chaves de interface/estudo_pm/arvore.py: ("plano", nome),
("esboco", nome), ("origem",), ("grupo_pecas",), ("membro", perfil, inserção, ângulo), ("trelica", nome),
("chapa", nome), ("laje", nome), ("acessorio", nome), ("grupo_areas",), ("area", k), ("grupo_fix",),
("fixacao", j), ("grupo_sapatas",), ("sapata", j), ("grupo_lingas",), ("linga", f), ("grupo_cargas",),
("padrao", nome). É só de vista: a análise usa o modelo inteiro.

filtrar(m) devolve uma cópia rasa do modelo sem o que está oculto (o mesmo recurso de nucleo/linha_tempo.ate):
a janela desenha a cópia, e o que não é desenhado também não é clicável (seleção por ator na vista).
Gravado no .$2k na tabela própria OPENSEES INTERFACE - VISIBILIDADE (Item = a chave codificada); arquivo antigo
sem a tabela abre com tudo visível; a gravação "limpa" para o SAP2000 deixa a tabela de fora."""
from __future__ import annotations

import ast
import copy
from urllib.parse import quote, unquote

TABELA = "OPENSEES INTERFACE - VISIBILIDADE"
TIPOS = ("plano", "esboco", "origem", "grupo_pecas", "membro", "trelica", "chapa", "laje", "acessorio",
         "grupo_areas", "area", "grupo_fix", "fixacao", "grupo_sapatas", "sapata", "grupo_lingas", "linga",
         "grupo_cargas", "padrao")
PASTAS = {"grupo_pecas": "membro", "grupo_fix": "fixacao", "grupo_sapatas": "sapata", "grupo_lingas": "linga",
          "grupo_cargas": "padrao", "grupo_areas": "area"}


def ocultavel(ch) -> bool:
    return bool(ch) and ch[0] in TIPOS


def ocultos(m) -> set:
    """O conjunto do modelo (criado vazio se faltar — modelos antigos)."""
    s = getattr(m, "ocultos_vista", None)
    if not isinstance(s, set):
        s = set()
        m.ocultos_vista = s
    return s


def pasta_de(ch) -> tuple | None:
    """Pasta da árvore que contém o item (("membro", …) → ("grupo_pecas",)); None se não tem."""
    p = next((p for p, t in PASTAS.items() if t == tuple(ch)[0]), None)
    return (p,) if p else None


def oculto(m, ch) -> bool:
    """O item ou a pasta dele está oculto."""
    s = getattr(m, "ocultos_vista", None) or set()
    ch = tuple(ch)
    return ch in s or pasta_de(ch) in s


def alternar(m, ch) -> bool:
    """Oculta ↔ mostra; devolve True se ficou oculto."""
    s, ch = ocultos(m), tuple(ch)
    if ch in s:
        s.discard(ch)
        return False
    s.add(ch)
    return True


def definir(m, ch, ocultar: bool) -> None:
    (ocultos(m).add if ocultar else ocultos(m).discard)(tuple(ch))


def padroes_ocultos(m) -> set:
    s = getattr(m, "ocultos_vista", None) or set()
    return set(m.padroes) if ("grupo_cargas",) in s else {c[1] for c in s if c[0] == "padrao"}


def barras_ocultas(m) -> set:
    """Barras que não são desenhadas: membros, treliças e lingas ocultos (ou as pastas deles)."""
    s = getattr(m, "ocultos_vista", None) or set()
    if not s:
        return set()
    out = set()
    lingas = {f for f, b in m.barras.items() if b.get("linga")}
    if ("grupo_pecas",) in s:
        out |= set(m.barras) - lingas
    mem = [c[1:] for c in s if c[0] == "membro"]
    if mem:
        from nucleo.arvore_modelo import grupos_membros
        g = grupos_membros(m)
        out |= {f for c in mem for f in g.get(tuple(c), [])}
    tre = {c[1] for c in s if c[0] == "trelica"}
    if tre:
        from nucleo import trelica3d as T3
        from nucleo.esboco import esboco_do_modelo
        out |= {f for t in T3.lista(esboco_do_modelo(m)) if t["nome"] in tre for f in t.get("barras", [])}
    out |= lingas if ("grupo_lingas",) in s else {c[1] for c in s if c[0] == "linga"}
    return out & set(m.barras)


def chapas_ocultas(m) -> set:
    s = getattr(m, "ocultos_vista", None) or set()
    return {c[1] for c in s if c[0] in ("chapa", "laje")}


def acessorios_ocultos(m) -> set:
    s = getattr(m, "ocultos_vista", None) or set()
    return {c[1] for c in s if c[0] == "acessorio"}


def esbocos_ocultos(m) -> set:
    """Nomes dos esboços e planos ocultos (as linhas soltas de um plano têm o nome do plano em ln["plano"])."""
    s = getattr(m, "ocultos_vista", None) or set()
    return {c[1] for c in s if c[0] in ("esboco", "plano")}


def linha_oculta(ln: dict, nomes: set) -> bool:
    """Linha de um esboço oculto, ou solta num plano oculto (o Esboço 3D é o "plano" Esboço 3D)."""
    if not nomes:
        return False
    if ln.get("esboco"):
        return ln["esboco"] in nomes
    return ln.get("plano") in nomes


def filtrar(m):
    """Cópia rasa do modelo sem os itens ocultos (só para desenhar; o modelo não muda). Sem nada oculto: o próprio m."""
    s = getattr(m, "ocultos_vista", None) or set()
    if not s:
        return m
    v = copy.copy(m)
    fora = barras_ocultas(m)
    v.barras = {f: b for f, b in m.barras.items() if f not in fora}
    chs = chapas_ocultas(m)
    areas_fora = {int(c[1]) for c in s if c[0] == "area"}
    soltas = ("grupo_areas",) in s
    v.areas = {k: a for k, a in m.areas.items()
               if a.get("chapa") not in chs and k not in areas_fora and not (soltas and not a.get("chapa"))}
    if ("grupo_fix",) in s:
        v.restricoes = {}
    else:
        jf = {c[1] for c in s if c[0] == "fixacao"}
        v.restricoes = {j: r for j, r in m.restricoes.items() if j not in jf}
    sps = getattr(m, "sapatas", None)
    if sps:
        js = set(sps) if ("grupo_sapatas",) in s else {c[1] for c in s if c[0] == "sapata"}
        v.sapatas = {j: x for j, x in sps.items() if j not in js}
    pads = padroes_ocultos(m)
    v.padroes = {}
    for nome, p in m.padroes.items():
        q = copy.copy(p)
        if nome in pads:
            q.nos, q.barras, q.pontos, q.areas, q.momentos = [], [], [], [], []
        else:
            q.barras = [c for c in p.barras if c.barra in v.barras]
            q.pontos = [c for c in p.pontos if c.barra in v.barras]
            q.momentos = [c for c in getattr(p, "momentos", []) if c.barra in v.barras]
        v.padroes[nome] = q
    e0 = getattr(m, "esboco", None) or {}
    if e0 and (chs or acessorios_ocultos(m) or fora):
        e = dict(e0)
        acc = acessorios_ocultos(m)
        e["acessorios"] = [a for a in e0.get("acessorios", []) if a["nome"] not in acc
                           and all(f in v.barras for f in a.get("barras", []))]
        e["chapas"] = [c for c in e0.get("chapas", []) if c["nome"] not in chs]
        v.esboco = e
    return v


def _cod(ch) -> str:
    return "~" + quote(repr(tuple(ch)), safe="")


def linhas_s2k(m) -> list[dict]:
    s = getattr(m, "ocultos_vista", None) or set()
    return [{"Item": _cod(c)} for c in sorted(s, key=repr) if ocultavel(c)]


def ler_s2k(linhas) -> set:
    out = set()
    for r in linhas or []:
        t = str(r.get("Item") or "")
        if not t.startswith("~"):
            continue
        try:
            ch = ast.literal_eval(unquote(t[1:]))
        except (ValueError, SyntaxError):
            continue
        if isinstance(ch, tuple) and ocultavel(ch):
            out.add(ch)
    return out
