"""Itens com referência quebrada (o erro vermelho do FeatureManager do SOLIDWORKS) e a mensagem "onde": o que o item
usava e não existe mais. Barato (conjuntos, sem geometria), para rodar a cada recarga da árvore.

Erros detectados: esboço sem o plano; chapa sem o esboço, sem barras do contorno ou sem o material; furo sem o
esboço; treliça/andaime sem as linhas; tratamento de canto sem o nó ou com barra que sumiu da ordem de corte;
acessório sem a barra ou o nó; Aparar/Estender com corpo/limite que não existe mais; membro estrutural cujas linhas
do esboço foram excluídas sem quebrar a referência ou cuja seção não existe; seção sem o material; aresta de perfil
sem a barra; combinação com padrão/combinação que não existe; fixação, link e cargas em nó/barra/área inexistente."""
from __future__ import annotations

from .itens import esboco


def _e(item, msg) -> dict:
    return {"item": tuple(item), "msg": msg}


def _plural(xs, um, varios) -> str:
    xs = sorted(xs)
    return f"{um} {xs[0]}" if len(xs) == 1 else f"{varios} {', '.join(map(str, xs))}"


def _esbocos_chapas(m, e, out):
    from nucleo.esboco import ESBOCO_3D
    planos = {p.nome for p in _planos(m)} | {ESBOCO_3D}
    nomes = {s["nome"] for s in e.get("esbocos", [])}
    for s in e.get("esbocos", []):
        if s["plano"] not in planos:
            out.append(_e(("esboco", s["nome"]), f"{s['nome']}: o plano {s['plano']} foi excluído"))
    for c in e.get("chapas", []):
        if c.get("esboco") and c["esboco"] not in nomes:
            out.append(_e(("chapa", c["nome"]), f"{c['nome']}: o esboço {c['esboco']} foi excluído"))
        falta = [f for f in c.get("barras") or [] if f not in m.barras]
        if falta:
            out.append(_e(("chapa", c["nome"]), f"{c['nome']}: " + _plural(falta, "a barra", "as barras")
                          + (" não existe mais" if len(falta) == 1 else " não existem mais")))
        if c.get("material") and m.materiais and c["material"] not in m.materiais:
            out.append(_e(("chapa", c["nome"]), f"{c['nome']}: o material {c['material']} foi excluído"))
        for k, fe in enumerate(c.get("furos_esboco") or []):
            if fe["esboco"] not in nomes:
                out.append(_e(("recurso_chapa", c["nome"], "furos_esboco", k),
                              f"{fe['nome']} ({c['nome']}): o esboço {fe['esboco']} foi excluído"))


def _planos(m):
    from nucleo.esboco import planos_do_modelo
    return planos_do_modelo(m)


def _features(m, e, out):
    from nucleo import trelica3d as T3
    from nucleo.andaime_formas import SEM_LINHA
    ids = {ln["id"] for ln in e.get("linhas", [])}
    for t in e.get("trelicas", []):
        falta = [i for i in t.get("linhas", []) if i not in ids]
        if falta and (len(falta) < len(t["linhas"]) or t["tipo"] not in (*SEM_LINHA, T3.TUBOS)):
            out.append(_e(("trelica", t["nome"]), f"{t['nome']}: " + _plural(falta, "a linha L", "as linhas L")
                          .replace("L ", "L") + " do esboço foi(ram) excluída(s)"))
    for c in e.get("cantos", []):
        nome = f"Tratamento de canto Nó {c['no']}"
        if c["no"] not in m.juntas:
            out.append(_e(("canto", c["no"]), f"{nome}: o nó {c['no']} não existe mais"))
            continue
        falta = [f for f in c.get("ordem", []) if f not in m.barras]
        if falta:
            out.append(_e(("canto", c["no"]), f"{nome}: " + _plural(falta, "a barra", "as barras")
                          + (" não existe mais" if len(falta) == 1 else " não existem mais")))
    for a in e.get("acessorios", []):
        falta = [f for f in a.get("barras", []) if f not in m.barras]
        if falta:
            out.append(_e(("acessorio", a["nome"]), f"{a['nome']}: " + _plural(falta, "a barra", "as barras")
                          + (" não existe mais" if len(falta) == 1 else " não existem mais")))
        elif a.get("no") is not None and a["no"] not in m.juntas:
            out.append(_e(("acessorio", a["nome"]), f"{a['nome']}: o nó {a['no']} não existe mais"))
    from nucleo import aparar_perfil as AP
    for a in AP.lista(e):
        if a.get("_previa"):
            continue
        falta = [r["barra"] for r in list(a.get("corpos", [])) + list(a.get("limites", []))
                 if r["barra"] not in m.barras and AP.achar(m, r) is None]
        if falta:
            out.append(_e(("aparo", a["nome"]), f"{a['nome']}: o perfil (" + _plural(falta, "barra", "barras")
                          + ") não existe mais"))
    for ln in e.get("linhas", []):
        r = ln.get("ref_perfil")
        if r and r.get("barra") not in m.barras:
            dono = ln.get("esboco") or ln.get("plano", "")
            out.append(_e(("aresta", dono, ln["id"]),
                          f"Aresta L{ln['id']} ({dono}): o perfil (barra {r['barra']}) não existe mais"))


def _membros(m, out):
    from nucleo.arvore_modelo import chave_membro
    perdidas: dict = {}
    for f, b in m.barras.items():
        if b.get("_ref_perdida"):
            perdidas.setdefault(chave_membro(m, f), (b["_ref_perdida"], []))[1].append(f)
    for ch, (ref, fs) in perdidas.items():
        out.append(_e(("membro",) + ch, f"Membro {ch[0]}: {ref} foi excluída ({len(fs)} barra(s) sem a linha)"))
    for s, d in m.secoes.items():
        if m.materiais and d.get("Material") not in m.materiais:
            out.append(_e(("secao", s), f"Seção {s}: o material {d.get('Material')} foi excluído"))


def _cargas(m, out):
    casos = set(m.padroes) | set(m.combos) | set(getattr(m, "casos", {}) or {})
    for c, d in m.combos.items():
        falta = [q for q, _ in d["casos"] if q not in casos and not str(q).startswith("ACEL")]
        if falta:
            out.append(_e(("combo", c), f"Combinação {c}: " + _plural(falta, "o caso", "os casos")
                          + " foi(ram) excluído(s)"))
    for j in m.restricoes:
        if j not in m.juntas:
            out.append(_e(("fixacao", j), f"Fixação: o nó {j} não existe mais"))
    for k, lk in m.links.items():
        if lk["i"] not in m.juntas or lk["j"] not in m.juntas:
            out.append(_e(("link", k), f"Link {k}: nó inexistente"))
    for p, pad in m.padroes.items():
        for k, (j, _) in enumerate(pad.nos):
            if j not in m.juntas:
                out.append(_e(("nodal", p, k), f"{p}: carga no nó {j}, que não existe mais"))
        for tipo, lst in (("dist", pad.barras), ("pontual", pad.pontos)):
            for k, c in enumerate(lst):
                if c.barra not in m.barras:
                    out.append(_e((tipo, p, k), f"{p}: carga na barra {c.barra}, que não existe mais"))
        for k, c in enumerate(getattr(pad, "areas", [])):
            if c.area not in m.areas:
                out.append(_e(("carga_area", p, k), f"{p}: carga na área {c.area}, que não existe mais"))


def erros(m) -> list[dict]:
    """[{"item", "msg"}] dos itens com referência quebrada (vazia = modelo sem erro de referência)."""
    out: list = []
    e = esboco(m)
    _esbocos_chapas(m, e, out)
    _features(m, e, out)
    _membros(m, out)
    _cargas(m, out)
    _referencias(m, e, out)
    return out


def _referencias(m, e, out):
    """Plano por referências cuja referência sumiu; linha convertida cuja origem foi apagada (regenerar.py)."""
    from nucleo.esboco_modelo import regenerar as RG
    for p in e.get("planos", []):
        msg = RG.erro_plano(m, p)
        if msg:
            out.append(_e(("plano", p.nome), msg))
    for ln in e.get("linhas", []):
        if ln.get("ref_linha") and RG.origem_da(m, ln) is None:
            dono = ln.get("esboco") or ln.get("plano", "")
            out.append(_e(("convertida", dono, ln["id"]),
                          f"L{ln['id']} ({dono}): a linha de origem L{ln['ref_linha']['id']} não existe mais"))


def erro_do_item(m, item, lista=None) -> list[str]:
    """Mensagens de erro do item (vazia = sem erro)."""
    return [x["msg"] for x in (erros(m) if lista is None else lista) if x["item"] == tuple(item)]
