"""Grafo de referências entre os itens do modelo: quem depende de quem (o que a lista "And all dependent items" do
"Confirm Delete" do SOLIDWORKS mostra).

Vínculos cobertos (referência → dependente):
- plano → esboços no plano; linhas soltas (sem esboço) que só existem nele;
- esboço → chapas do esboço, furos (Hole Wizard) posicionados nele, treliças/andaimes feitos das linhas dele, barras
  (membros estruturais) sobre as linhas com perfil; linha → treliças que a usam e barras sobre ela;
- barras (membro, treliça, seção) → tratamentos de canto (ordem de corte e nó), acessórios (tampa, reforço, solda),
  Aparar/Estender (corpos e limites), chapas de barras, arestas de perfil usadas como referência no esboço; e, sempre
  junto (absorvidos), as cargas distribuídas/pontuais nas barras e os links dos nós que ficam soltos;
- material → seções e chapas do material; seção → barras;
- padrão → combinações que o usam e a carga de área definida numa chapa; combinação → combinações que a usam;
- chapa → recursos (corte, furo, chanfro; absorvidos); área → cargas de área (absorvidas).
Absorvido = sai junto em qualquer modo (não tem sentido sem o pai). Cada dependente: {"item", "vinculo", "absorvido",
"nivel"} — nivel 1 = direto."""
from __future__ import annotations

import numpy as np

from .itens import barras_do_item, chapa, esboco

TOL = 1.0


def _dep(item, vinculo, absorvido=False) -> dict:
    return {"item": tuple(item), "vinculo": vinculo, "absorvido": bool(absorvido)}


def barras_nas_linhas(m, linhas, tol: float = TOL) -> list[int]:
    """Barras com as duas pontas sobre alguma das linhas (dicts com "a", "b") — vetorizado."""
    if not linhas or not m.barras:
        return []
    fs = list(m.barras)
    P = [np.array([m.juntas[m.barras[f][e]] for f in fs], float) for e in ("i", "j")]
    sel = np.zeros(len(fs), bool)
    for ln in linhas:
        a, b = np.asarray(ln["a"], float), np.asarray(ln["b"], float)
        L = float(np.linalg.norm(b - a))
        if L < 1e-9:
            continue
        u = (b - a) / L
        ok = np.ones(len(fs), bool)
        for Q in P:
            d = Q - a
            s = d @ u
            ok &= (s >= -tol) & (s <= L + tol) & (np.linalg.norm(d - np.outer(s, u), axis=1) <= tol)
        sel |= ok
    return [f for f, k in zip(fs, sel) if k]


def nos_que_saem(m, F) -> set:
    """Nós que ficam soltos quando as barras F saem (mesma regra de arvore_modelo.excluir_barras)."""
    Fs = set(F)
    nos = {m.barras[f][e] for f in Fs if f in m.barras for e in ("i", "j")}
    usados = {b[e] for g, b in m.barras.items() if g not in Fs for e in ("i", "j")}
    carregados = {j for p in m.padroes.values() for j, _ in p.nos}
    return nos - usados - set(m.restricoes) - carregados


def _dep_barras(m, F) -> list[dict]:
    from nucleo import aparar_perfil as AP, cantos as K
    Fs = set(F)
    if not Fs:
        return []
    e = esboco(m)
    saem = nos_que_saem(m, Fs)
    out = []
    for c in K.lista(e):
        usa = Fs & set(c.get("ordem", []))
        if usa or c["no"] in saem:
            out.append(_dep(("canto", c["no"]), f"usa a barra {min(usa)}" if usa else f"no nó {c['no']}"))
    for a in e.get("acessorios", []):
        usa = Fs & set(a.get("barras", []))
        if usa or a.get("no") in saem:
            out.append(_dep(("acessorio", a["nome"]), f"usa a barra {min(usa)}" if usa else f"no nó {a.get('no')}"))
    for a in AP.lista(e):
        usa = Fs & {r["barra"] for r in list(a.get("corpos", [])) + list(a.get("limites", []))}
        if usa and not a.get("_previa"):
            out.append(_dep(("aparo", a["nome"]), f"corpo/limite = barra {min(usa)}"))
    for c in e.get("chapas", []):
        usa = Fs & set(c.get("barras") or [])
        if usa:
            out.append(_dep(("chapa", c["nome"]), f"contorno pela barra {min(usa)}"))
    for ln in e.get("linhas", []):
        r = ln.get("ref_perfil")
        if r and r.get("barra") in Fs:
            out.append(_dep(("aresta", ln.get("esboco") or ln.get("plano", ""), ln["id"]),
                            f"aresta da barra {r['barra']}"))
    for p, pad in m.padroes.items():
        for k, c in enumerate(pad.barras):
            if c.barra in Fs:
                out.append(_dep(("dist", p, k), f"na barra {c.barra}", True))
        for k, c in enumerate(pad.pontos):
            if c.barra in Fs:
                out.append(_dep(("pontual", p, k), f"na barra {c.barra}", True))
    for k, lk in m.links.items():
        if lk["i"] in saem or lk["j"] in saem:
            out.append(_dep(("link", k), "no nó que fica solto", True))
    return out


def _grupos_por_secao(m, F) -> list[tuple]:
    por: dict = {}
    for f in F:
        por.setdefault(m.barras[f].get("secao", ""), []).append(f)
    return [("barras", tuple(sorted(fs))) for _, fs in sorted(por.items())]


def _planos_que_usam(e, usa, de) -> list[dict]:
    """Planos por referências (regenerar.py) que usam o item."""
    return [_dep(("plano", p.nome), f"referência em {de}") for p in e.get("planos", [])
            if any(usa(x.get("ref") or {}) for x in (getattr(p, "refs", None) or []))]


def _dep_linhas(m, e, linhas, de: str) -> list[dict]:
    """Treliças que usam as linhas e barras sobre as linhas com perfil."""
    ids = {ln["id"] for ln in linhas}
    out = [_dep(("trelica", t["nome"]), f"feita das linhas de {de}") for t in e.get("trelicas", [])
           if ids & set(t.get("linhas", []))]
    out += [_dep(("convertida", ln.get("esboco") or ln.get("plano", ""), ln["id"]), f"convertida de {de}")
            for ln in e["linhas"] if (ln.get("ref_linha") or {}).get("id") in ids]
    out += _planos_que_usam(e, lambda r: (r.get("tipo") == "linha" and r.get("id") in ids) or
                            (r.get("tipo") == "ponto" and str(r.get("ref", ""))[:1] == "L"
                             and int(r["ref"][1:].split(".")[0]) in ids), de)
    F = barras_nas_linhas(m, [ln for ln in linhas if ln.get("perfil") and not ln.get("ref_perfil")])
    out += [_dep(g, f"perfil sobre as linhas de {de}") for g in _grupos_por_secao(m, F)]
    return out


def diretos(m, item) -> list[dict]:
    """Dependentes diretos do item (nível 1)."""
    t = item[0]
    e = esboco(m)
    if t == "plano":
        from nucleo.esboco_modelo.plano_ref import entidades_orfas
        out = [_dep(("esboco", s["nome"]), f"esboço no {item[1]}") for s in e.get("esbocos", [])
               if s["plano"] == item[1]]
        orf = entidades_orfas(m, item[1])
        if any(not e[k][i].get("esboco") for k, v in orf.items() for i in v):
            out.append(_dep(("entidades_plano", item[1]), "só existem neste plano"))
        return out + _planos_que_usam(e, lambda r: r.get("tipo") == "plano" and r.get("nome") == item[1], item[1])
    if t == "esboco":
        out = []
        for c in e.get("chapas", []):
            if c.get("esboco") == item[1]:
                out.append(_dep(("chapa", c["nome"]), f"contorno do {item[1]}"))
            for k, fe in enumerate(c.get("furos_esboco") or []):
                if fe["esboco"] == item[1]:
                    out.append(_dep(("recurso_chapa", c["nome"], "furos_esboco", k), f"centros no {item[1]}"))
        return out + _dep_linhas(m, e, [ln for ln in e["linhas"] if ln.get("esboco") == item[1]], item[1])
    if t == "linha":
        return _dep_linhas(m, e, [ln for ln in e["linhas"] if ln["id"] == item[2]], f"L{item[2]}")
    if t in ("membro", "membros", "barras", "trelica", "secao"):
        F = barras_do_item(m, item)
        if t == "secao":
            return [_dep(g, f"perfil {item[1]}") for g in _grupos_por_secao(m, F)]
        return _dep_barras(m, F)
    if t == "material":
        out = [_dep(("secao", s), f"material {item[1]}") for s, d in m.secoes.items() if d.get("Material") == item[1]]
        out += [_dep(("secao", s), f"armadura {item[1]}") for s, d in m.secoes.items()          # aço de armadura
                if d.get("Material") != item[1] and item[1] in {(d.get("Concreto") or {}).get(k)
                                                                 for k in ("aco_long", "aco_estribo")}]
        return out + [_dep(("chapa", c["nome"]), f"material {item[1]}") for c in e.get("chapas", [])
                      if c.get("material") == item[1] or (c.get("laje") or {}).get("aco") == item[1]]
    if t == "padrao":
        out = [_dep(("combo", c), f"usa {item[1]}") for c, d in m.combos.items()
               if any(q == item[1] for q, _ in d["casos"])]
        return out + [_dep(("chapa_carga", c["nome"]), f"carga no padrão {item[1]}") for c in e.get("chapas", [])
                      if (c.get("carga") or {}).get("padrao") == item[1]]
    if t == "combo":
        return [_dep(("combo", c), f"usa {item[1]}") for c, d in m.combos.items()
                if c != item[1] and any(q == item[1] for q, _ in d["casos"])]
    if t == "chapa":
        c = chapa(m, item[1]) or {}
        return [_dep(("recurso_chapa", item[1], ch, k), "recurso da chapa", True)
                for ch in ("cortes", "furos_assist", "chanfros", "furos_esboco") for k in range(len(c.get(ch) or []))]
    if t == "area":
        return [_dep(("carga_area", p, k), f"na área {item[1]}", True) for p, pad in m.padroes.items()
                for k, c in enumerate(getattr(pad, "areas", [])) if c.area == item[1]]
    if t == "fixacao" and item[1] in (getattr(m, "sapatas", None) or {}):    # a sapata sai junto com o apoio
        return [_dep(("sapata", item[1]), f"sapata no nó {item[1]}", True)]
    return []


def dependentes(m, item) -> list[dict]:
    """Dependentes diretos e transitivos (em largura; nivel = distância), sem repetir; absorvidos não se expandem."""
    vistos = {tuple(item)}
    out, fila = [], [(tuple(item), 0)]
    while fila:
        it, n = fila.pop(0)
        for d in diretos(m, it):
            if d["item"] in vistos:
                continue
            vistos.add(d["item"])
            d["nivel"] = n + 1
            out.append(d)
            if not d["absorvido"]:
                fila.append((d["item"], n + 1))
    return out


def mostra_dialogo(deps) -> bool:
    """O "Confirmar exclusão" aparece quando há dependente de verdade (não absorvido nem só linhas soltas do plano —
    essas têm a pergunta de antes)."""
    return any(not d["absorvido"] and d["item"][0] != "entidades_plano" for d in deps)
