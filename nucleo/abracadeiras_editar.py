"""Verificar abraçadeiras (pedido de 17/dez): mostrar todas as abraçadeiras do andaime, remover a do ponto clicado e
adicionar uma nova entre dois tubos clicados.

As abraçadeiras dos tubos soltos (seção Pipe fora de feature — andaime lido do SOLIDWORKS ou desenhado barra a barra)
são de dois jeitos (nucleo.ligar_tubos): barra curta "ABRACADEIRA …" entre os eixos dos dois tubos (tubos
encostados) ou o mesmo nó nos dois tubos (eixos que se cruzam). Aqui:

- ``lista``: cada abraçadeira com o ponto onde ela fica (meio da barra curta ou o nó) e se pode ser editada (as das
  features Andaime/Contraventamento saem da própria feature: editar pela feature — Remover/Incluir tubo);
- ``remover``: tira a barra curta (e a linha do esboço dela) ou, no cruzamento no mesmo nó, dá ao tubo 2 um nó
  próprio no mesmo lugar (os tubos deixam de estar ligados ali);
- ``adicionar``: dois tubos → o ponto de interseção dos eixos ou, se não se cruzam, o par de pontos de menor
  distância entre os dois trechos (perpendicular comum, limitada aos trechos); o tubo é partido ali e a ligação é
  igual à automática (mesmo nó, ou barra curta com a seção ABRACADEIRA do tubo 1 — vertical, senão o mais comprido).

A análise lê as abraçadeiras do próprio modelo (nucleo.abracadeiras), então usa as editadas; salvar/abrir guarda os
nós e as barras como qualquer outra edição."""
from __future__ import annotations

import numpy as np

TOL = 1.0                       # mm: eixos a até TOL se cruzam (mesmo nó)
LONGE = 2.0                     # × FATOR × Ø médio: abraçadeira mais comprida que isso ganha aviso


def menor_distancia(a1, b1, a2, b2) -> tuple[np.ndarray, np.ndarray, float, float, float]:
    """(p1, p2, s, t, d): pontos mais próximos entre os trechos a1–b1 e a2–b2 (s, t ∈ [0, 1] ao longo de cada
    um; d = |p1 − p2|). Eixos que se cruzam: p1 = p2 (interseção). Paralelos: o meio do trecho em comum (ou a ponta
    mais perto, se não se sobrepõem)."""
    a1, b1, a2, b2 = (np.asarray(x, float) for x in (a1, b1, a2, b2))
    d1, d2, r = b1 - a1, b2 - a2, a1 - a2
    aa, ee, f = float(d1 @ d1), float(d2 @ d2), float(d2 @ r)
    if aa < 1e-12 or ee < 1e-12:
        raise ValueError("trecho de comprimento nulo")
    c, b = float(d1 @ r), float(d1 @ d2)
    den = aa * ee - b * b
    if den <= 1e-9 * aa * ee:                          # paralelos: meio da sobreposição, medida no trecho 1
        t0, t1 = sorted((float((a2 - a1) @ d1) / aa, float((b2 - a1) @ d1) / aa))
        lo, hi = max(t0, 0.0), min(t1, 1.0)
        s = (lo + hi) / 2 if lo <= hi else (0.0 if t1 < 0 else 1.0)
        t = float(np.clip((a1 + s * d1 - a2) @ d2 / ee, 0.0, 1.0))
        s = float(np.clip((a2 + t * d2 - a1) @ d1 / aa, 0.0, 1.0)) if lo > hi else s
    else:
        s = float(np.clip((b * f - c * ee) / den, 0.0, 1.0))
        t = (b * s + f) / ee
        if t < 0.0 or t > 1.0:                         # fora do trecho 2: prende t e refaz s
            t = float(np.clip(t, 0.0, 1.0))
            s = float(np.clip((t * b - c) / aa, 0.0, 1.0))
    p1, p2 = a1 + s * d1, a2 + t * d2
    return p1, p2, s, float(t), float(np.linalg.norm(p1 - p2))


def _usadas(m) -> set:
    from nucleo import trelica3d as T3
    from nucleo.esboco import esboco_do_modelo
    out: set = set()
    for t in T3.lista(esboco_do_modelo(m)):
        out |= set(t.get("barras", []))
    return out


def tubos(m) -> list[tuple]:
    """[((a, b, papel), [barras])] — tubos soltos do modelo (os que se editam aqui)."""
    from nucleo.tubos_soltos import tubos_soltos
    return tubos_soltos(m, _usadas(m))


def tubo_da_barra(m, f, lst=None):
    """Índice (em ``tubos(m)`` ou lst) do tubo solto que contém a barra f, ou None (barra de feature, abraçadeira,
    cabo, perfil que não é tubo)."""
    for k, (_, g) in enumerate(lst if lst is not None else tubos(m)):
        if f in g:
            return k
    return None


def lista(m) -> list[dict]:
    """[{chave, ponto, ligacao, no, tubo2, feature, tipo, editavel}] — todas as abraçadeiras do modelo. chave:
    ("barra", f) da barra curta ou ("no", n, barras do tubo 2) do cruzamento no mesmo nó."""
    from nucleo.abracadeiras import abracadeiras
    out = []
    for x in abracadeiras(m):
        f = x.get("ligacao")
        if f is not None:
            b = m.barras[f]
            ponto = (np.asarray(m.juntas[b["i"]], float) + np.asarray(m.juntas[b["j"]], float)) / 2
            chave = ("barra", f)
        else:
            ponto = np.asarray(m.juntas[x["no"]], float)
            chave = ("no", x["no"], tuple(sorted(g for g, _ in x["tubo2"])))
        out.append({"chave": chave, "ponto": ponto, "ligacao": f, "no": x["no"], "tubo2": list(x["tubo2"]),
                    "feature": x["feature"], "tipo": x["tipo"], "editavel": x["feature"] == "tubos"})
    return out


def _linha_da_barra(m, f, tol: float = TOL) -> int | None:
    """Índice da linha do esboço que é exatamente a barra f (mesmas pontas), ou None."""
    from nucleo.esboco import esboco_do_modelo
    pi, pj = (np.asarray(m.juntas[m.barras[f][q]], float) for q in ("i", "j"))
    for k, ln in enumerate(esboco_do_modelo(m)["linhas"]):
        a, b = np.asarray(ln["a"], float), np.asarray(ln["b"], float)
        if (np.linalg.norm(a - pi) <= tol and np.linalg.norm(b - pj) <= tol) or \
                (np.linalg.norm(a - pj) <= tol and np.linalg.norm(b - pi) <= tol):
            return k
    return None


def remover(m, ab: dict) -> str:
    """Tira a abraçadeira ``ab`` (um item de ``lista``). Devolve o texto para o log. ValueError se for de feature."""
    from nucleo.modelador import remover_barra
    if not ab.get("editavel"):
        raise ValueError(f"abraçadeira da feature {ab['feature']}: edite pela feature (Remover/Incluir tubo)")
    f = ab.get("ligacao")
    if f is not None:
        if f not in m.barras:
            raise ValueError("essa abraçadeira já não existe")
        k = _linha_da_barra(m, f)
        if k is not None:
            from nucleo.esboco_modelo.membros import remover_linhas
            remover_linhas(m, [k])
        remover_barra(m, f)
        return f"abraçadeira (barra {f}) removida"
    n = ab["no"]
    if n not in m.juntas:
        raise ValueError("essa abraçadeira já não existe")
    from nucleo.edicao.nos_barras import _proximo
    novo = _proximo(m.juntas)                         # nó próprio do tubo 2, no mesmo lugar (sem fundir pela tolerância)
    m.juntas[novo] = np.asarray(m.juntas[n], float).copy()
    for g, q in ab["tubo2"]:
        if g in m.barras and m.barras[g][q] == n:
            m.barras[g][q] = novo
    return f"abraçadeira do nó {n} removida (o tubo 2 passou ao nó {novo}, no mesmo lugar, sem ligação)"


def _tubo1_primeiro(geo: list) -> list:
    """Ordem (tubo 1, tubo 2) como em ligar_tubos.pares: o vertical, senão o mais comprido."""
    (a1, b1, _), (a2, b2, _) = geo
    u1, u2 = (b1 - a1) / np.linalg.norm(b1 - a1), (b2 - a2) / np.linalg.norm(b2 - a2)
    v1, v2 = abs(u1[2]) > 0.99, abs(u2[2]) > 0.99
    if (v2 and not v1) or (v1 == v2 and np.linalg.norm(b2 - a2) > np.linalg.norm(b1 - a1)):
        return [1, 0]
    return [0, 1]


def adicionar(m, f1, f2, tol: float = TOL) -> dict:
    """Abraçadeira entre os tubos das barras f1 e f2 no ponto de interseção dos eixos ou no par de menor distância
    entre os trechos. Devolve {"no" (cruzamento no mesmo nó) | "ligacao" (barra curta), "p1", "p2", "d", "aviso"}.
    ValueError: barra que não é tubo solto, o mesmo tubo, ou já ligados nesse ponto."""
    from nucleo import ligar_tubos as LT
    from nucleo.modelador import adicionar_barra, remover_no
    lst = tubos(m)
    ks = [tubo_da_barra(m, f, lst) for f in (f1, f2)]
    if None in ks:
        raise ValueError("clique em tubos do andaime (seção Pipe fora das features Andaime/Contraventamento)")
    if ks[0] == ks[1]:
        raise ValueError("as duas barras são do mesmo tubo")
    geo = [(np.asarray(lst[k][0][0], float), np.asarray(lst[k][0][1], float), lst[k][1]) for k in ks]
    geo = [geo[i] for i in _tubo1_primeiro(geo)]
    (a1, b1, g1), (a2, b2, g2) = geo
    p1, p2, s, t, d = menor_distancia(a1, b1, a2, b2)
    if d <= tol:
        comuns = {m.barras[f][q] for f in g1 for q in "ij"} & {m.barras[f][q] for f in g2 for q in "ij"}
        if any(np.linalg.norm(np.asarray(m.juntas[n], float) - p1) <= tol for n in comuns):
            raise ValueError("os dois tubos já estão ligados nesse ponto")
    nos = []
    for a, b, g, x in ((a1, b1, g1, s), (a2, b2, g2, t)):
        L = float(np.linalg.norm(b - a))
        nos.append(LT._no_no_tubo(m, list(g), a, (b - a) / L, x * L, tol))
    n1, n2 = nos
    diam = [float(m.secoes[m.barras[g[0]]["secao"]].get("t3", 48.3)) for *_, g in geo]
    r = {"p1": p1, "p2": p2, "d": d, "aviso": ""}
    if d <= tol:                                       # eixos que se cruzam: o mesmo nó nos dois tubos
        if n1 != n2:                                   # cada tubo já tinha o seu nó ali (ex.: abraçadeira removida)
            LT._trocar_no(m, n2, n1)
            remover_no(m, n2)
        r["no"] = n1
        return r
    if any({b["i"], b["j"]} == {n1, n2} for f, b in m.barras.items() if LT.eh_ligacao(m, f)):
        raise ValueError("os dois tubos já têm abraçadeira nesse ponto")
    sec = LT._secao(m, m.barras[g1[0]]["secao"])
    f = adicionar_barra(m, n1, n2, sec)
    r["ligacao"] = f
    _linha_nova(m, n1, n2, sec)
    if d > LONGE * LT.FATOR * sum(diam) / 2:
        r["aviso"] = (f"tubos a {d:.0f} mm um do outro (encostados ficariam a {sum(diam) / 2:.0f} mm): "
                      "abraçadeira longa — confira se são esses os tubos")
    return r


def _linha_nova(m, n1, n2, sec):
    """Modelo com as barras no esboço (aberto pronto, nucleo.esboco_modelo.adotar): a barra nova ganha a linha dela."""
    from nucleo.esboco import esboco_do_modelo, nova_linha
    e = esboco_do_modelo(m)
    if any(ln.get("perfil") for ln in e["linhas"]):
        nova_linha(e, m.juntas[n1], m.juntas[n2], plano="Modelo", perfil=sec)
