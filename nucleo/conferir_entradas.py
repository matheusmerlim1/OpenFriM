"""Conferir entradas (pedido de 17/dez): num andaime real os erros vieram dos PARÂMETROS DE ENTRADA — posição da carga,
apoios, ligações. Antes de analisar (e automaticamente ao analisar, só avisando), lista o que parece errado, cada
item com os nós/barras envolvidos para a interface destacar e centralizar:

- nós soltos (sem barra, link nem área) e partes da estrutura sem ligação com o resto;
- estrutura sem apoio suficiente — mecanismo de corpo rígido, POR DIREÇÃO (translação X/Y/Z, giro em torno de X/Y/Z),
  em cada parte conectada;
- apoio em nó sem barra, recalque em nó sem apoio;
- liberações (releases) que deixam a barra instável (P, V2, V3 ou T soltos nas duas pontas) e nós em que todas as
  barras estão rotuladas sem nada que segure o giro;
- cargas: em nó solto, trecho/distância fora da barra, valor zero, valor alto demais ou baixo demais (unidade
  trocada?);
- padrão sem nenhuma carga, combinação vazia ou só com fatores zero;
- unidades suspeitas: modelo pequeno/grande demais (m × mm), E, Fy e área da seção fora do usual.

Reaproveita nucleo.edicao.validacao.validar (o que impede a análise entra como "erro"). Sem Qt:
conferir(m) → [{"nivel": "erro"|"aviso", "tipo", "texto", "nos": [...], "barras": [...]}], erros primeiro."""
from __future__ import annotations

import numpy as np

from nucleo.carga_clique import LIMITE
from nucleo.edicao.links_cargas import nos_com_link
from nucleo.edicao.validacao import validar

EIXOS = ("X", "Y", "Z")
CONECTA_AREA = ("diafragma", "corpo", "membrana", "placa", "casca")     # "carga" não tem rigidez: não liga nós
MINIMO_KN = 1e-3                                       # carga não nula menor que 1 N: kN digitado como N?


def _item(nivel, tipo, texto, nos=(), barras=()) -> dict:
    return {"nivel": nivel, "tipo": tipo, "texto": texto, "nos": list(nos), "barras": list(barras)}


def _lista(xs, n: int = 8) -> str:
    xs = list(xs)
    return ", ".join(map(str, xs[:n])) + (f"… (+{len(xs) - n})" if len(xs) > n else "")


def _ligacoes(m) -> list[tuple]:
    """Pares de nós que andam juntos: barras, links e áreas com rigidez."""
    pares = [(b["i"], b["j"]) for b in m.barras.values()]
    pares += [(lk["i"], lk["j"]) for lk in m.links.values()]
    for a in m.areas.values():
        if (m.secoes_area.get(a["secao"]) or {}).get("tipo") in CONECTA_AREA:
            pares += [(a["nos"][0], j) for j in a["nos"][1:]]
    return [(i, j) for i, j in pares if i in m.juntas and j in m.juntas]


def componentes(m) -> list[set]:
    """Partes conectadas da estrutura (conjuntos de nós), só as que têm alguma ligação."""
    pai = {}

    def raiz(a):
        pai.setdefault(a, a)
        while pai[a] != a:
            pai[a] = pai[pai[a]]                       # meio caminho: árvore rasa
            a = pai[a]
        return a
    for i, j in _ligacoes(m):
        ri, rj = raiz(i), raiz(j)
        if ri != rj:
            pai[ri] = rj
    grupos: dict = {}
    for j in pai:
        grupos.setdefault(raiz(j), set()).add(j)
    return sorted(grupos.values(), key=lambda g: -len(g))


def gdl_livres(m, nos) -> list[str]:
    """Movimentos de corpo rígido que os apoios de `nos` não impedem: ["translação X", "giro em torno de Z"…].
    Cada GDL preso dá uma linha [e, (p − c) × e] (translação) ou [0, e] (giro) na matriz 6 × n; o que sobra no
    núcleo dela é mecanismo."""
    nos = [j for j in nos if j in m.juntas]
    P = np.array([m.juntas[j] for j in nos], float)
    c = P.mean(axis=0)
    esc = max(float(np.ptp(P, axis=0).max()) if len(P) > 1 else 0.0, 1.0)
    linhas = []
    for j, p in zip(nos, P):
        r = m.restricoes.get(j)
        if not r:
            continue
        for k in range(6):
            if r[k]:
                e = np.eye(3)[k % 3]
                linhas.append(np.r_[e, np.cross((p - c) / esc, e)] if k < 3 else np.r_[np.zeros(3), e])
    if not linhas:
        return [f"translação {e}" for e in EIXOS] + [f"giro em torno de {e}" for e in EIXOS]
    A = np.array(linhas)
    _, s, vt = np.linalg.svd(A)
    rank = int((s > 1e-8 * max(s[0], 1.0)).sum())
    livres = []
    for v in vt[rank:]:
        k = int(np.argmax(np.abs(v)))
        nome = f"translação {EIXOS[k]}" if k < 3 else f"giro em torno de {EIXOS[k - 3]}"
        if nome not in livres:
            livres.append(nome)
    return livres


def _apoios(m, comps) -> list[dict]:
    out = []
    for g in comps:
        barras = [f for f, b in m.barras.items() if b["i"] in g]
        nb = f"{len(barras)} barra(s)" if barras else f"{len(g)} nó(s) ligados por link/área"
        livres = gdl_livres(m, g)
        if not any(j in m.restricoes for j in g):
            txt = ("Barra solta: não toca outra barra nem tem apoio" if len(barras) == 1 else
                   f"Parte da estrutura sem nenhum apoio ({nb}) — ligue-a ao resto ou dê um apoio")
            out.append(_item("erro", "apoio", txt, sorted(g), barras))
        elif livres:
            out.append(_item("erro", "apoio", f"Apoio insuficiente (mecanismo) — {nb} livre(s) para: "
                             f"{', '.join(livres)}. Prenda essa direção em algum apoio.", sorted(g), barras))
    ligados = {j for g in comps for j in g}
    soltos = [j for j in m.juntas if j not in ligados]
    com_apoio = [j for j in soltos if j in m.restricoes]
    if com_apoio:
        out.append(_item("erro", "apoio", f"Apoio em nó sem barra: {_lista(com_apoio)}", com_apoio))
    resto = [j for j in soltos if j not in m.restricoes]
    if resto:
        out.append(_item("aviso", "geometria", f"{len(resto)} nó(s) solto(s), sem barra: {_lista(resto)}", resto))
    for nome, p in m.padroes.items():
        sem = sorted({j for j, _ in p.recalques if j not in m.restricoes})
        if sem:
            out.append(_item("aviso", "apoio", f"Padrão {nome}: recalque em nó sem apoio ({_lista(sem)})", sem))
    return out


def _liberacoes(m) -> list[dict]:
    out = []
    nomes = {"P": "força normal (P)", "V2": "cortante V2", "V3": "cortante V3", "T": "torção (T)"}
    for f, b in m.barras.items():
        ri, rj = set(b.get("rel_i") or ()), set(b.get("rel_j") or ())
        soltos = [nm for k, nm in nomes.items() if k + "I" in ri and k + "J" in rj]
        if soltos:
            out.append(_item("erro", "ligacao", f"Barra {f}: {', '.join(soltos)} liberada nas DUAS pontas — a barra "
                             "fica instável (gira/desliza solta). Libere só uma ponta.", [b["i"], b["j"]], [f]))
    por_no: dict = {}
    for f, b in m.barras.items():
        for ponta, k in (("i", "I"), ("j", "J")):
            rel = set(b.get("rel_" + ponta) or ())
            por_no.setdefault(b[ponta], []).append((f, "M2" + k in rel and "M3" + k in rel, "T" + k in rel))
    presos = nos_com_link(m) | {j for a in m.areas.values() for j in a["nos"]}
    for j, lst in por_no.items():
        if j in presos or any((m.restricoes.get(j) or (False,) * 6)[3:]) or not all(r for _, r, _ in lst):
            continue
        eixos = []                                     # torção das barras ainda segura o giro em torno do eixo delas
        for f, _, t_solto in lst:
            if not t_solto:
                b = m.barras[f]
                d = np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)
                eixos.append(d / (np.linalg.norm(d) or 1.0))
        if not eixos or np.linalg.matrix_rank(np.array(eixos), tol=1e-6) < 3:
            out.append(_item("aviso", "ligacao", f"Nó {j}: todas as {len(lst)} barra(s) rotuladas nele e nada segura "
                             "o giro do nó (mecanismo local) — deixe uma barra contínua ou prenda a rotação.",
                             [j], [f for f, _, _ in lst]))
    return out


def _normas_nos(nos: list):
    """(|F| kN, |M| kN·m) de cada carga nodal, em lote — a conta do np.linalg.norm de cada uma (√ do produto escalar,
    somado em sequência), np.float64 como antes; None se algum vetor não tem 6 componentes (vai pelo laço)."""
    try:
        F = np.array([np.asarray(f, float) for _, f in nos], float).reshape(len(nos), 6)
    except ValueError:
        return None
    a = np.sqrt((F[:, 0] * F[:, 0] + F[:, 1] * F[:, 1]) + F[:, 2] * F[:, 2]) / 1e3
    b = np.sqrt((F[:, 3] * F[:, 3] + F[:, 4] * F[:, 4]) + F[:, 5] * F[:, 5]) / 1e6
    return a, b


def _cargas(m, soltos: set) -> list[dict]:
    out = []
    Lb: dict = {}                       # comprimento de cada barra, numa conta só (rodada 10: 71 mil norm no grande)

    def comp(f):
        if not Lb:
            from nucleo.sap.nos_meio_lote import comprimentos_barras
            Lb.update(zip(m.barras, comprimentos_barras(m)))   # = float(np.linalg.norm(xj − xi)) bit a bit
        return Lb[f]
    for nome, p in m.padroes.items():
        nrm = _normas_nos(p.nos) if len(p.nos) > 50 else None     # 100 mil cargas no modelo grande (18/dez)
        if nrm is not None:                       # só as que podem dar aviso passam pelo laço (os mesmos itens)
            a, b = nrm
            mx = np.maximum(a, b)
            ok = ~((a == 0) & (b == 0)) & ~(mx > LIMITE["no"]) & ~((mx > 0) & (mx < MINIMO_KN)) & ~np.isnan(mx)
            okl, J = ok.tolist(), m.juntas            # lista: ok[k] do numpy custava ~1 µs × 100 mil (rodada 7)
            idx = [k for k, ((j, _), o) in enumerate(zip(p.nos, okl)) if not o or j in soltos or j not in J]
        for k, (j, F) in (enumerate(p.nos) if nrm is None else ((k, p.nos[k]) for k in idx)):
            if nrm is None:
                F = np.asarray(F, float)
                Fk, Mk = np.linalg.norm(F[:3]) / 1e3, np.linalg.norm(F[3:]) / 1e6
            else:
                Fk, Mk = a[k], b[k]
            if j not in m.juntas:
                continue                                   # validar() já acusa
            if j in soltos:
                out.append(_item("erro", "carga", f"Padrão {nome}: carga no nó {j}, que não tem barra (fica no ar)",
                                 [j]))
            if Fk == 0 and Mk == 0:
                out.append(_item("aviso", "carga", f"Padrão {nome}: carga ZERO no nó {j}", [j]))
            elif max(Fk, Mk) > LIMITE["no"]:
                out.append(_item("aviso", "unidade", f"Padrão {nome}: carga de {max(Fk, Mk):.0f} kN no nó {j} — "
                                 "valor muito alto: N digitado como kN?", [j]))
            elif 0 < max(Fk, Mk) < MINIMO_KN:
                out.append(_item("aviso", "unidade", f"Padrão {nome}: carga de {max(Fk, Mk) * 1e3:.3g} N no nó {j} — "
                                 "quase zero: kN digitado como N?", [j]))
        for c in p.barras:
            if c.barra not in m.barras:
                continue
            b = m.barras[c.barra]
            L = comp(c.barra)
            for a, bb, qa, qb in c.trechos:
                q = max(abs(qa), abs(qb))
                if a < -1 or bb > L + 1 or bb <= a:
                    out.append(_item("erro", "carga", f"Padrão {nome}: carga distribuída de {a:.0f} a {bb:.0f} mm fora "
                                     f"da barra {c.barra} (L = {L:.0f} mm)", [b["i"], b["j"]], [c.barra]))
                if q == 0:
                    out.append(_item("aviso", "carga", f"Padrão {nome}: carga distribuída ZERO na barra {c.barra}",
                                     barras=[c.barra]))
                elif q > LIMITE["dist"]:
                    out.append(_item("aviso", "unidade", f"Padrão {nome}: {q:.0f} kN/m na barra {c.barra} — "
                                     "valor muito alto: N/m digitado como kN/m?", barras=[c.barra]))
                elif q < MINIMO_KN:
                    out.append(_item("aviso", "unidade", f"Padrão {nome}: {q * 1e3:.3g} N/m na barra {c.barra} — "
                                     "quase zero: unidade trocada?", barras=[c.barra]))
        for c in p.pontos:
            if c.barra not in m.barras:
                continue
            b = m.barras[c.barra]
            L = comp(c.barra)
            P = abs(c.P) / 1e3
            if not -1 <= c.dist <= L + 1:
                out.append(_item("erro", "carga", f"Padrão {nome}: carga concentrada a {c.dist:.0f} mm do nó I, "
                                 f"fora da barra {c.barra} (L = {L:.0f} mm)", [b["i"], b["j"]], [c.barra]))
            if P == 0:
                out.append(_item("aviso", "carga", f"Padrão {nome}: carga concentrada ZERO na barra {c.barra}",
                                 barras=[c.barra]))
            elif P > LIMITE["ponto"]:
                out.append(_item("aviso", "unidade", f"Padrão {nome}: {P:.0f} kN concentrada na barra {c.barra} — "
                                 "valor muito alto: N digitado como kN?", barras=[c.barra]))
    return out


def _vazio(p) -> bool:
    return not (p.nos or p.barras or p.pontos or getattr(p, "momentos", None) or getattr(p, "areas", None)
                or p.peso_proprio or p.recalques
                or p.deformacoes or getattr(p, "curvaturas", None) or getattr(p, "distorcoes", None)
                or getattr(p, "temp_areas", None) or p.gerado)


def _casos(m) -> list[dict]:
    out = []
    vazios = {nome for nome, p in m.padroes.items() if _vazio(p)}
    for nome in sorted(vazios):
        out.append(_item("aviso", "caso", f"Padrão de carga {nome} sem nenhuma carga"))
    for nome, c in m.combos.items():
        casos = list(c.get("casos") or [])
        if not casos:
            out.append(_item("erro", "caso", f"Combinação {nome} vazia (nenhum caso)"))
        elif all(f == 0 for _, f in casos):
            out.append(_item("aviso", "caso", f"Combinação {nome}: todos os fatores são zero"))
        elif all(cs in vazios for cs, _ in casos):
            out.append(_item("aviso", "caso", f"Combinação {nome}: só tem padrões sem carga"))
    for nome in fora_das_combinacoes(m):
        out.append({**_item("aviso", "caso", f"Padrão de carga {nome} com carga fora de toda combinação — as "
                                             "combinações foram geradas antes dele? Gere de novo em Norma e "
                                             "parâmetros ou inclua-o numa combinação"), "alvo": "norma"})
    return out


def fora_das_combinacoes(m) -> list[str]:
    """Padrões com carga aplicada (nó, barra, área… — só o peso próprio não conta) que nenhuma combinação usa, direta
    ou por outra combinação (25/dez: combinações da norma geradas antes de criar o LIVE não o incluíam e nada
    avisava). Sem combinação nenhuma: [] (roda padrão por padrão). O item leva "alvo": "norma" (Corrigir…)."""
    if not m.combos:
        return []
    usados, pilha = set(), [c for d in m.combos.values() for c, _ in d.get("casos") or []]
    while pilha:
        c = pilha.pop()
        if c in usados:
            continue
        usados.add(c)
        pilha += [x for x, _ in (m.combos.get(c) or {}).get("casos") or []]
    return [nome for nome, p in m.padroes.items() if nome not in usados and _aplicada(p)]


def _aplicada(p) -> bool:
    return bool(p.nos or p.barras or p.pontos or getattr(p, "momentos", None) or getattr(p, "areas", None)
                or p.recalques or p.deformacoes
                or getattr(p, "curvaturas", None) or getattr(p, "distorcoes", None)
                or getattr(p, "temp_areas", None) or p.gerado)


def _unidades(m) -> list[dict]:
    out = []
    if len(m.juntas) > 1:
        P = np.array(list(m.juntas.values()), float)
        tam = float(np.ptp(P, axis=0).max())
        if 0 < tam < 100:
            out.append(_item("aviso", "unidade", f"Modelo com só {tam:.3g} mm de tamanho — coordenadas em metros "
                             "digitadas como mm?"))
        elif tam > 1e6:
            out.append(_item("aviso", "unidade",
                             f"Modelo com {tam / 1e6:.3g} km — coordenadas em mm digitadas como m?"))
    usados = {m.secoes[b["secao"]].get("Material") for b in m.barras.values() if b.get("secao") in m.secoes}
    for nome in sorted(x for x in usados if x in m.materiais):
        mt = m.materiais[nome]
        E, Fy = mt.get("E"), mt.get("Fy")
        if E is not None and not 1e3 <= E <= 1e6:
            out.append(_item("aviso", "unidade", f"Material {nome}: E = {E:g} MPa fora do usual (aço ≈ 200 000 MPa)"))
        if Fy is not None and not 50 <= Fy <= 2000:
            out.append(_item("aviso", "unidade", f"Material {nome}: Fy = {Fy:g} MPa fora do usual (aço 250–450 MPa)"))
    por_secao: dict = {}                                   # barras de cada seção, numa passada só (18/dez)
    for f, b in m.barras.items():
        por_secao.setdefault(b.get("secao"), []).append(f)
    for nome, s in m.secoes.items():
        A = s.get("Area")
        fs = por_secao.get(nome, [])
        if fs and A is not None and not 1 <= A <= 1e6:
            out.append(_item("aviso", "unidade", f"Seção {nome}: área {A:g} mm² fora do usual", barras=fs))
    return out


def conferir(m) -> list[dict]:
    """Todas as conferências; erros primeiro (o que impede ou invalida a análise), depois avisos."""
    comps = componentes(m)
    ligados = {j for g in comps for j in g}
    itens = [_item("erro", "modelo", e) for e in validar(m) if not e.startswith("apoio no nó")]
    itens += _apoios(m, comps) + _liberacoes(m) + _cargas(m, set(m.juntas) - ligados) + _casos(m) + _unidades(m)
    return sorted(itens, key=lambda x: x["nivel"] != "erro")


def resumo(itens: list[dict]) -> str:
    """"2 erro(s), 3 aviso(s)" ou "nada a apontar"."""
    ne = sum(x["nivel"] == "erro" for x in itens)
    na = len(itens) - ne
    return "nada a apontar" if not itens else f"{ne} erro(s), {na} aviso(s)"
