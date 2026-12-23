"""Grupos do painel de cargas e do painel Fixação (pedido de 23/dez: "serve pra tudo igual a fixação. posso querer
ajustar todas as fixações, só que diferenciar em grupos, algumas fixas, algumas rotuladas"; "cada dead desse é único…
segue a mesma regra de mostrar o grupo e o ponto ou linha").

Um grupo = um conjunto de nós/barras com UMA configuração (tipo, padrão, direção, valor… ou tipo de apoio, GDL,
atrito, base em concreto). O que vale continua sendo a carga/fixação gravada no modelo; o grupo é só o nome, a
configuração e os membros, guardados em Padrao.grupos (cargas) e m.grupos_fixacao (fixações) e no .$2k
(nucleo/carga_grupos_s2k). Ao abrir, ``grupos_padrao``/``grupos_fixacao`` refazem os grupos a partir do modelo: os
guardados pegam as cargas que eles mesmos dão (nucleo/carga_direcoes.entradas) — ou, se a carga mudou por fora, as
cargas dos seus membros —, e o que sobra vira um grupo por configuração idêntica (arquivo antigo, SAP2000).
``aplicar_grupos`` grava só os grupos mudados (os outros ficam como estão) e desfaz tudo se algum der erro."""
from __future__ import annotations

import json

import numpy as np

KINDS = {"no": ("nodal",), "momento": ("nodal",), "dist": ("dist", "pontual"), "ponto": ("pontual",)}
TIPO_KIND = {"dist": "dist", "pontual": "ponto"}
CHAVES_CARGA = ("padrao", "modo", "direcao", "valor", "valor_fim", "variavel", "trecho", "a", "b", "medida", "dist",
                "reparte", "area", "fx", "fy", "fz", "mx", "my", "mz", "sistema", "plano", "sentido", "ang", "norma",
                "cn_par")
CHAVES_FIX = ("apoio", "gdl", "atrito", "mu", "chumbador", "chumb")


def _limpo(par: dict, chaves) -> dict:
    """Só o que define o grupo, em JSON simples (números, textos, bool, dict)."""
    out = {}
    for k in chaves:
        v = par.get(k)
        if v is None:
            continue
        out[k] = float(v) if isinstance(v, (np.floating, np.integer)) else v
    return json.loads(json.dumps(out, default=float))


def _sig(x) -> tuple:
    """Assinatura de uma carga para agrupar as idênticas (6 algarismos significativos)."""
    return tuple(float(f"{float(v):.6g}") + 0.0 for v in np.ravel(np.asarray(x, float)))


def _itens(m, pad) -> list[tuple]:
    """[(kind, k, entidade, valores, chave)] das cargas do padrão que o painel edita: valores = os números gravados
    (comparar com o que um grupo daria); chave = o que agrupa as idênticas (distribuída na barra inteira: sem as
    distâncias, que mudam com o comprimento)."""
    out = [("nodal", k, j, np.ravel(np.asarray(F, float)), _sig(F)) for k, (j, F) in enumerate(pad.nos)]
    for k, c in enumerate(pad.barras):
        tr = np.ravel(np.asarray(c.trechos, float))
        ch = _sig(c.direcao) + _sig(tr)
        if len(c.trechos) == 1 and c.barra in m.barras:
            b = m.barras[c.barra]
            L = float(np.linalg.norm(np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)))
            if tr[0] < 0.5 and abs(tr[1] - L) < 0.5:
                ch = _sig(c.direcao) + ("inteira",) + _sig(tr[2:])
        out.append(("dist", k, c.barra, np.r_[np.ravel(c.direcao), tr], ch))
    out += [("pontual", k, c.barra, np.r_[np.ravel(c.direcao), c.dist, c.P], _sig(c.direcao) + _sig([c.dist, c.P]))
            for k, c in enumerate(pad.pontos)]
    return out


def _igual(e: tuple, it: tuple) -> bool:
    """A carga gravada it é a entrada e (nucleo/carga_direcoes.entradas)?"""
    if e[0] != it[0] or e[1] != it[2]:
        return False
    v = np.r_[np.ravel(e[2])] if e[0] == "nodal" else \
        np.r_[np.ravel(e[2]), np.ravel(e[3])] if e[0] == "dist" else np.r_[np.ravel(e[2]), e[3], e[4]]
    w = it[3]
    return v.shape == w.shape and bool(np.allclose(v, w, rtol=1e-5, atol=1e-6))


def _nome_livre(usados: set, k: int = 1) -> str:
    while f"Grupo{k}" in usados:
        k += 1
    usados.add(f"Grupo{k}")
    return f"Grupo{k}"


def ler_carga(m, p: str, kind: str, k: int) -> tuple[str, dict, bool]:
    """(tipo, parâmetros, travado) de uma carga gravada. Direção que não é eixo global: eixo local da barra ou
    componentes globais; trapézio fora de um eixo fica "travado" (edite pela tabela do padrão)."""
    from nucleo import carga_clique_editar as E
    try:
        t, _sel, par = E.ler(m, (kind, p, k))
        return t, par, False
    except ValueError:
        pass
    pad = m.padroes[p]
    c = pad.barras[k] if kind == "dist" else pad.pontos[k]
    d = np.asarray(c.direcao, float)
    for i, e in enumerate(m.eixos_sap(c.barra)):             # é um eixo local (±1, ±2, ±3)?
        for s in (1.0, -1.0):
            if np.allclose(d, s * np.asarray(e, float), atol=1e-6):
                dd = ("-" if s < 0 else "") + str(i + 1)
                if kind == "pontual":
                    return "ponto", {"padrao": p, "direcao": dd, "valor": c.P / 1e3, "dist": c.dist, "medida": "abs",
                                     "reparte": "item"}, False
                a, b, qa, qb = c.trechos[0]
                L = float(np.linalg.norm(m.juntas[m.barras[c.barra]["j"]] - m.juntas[m.barras[c.barra]["i"]]))
                return "dist", {"padrao": p, "direcao": dd, "valor": qa, "valor_fim": qb,
                                "variavel": abs(qa - qb) > 1e-12, "trecho": not (a < 0.5 and abs(b - L) < 0.5),
                                "a": a, "b": b, "reparte": "item"}, False
    if kind == "pontual":
        q, extra, trav = c.P / 1e3, {"dist": c.dist, "medida": "abs"}, False
    else:
        a, b, qa, qb = c.trechos[0]
        q, extra, trav = qa, {"trecho": True, "a": a, "b": b}, abs(qa - qb) > 1e-12
    par = {"padrao": p, "modo": "comp", "direcao": "comp", "sistema": "global", "reparte": "item", **extra,
           **{k_: float(q * x) for k_, x in zip(("fx", "fy", "fz"), d)}}
    return TIPO_KIND[kind], par, trav


def grupos_padrao(m, p: str) -> list[dict]:
    """Grupos das cargas do padrão p: [{"nome", "tipo", "par", "membros", "itens": [(kind, k)], "lido", "travado"}].
    Os guardados primeiro (na ordem), depois um por configuração idêntica do que sobrou."""
    from nucleo.carga_direcoes import entradas
    pad = m.padroes.get(p)
    if pad is None:
        return []
    itens = _itens(m, pad)
    livres = {}
    for it in itens:
        livres.setdefault((it[0], it[2]), []).append(it)
    out, usados = [], set()

    def tirar(it):
        livres[(it[0], it[2])].remove(it)
        return it[:2]
    for g in getattr(pad, "grupos", None) or []:
        tipo, par = g.get("tipo"), dict(g.get("par") or {}, padrao=p)
        if tipo not in KINDS:
            continue
        mem = [x for x in g.get("membros", []) if x in (m.juntas if tipo in ("no", "momento") else m.barras)]
        try:
            esp = entradas(m, tipo, mem, par)
        except (ValueError, KeyError, IndexError):
            esp = []
        pegos, exato = [], bool(esp)
        for e in esp:
            it = next((it for it in livres.get((e[0], e[1]), []) if _igual(e, it)), None)
            if it is None:
                exato = False
            else:
                pegos.append(tirar(it))
        for x in mem if not exato else ():                  # a carga mudou por fora: fica com o que os membros têm
            for kd in KINDS[tipo]:
                for it in list(livres.get((kd, x), [])):
                    pegos.append(tirar(it))
                    exato = False
        if not pegos:
            continue                                          # grupo sem nenhuma carga: sumiu
        trav = False
        if not exato:
            tipo, par, trav = ler_carga(m, p, *pegos[0])
        nome = str(g.get("nome") or "") or _nome_livre(usados)
        usados.add(nome)
        out.append({"nome": nome, "tipo": tipo, "par": par, "membros": mem, "itens": pegos, "lido": not exato,
                    "travado": trav})
    inferidos: dict = {}
    for it in itens:
        if it not in livres.get((it[0], it[2]), []):
            continue
        tipo = TIPO_KIND.get(it[0]) or ("momento" if not any(it[3][:3]) else "no")
        g = inferidos.get((tipo, it[4]))
        if g is None:
            t, par, trav = ler_carga(m, p, it[0], it[1])
            g = inferidos[(tipo, it[4])] = {"nome": None, "tipo": t, "par": par, "membros": [], "itens": [],
                                            "lido": True, "travado": trav}
        if it[2] not in g["membros"]:
            g["membros"].append(it[2])
        g["itens"].append(it[:2])
    for g in inferidos.values():
        g["nome"] = _nome_livre(usados)
        out.append(g)
    return out


def _sig_fix(m, j) -> tuple:
    from nucleo import chumbadores as CH
    ch = getattr(m, "chumbadores", {}).get(j)
    mu = getattr(m, "atrito", {}).get(j)
    return (tuple(bool(x) for x in m.restricoes.get(j, (False,) * 6)), None if mu is None else round(float(mu), 6),
            json.dumps(CH.normalizar(ch), sort_keys=True, default=float) if ch else None)


def _sig_par_fix(par: dict) -> tuple | None:
    from nucleo import carga_clique as CC
    from nucleo import chumbadores as CH
    try:
        r = CC.restricao(par)
        mu = float(par.get("mu", 0)) if par.get("atrito") and any(r) else None
        ch = CH.normalizar(par.get("chumb")) if par.get("chumbador") and any(r) else None
    except (ValueError, KeyError):
        return None
    return (tuple(r), None if mu is None else round(mu, 6),
            json.dumps(ch, sort_keys=True, default=float) if ch else None)


def grupos_fixacao(m) -> list[dict]:
    """Grupos das fixações: [{"nome", "par", "membros", "lido"}] — os guardados (com os nós que ainda têm a
    configuração deles) e um por configuração idêntica do que sobrou."""
    from nucleo import carga_clique_editar as E
    nos = [j for j, r in sorted(m.restricoes.items()) if any(r) and j in m.juntas]
    sig = {j: _sig_fix(m, j) for j in nos}
    livres, out, usados = set(nos), [], set()
    for g in getattr(m, "grupos_fixacao", None) or []:
        mem = [j for j in g.get("membros", []) if j in livres]
        if not mem:
            continue
        par = dict(g.get("par") or {})
        ref = _sig_par_fix(par)
        exato = ref is not None and any(sig[j] == ref for j in mem)
        if not exato:
            ref = sig[mem[0]]
            par = E.ler(m, ("fixacao", mem[0]))[2]
        mem = [j for j in mem if sig[j] == ref]
        livres -= set(mem)
        nome = str(g.get("nome") or "") or _nome_livre(usados)
        usados.add(nome)
        out.append({"nome": nome, "par": par, "membros": mem, "lido": not exato})
    inferidos: dict = {}
    for j in nos:
        if j in livres:
            inferidos.setdefault(sig[j], []).append(j)
    for mem in inferidos.values():
        out.append({"nome": _nome_livre(usados), "par": E.ler(m, ("fixacao", mem[0]))[2], "membros": mem,
                    "lido": True})
    return out


def descricao_carga(m, tipo: str, par: dict) -> str:
    """"Força Fz −10 kN", "Distribuída 2 kN/m (−Z global)", "Concentrada qx…" — o resumo do grupo."""
    from nucleo import carga_clique as CC
    from nucleo import carga_direcoes as CD
    nome = {"no": "Força", "momento": "Momento", "dist": "Distribuída", "ponto": "Concentrada"}[tipo]
    if par.get("norma"):
        return f"{nome} — norma {par['norma']}"
    un = CC.UNIDADE[tipo]
    if CD.modo(par) == "comp":
        if tipo in ("no", "momento"):
            return f"{nome} " + CC._texto_F(CC.forca_no(tipo, [0], {**par, "reparte": "item"}))
        return f"{nome} " + CC._texto_comp(par, un)
    try:
        rot = CC._rotulo_direcao(m, par)
    except ValueError:
        rot = "?"
    v = CC._fmt(CC._f(par, "valor"))
    if tipo == "dist" and par.get("variavel"):
        v += " a " + CC._fmt(CC._f(par, "valor_fim"))
    return f"{nome} {v} {un} ({rot})"


def descricao_fixacao(par: dict) -> str:
    from nucleo import carga_clique as CC
    from nucleo.edicao.constantes import APOIOS
    from nucleo.sap.modelo_sap import GDL
    try:
        r = CC.restricao(par)
    except ValueError as e:
        return str(e)
    if par.get("atrito") and any(r):
        txt = f"Deslizante com atrito μ = {CC._fmt(CC._f(par, 'mu'))}"
    else:
        txt = next((k for k, v in APOIOS.items() if tuple(v) == r and k != "Livre"), None) or \
            ("Livre" if not any(r) else "Restrito: " + " ".join(g for g, x in zip(GDL, r) if x))
    return txt + (" + chumbador" if par.get("chumbador") and any(r) else "")


def registro(g: dict) -> dict:
    """O que se guarda do grupo (no padrão / em m.grupos_fixacao e no .$2k)."""
    if g.get("tipo") == "apoio":
        return {"nome": g["nome"], "par": _limpo(g["par"], CHAVES_FIX), "membros": list(g["sel"])}
    par = _limpo(g["par"], CHAVES_CARGA)
    par.pop("padrao", None)
    return {"nome": g["nome"], "tipo": g["tipo"], "par": par, "membros": list(g["sel"])}
