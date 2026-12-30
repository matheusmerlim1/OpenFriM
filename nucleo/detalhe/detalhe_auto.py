"""Vista de detalhe já detalhada (como no SOLIDWORKS: o detalhe existe para receber cotas, medidas e soldas).

Na vista ampliada "DETALHE X" (nucleo/detalhe/ampliado), automaticamente:
- cotas em cadeia entre os nós que caem no círculo (horizontal embaixo, vertical à esquerda — as de nucleo/detalhe/
  cotas, com a medida do modelo);
- ângulo de cada diagonal com a barra horizontal/vertical do mesmo nó (arco, como a cota angular);
- símbolo de solda de filete em cada ligação no círculo (onde barras de direções diferentes se encontram): a perna
  do cordão do modelo (acessório "solda") se houver, senão PERNA; "todo o contorno" quando chegam só tubos;
- rótulo de cada perfil (nº do item da lista e título), numa coluna à direita do círculo, com linha de chamada.
Cada um num lugar sem cruzar os outros (nucleo/detalhe/detalhe_lugar): solda junto da junta, rótulos à direita.
São cotas automáticas da vista (ids "<vista>:…"): duplo clique edita o texto, Delete oculta, desfazer volta, vão ao
PDF e ao DXF; mudar o raio/centro do detalhe refaz tudo."""
from __future__ import annotations

import math

import numpy as np

from nucleo import idioma as I

ELEVACOES = ("frontal", "lateral", "lateral_dir", "posterior")
TIPOS = ("dang", "dsolda", "drot", "del", "dtxt", "dinc", "dtab", "dmarca", "dgeo")
PAD_AUTO = (45.0, 72.0, 34.0, 20.0)   # (esq, dir, baixo, cima) em volta do círculo: cotas, rótulos, soldas, título
PERNA = "3"                           # mm: perna padrão do filete
ESP_ROT = 5.0                         # mm entre rótulos
MAX_CADEIA = 4
MIN_COTA = 10.0          # mm do modelo: trecho menor que isso (e que 3 mm no papel) não ganha cota
ESP_ANG = 8.0                         # mm do papel: distância mínima entre os vértices de dois ângulos
R_DENTRO = 0.92                       # fração do raio: nó "dentro" do círculo


def _nos(m, v) -> dict:
    """Nó → (barras do detalhe que chegam nele, ponto da vista) para os nós VISÍVEIS dentro do círculo: ponto de
    trabalho onde barras de direções diferentes se encontram ou ponta livre. Nó de passagem (só trechos colineares
    da mesma peça, mais barras perpendiculares à vista, que viram um ponto) não é um ponto da peça desenhada."""
    from nucleo.detalhe import projecao as P
    R = float(v.circulo)
    out: dict = {}
    for f in v.geo.barras:
        b = m.barras.get(f)
        if not b:
            continue
        for n in (b["i"], b["j"]):
            p = P.ponto_vista(v.nome, m.juntas[n])
            if math.hypot(p[0] - v.cx, p[1] - v.cy) <= R_DENTRO * R:
                out.setdefault(n, ([], p))[0].append(f)
    return {n: fp for n, fp in out.items() if visivel(m, v, n, fp[0])}


def visivel(m, v, n, fs) -> bool:
    """O nó n é um ponto visível da vista: alguma barra aparece (não é um ponto) e as que aparecem não são todas
    colineares atravessando o nó (2+ trechos colineares = passagem; 1 = ponta — se a peça não continua no modelo
    além do recorte: a divisão do banzo contínuo dava a cota 250 de J/K, rodada 8c)."""
    ds = [d for d in (_dir(m, v, f, n) for f in fs) if d is not None]
    if len(ds) == 1:
        ds += [d for d in (_dir(m, v, f, n) for f, b in m.barras.items() if n in (b["i"], b["j"]) and f not in fs)
               if d is not None and float(d @ ds[0]) < -0.99]
    if not ds:
        return False
    return len(ds) == 1 or any(abs(float(a @ b)) < 0.99 for a in ds for b in ds)


def _dir(m, v, f, n):
    """Direção (unitária, na vista) da barra f saindo do nó n."""
    from nucleo.detalhe import projecao as P
    b = m.barras[f]
    o = b["j"] if b["i"] == n else b["i"]
    a, c = np.array(P.ponto_vista(v.nome, m.juntas[n])), np.array(P.ponto_vista(v.nome, m.juntas[o]))
    d = c - a
    L = float(np.hypot(*d))
    return None if L < 1e-6 else d / L


def _larguras(v) -> list[dict]:
    """Detalhe de um nó só (sem cadeia entre nós — EC detalhe B: "os detalhes não têm cotas úteis"): a largura da
    peça vertical (embaixo) e a altura da horizontal (à esquerda), medidas no contorno desenhado."""
    from nucleo.detalhe import cotas as C
    out = []
    dono = np.asarray(getattr(v.geo, "dono", ()), int)
    cont = np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)
    if len(dono) != len(cont):
        return []
    for k, tipo in ((0, "h"), (1, "v")):                  # h: peça vertical (largura em x); v: horizontal
        for i, f in enumerate(v.geo.barras):
            e = np.asarray(v.geo.eixos[i], float)
            d = e[1] - e[0]
            if float(np.hypot(*d)) < 1e-6 or abs(d[k]) > 1e-3 * float(np.hypot(*d)):
                continue                                  # não é perpendicular à medida
            q = cont[dono == i].reshape(-1, 2)
            if not len(q):
                continue
            a, b = float(q[:, k].min()), float(q[:, k].max())
            if b - a > C.TOL:                             # extensão da ponta de baixo/esquerda da própria aresta
                ext = {x: float(q[np.abs(q[:, k] - x) <= 0.5, 1 - k].min()) for x in (a, b)}
                out.append({"id": f"{v.id}:dw:{tipo}", "tipo": tipo, "a": a, "b": b, "lado": C.PASSO,
                            "texto": f"{b - a:.0f}", "pa": ext[a], "pb": ext[b]})
                break
    g = cont.reshape(-1, 2)
    for c in out:                                         # linha de cota junto da peça
        k, o = (1, v.cy) if c["tipo"] == "h" else (0, v.cx)
        c["base"] = float((g[:, k].min() - o) / v.escala)
    return out


def _cadeias(v, nos: dict) -> list[dict]:
    from nucleo.detalhe import cotas as C
    if len(nos) < 2:
        return _larguras(v) if nos and getattr(v, "circulo", None) else []
    out = []
    for k, tipo in ((0, "h"), (1, "v")):
        grupos: list = []                       # nós colados (excentricidade): um só, o do meio do grupo
        for x in sorted(p[k] for _fs, p in nos.values()):
            if grupos and x - grupos[-1][-1] < max(MIN_COTA, 3.0 * v.escala):
                grupos[-1].append(x)
            else:
                grupos.append([x])
        ps = [round(g[len(g) // 2], 0) for g in grupos]
        if 2 <= len(ps) <= MAX_CADEIA + 1:
            out += C._cadeia(v.id + ":d", tipo, ps, (ps[0], ps[-1]), C.PASSO)
    if not out:                                     # todos os nós no mesmo ponto da vista
        return _larguras(v) if getattr(v, "circulo", None) else []
    C.ancorar(out, [p for _fs, p in nos.values()])
    g = np.concatenate([np.asarray(v.geo.eixos, float).reshape(-1, 2),
                        np.asarray(v.geo.contorno, float).reshape(-1, 2)])
    for c in out:                                   # linha de cota junto da peça desenhada (não da borda do círculo)
        k, o = (1, v.cy) if c["tipo"] == "h" else (0, v.cx)
        c["base"] = float((g[:, k].min() - o) / v.escala) if len(g) else -float(v.circulo) / v.escala
    C.acima(v, out, [p for _fs, p in nos.values()], g)
    return out


def _niveis(m, v, nos: dict, cadeias: list) -> list[dict]:
    """EL dos apoios (base de pilar) dentro do detalhe: linha de chamada até a esquerda do círculo (além da
    cadeia vertical, se houver)."""
    from nucleo.detalhe import cotas as C
    bs = [c["base"] for c in cadeias if c["tipo"] == "v"]
    rp = -bs[0] + 3 * C.PASSO if bs else float(v.circulo) / v.escala
    out, ys = [], []
    for n, (_fs, p) in sorted(nos.items()):
        if not any((getattr(m, "restricoes", None) or {}).get(n) or ()):
            continue
        q = v.local(*p)
        if any(abs(q[1] - y) < 4.0 for y in ys):
            continue
        ys.append(q[1])
        z = float(m.juntas[n][2])
        out.append({"id": f"{v.id}:del:{z:.0f}", "tipo": "del", "texto": C.texto_el(z), "ponta": tuple(q),
                    "x": -rp - 4.0, "lado": 0.0})
    so_larg = all(":dw:" in c["id"] for c in cadeias)    # só a largura das peças: o EL do nó continua
    if not out and (not bs or so_larg) and v.nome in ELEVACOES and nos:     # nó solto (sem apoio nem cadeia): o EL dele
        n, (_fs, p) = max(sorted(nos.items()), key=lambda it: len(it[1][0]))
        z = float(m.juntas[n][2])
        out.append({"id": f"{v.id}:del:{z:.0f}", "tipo": "del", "texto": C.texto_el(z), "ponta": tuple(v.local(*p)),
                    "x": -rp - 4.0, "lado": 0.0})
    return out


def _angulos(m, v, nos: dict) -> list[dict]:
    """Ângulo agudo de cada diagonal com a barra horizontal/vertical do nó — um por valor distinto no detalhe (o
    mesmo ângulo repetido no nó vizinho ou espelhado não se repete)."""
    out, vistos = [], set()
    for n, (fs, p) in sorted(nos.items()):
        ds = [(f, d) for f, d in ((f, _dir(m, v, f, n)) for f in fs) if d is not None]
        refs = [(f, d) for f, d in ds if min(abs(d[0]), abs(d[1])) < 0.02]
        refs = [rf for k, rf in enumerate(refs) if all(abs(float(rf[1] @ o[1])) < 0.999 for o in refs[:k])]
        if not refs:
            continue
        o = np.array(v.local(*p))
        for f, d in ds:
            if any(f == rf[0] or abs(float(d @ rf[1])) > 0.999 for rf in refs) or min(abs(d[0]), abs(d[1])) < 0.02:
                continue
            alts = []
            for _f, rd in refs:                      # ângulo agudo com cada barra de referência (horizontal/vertical)
                r = rd if float(d @ rd) >= 0 else -rd
                ang = math.degrees(math.acos(max(-1.0, min(1.0, float(d @ r)))))
                med = f"{ang:.1f}°".replace(".0°", "°").replace(".", I.decimal())
                alts.append((med, [tuple(o), tuple(o + 9.0 * r), tuple(o + 9.0 * d)]))
            if alts[0][0] in vistos:
                continue
            vistos.add(alts[0][0])
            out.append({"id": f"{v.id}:ang:{n}:{f}", "tipo": "dang", "texto": alts[0][0], "lado": 7.0,
                        "pts": alts[0][1], "alts": alts[1:], "barra": f})
        if len(out) >= 4:
            break
    return out


def _perna(m, fs) -> str:
    try:
        from nucleo import acessorios as AC
        for s in AC.lista_soldas(m):
            if set(s["barras"]) & set(fs):
                return f"{float(s['perna']):g}"
    except (KeyError, ValueError, TypeError, AttributeError):
        pass
    return PERNA


def _juntas(m, v, nos: dict) -> tuple[list[dict], dict]:
    """Soldas de filete das ligações no círculo (sem lugar ainda) e as direções das barras em cada junta."""
    from nucleo.detalhe import aparar as AP
    out, dirs = [], {}
    for n, (fs, p) in sorted(nos.items()):
        ds = [d for d in (_dir(m, v, f, n) for f in fs) if d is not None]
        apoio = any((getattr(m, "restricoes", None) or {}).get(n) or ())     # base: pilar soldado na placa
        if not apoio and (len(fs) < 2 or not any(abs(float(a @ b)) < 0.99 for a in ds for b in ds)):
            continue
        q = v.local(*p)
        if any(math.hypot(q[0] - c["ponta"][0], q[1] - c["ponta"][1]) < 3.0 for c in out):
            continue                                      # nós colados (a mesma ligação no papel): um símbolo
        tubo = all(str((m.secoes.get(m.barras[f].get("secao")) or {}).get("Shape")) == "Pipe" for f in fs)
        c = {"id": f"{v.id}:solda:{n}", "tipo": "dsolda", "texto": _perna(m, fs), "contorno": tubo,
             "ponta": tuple(q), "lado": 0.0}
        out.append(c)
        dirs[c["id"]] = [tuple(d) for d in ds] + ([(0.0, -1.0)] if apoio else [])
        j = AP.junta(v, fs, q) if not apoio else None     # canto da peça que chega na face de quem manda
        if j:
            c["ponta"], c["lado_n"], c["lado_c"], dirs[c["id"]] = j["ponta"], j["lado_n"], j["lado_c"], j["dirs"]
            c["alts"] = j["alts"][:4]                     # os cantos da junta: soldas escolhe
    return out, dirs


def _visivel(v, f, dono) -> float:
    """Comprimento (mm do papel) da aresta mais longa da peça f (um toco de 0,7 mm não serve para a chamada)."""
    if len(dono) != len(v.geo.contorno):
        return 1e9
    c = np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)[dono == list(v.geo.barras).index(f)]
    return float(np.hypot(*(c[:, 1] - c[:, 0]).T).max()) / v.escala if len(c) else 0.0


def _direcao(v, f) -> tuple:
    """Direção da barra no papel (horizontal/vertical/… arredondada; de topo = (0, 0))."""
    e = np.asarray(v.geo.eixos[list(v.geo.barras).index(f)], float).reshape(2, 2)
    d = e[1] - e[0]
    L = float(np.hypot(*d))
    if L < 1e-6:
        return (0, 0)
    d = d / L if (d[0], d[1]) > (0, 0) else -d / L
    return (round(float(d[0]), 1), round(float(d[1]), 1))


def _fora_do_plano(m, v) -> set:
    """Barras do detalhe que não tocam o plano (de frente) do nó do centro — a peça de trás com o mesmo nº de item
    (29/dez, EC detalhe B: o "Item 4" apontava o tubo horizontal de trás, não o pilar do nó)."""
    from nucleo.detalhe import projecao as P
    if v.nome == "iso":
        return set()
    r, u = P.base(v.nome)
    w = np.cross(r, u)
    nos = {n for f in v.geo.barras if f in m.barras for n in (m.barras[f]["i"], m.barras[f]["j"])}
    if not nos:
        return set()
    inc = {n: sum(1 for f in v.geo.barras if f in m.barras and n in (m.barras[f]["i"], m.barras[f]["j"]))
           for n in nos}
    n0 = min(nos, key=lambda n: (round(math.hypot(*np.subtract(P.ponto_vista(v.nome, m.juntas[n]), (v.cx, v.cy))), 0),
                                 -inc[n], -float(np.asarray(m.juntas[n], float) @ w)))   # a ligação; empate: a
    # da frente (r × u aponta para o observador)
    z0 = float(np.asarray(m.juntas[n0], float) @ w)
    return {f for f in v.geo.barras if f in m.barras and
            min(abs(float(np.asarray(m.juntas[m.barras[f][k]], float) @ w) - z0) for k in ("i", "j")) > 1.0}


def _juntar_inclinacao(rot: list, inc: list, lista) -> list:
    """A inclinação vira a 2ª linha do rótulo do item da diagonal (29/dez: "Item 31" e "Inclinação 100 : 71" eram
    duas setas no mesmo ponto); sem rótulo do item, fica como nota com seta própria."""
    por = {lista.por_barra.get(c.get("barra")): c for c in rot}
    por.pop(None, None)
    sobra = []
    for c in inc:
        r = por.get(lista.por_barra.get(c.get("barra")))
        if r is None or "\n" in r["texto"]:
            sobra.append(c)
        else:
            r["texto"] += "\n" + c["texto"]
    return rot + sobra


def _rotulos(m, v, lista) -> list[dict]:
    rp = float(v.circulo) / v.escala
    por: dict = {}
    dono = np.asarray(getattr(v.geo, "dono", ()), int)
    com = {v.geo.barras[k] for k in set(dono.tolist())} if len(dono) == len(v.geo.contorno) else set(v.geo.barras)
    fundo = _fora_do_plano(m, v)
    cands: dict = {}
    for f, q in v.geo.meio.items():
        num = lista.por_barra.get(f)
        if num is not None:
            cands.setdefault(num, []).append(f)
    usadas: set = set()                  # direção já apontada por outro item: peças sobrepostas no papel (EC det. B)
    for num in sorted(cands):
        def chave(f):
            q = v.geo.meio[f]
            return (f not in com, f in fundo, _visivel(v, f, dono) < 3.0, _direcao(v, f) in usadas,
                    math.hypot(q[0] - v.cx, q[1] - v.cy))
        f = min(cands[num], key=chave)
        usadas.add(_direcao(v, f))
        por[num] = (chave(f), f, v.geo.meio[f], [g for g in cands[num] if g != f and g in com and g not in fundo])
    out, mesma = [], {}
    for num, (_d, f, q, outras) in sorted(por.items()):
        it = lista.itens[num - 1]
        p = tuple(v.local(*q))
        k = (round(p[0], 1), round(p[1], 1), it.titulo)
        if k in mesma:                    # peças vistas de topo no mesmo ponto (29/dez): um rótulo, "Itens 8, 10: …"
            c = mesma[k]
            c["nums"].append(num)
            c["texto"] = f"{I.t('Itens')} {', '.join(map(str, c['nums']))}: {it.titulo}"
            continue
        c = {"id": f"{v.id}:rot:{num}", "tipo": "drot", "texto": f"{I.t('Item')} {num}: {it.titulo}",
             "ponta": p, "barra": f, "lado": 0.0, "nums": [num], "outras": outras}   # outras peças do item
        mesma[k] = c
        out.append(c)
    for c in out:
        del c["nums"]
    return out[:int((2 * rp) // ESP_ROT) + 1]


def anotar(m, v, lista) -> list[dict]:
    """Cotas, ângulos, soldas e rótulos automáticos da vista de detalhe v (folha.Vista com circulo), cada um num
    lugar sem cruzar os outros (nucleo/detalhe/detalhe_lugar)."""
    from nucleo.detalhe import detalhe_lugar as DL, ocupacao as OC
    from nucleo.detalhe.primitivas import prims_cota
    from nucleo.detalhe import blocos as BL
    nos = _nos(m, v)
    cad = _cadeias(v, nos)
    els = _niveis(m, v, nos, cad)
    cad += BL.cotas_detalhe(v, cad, els[0]["x"] if els else None)          # bloco de concreto da base
    S = DL.segs_geo(v)
    hw, hh = v.meia
    ocup = [OC.caixa([p for p in prims_cota(c, hw, hh, v.escala, v.cx, v.cy) if p[0] == "t"]) for c in cad]
    ocup = [r for r in ocup if r is not None]
    ang = _angulos(m, v, nos)
    from nucleo.detalhe import ligacoes_familia as LF
    LF.fixar_angulos(m, v, ang)                           # família: "α" contra a referência da tabela
    from nucleo.detalhe.conferir_textos import _segs
    from nucleo.detalhe.inclinacao import notas_inclinacao
    lc = [_segs(prims_cota(c, hw, hh, v.escala, v.cx, v.cy)) for c in cad + els]    # texto do ângulo fora das
    from nucleo.detalhe.conferir_chamadas import circulo
    Sa = np.concatenate([S, circulo(v)] + lc)                       # extensões das cotas e o círculo do detalhe
    from nucleo.detalhe.aparar import polis_papel
    DL.angulos(ang, Sa, ocup, float(getattr(v, "circulo", 0.0) or 0.0) / v.escala or None, polis_papel(v))
    inc = notas_inclinacao(v, ang) if str(v.id).startswith("lig:") and not getattr(v, "variantes", None) \
        else []
    chamadas: list = [(tuple(c["ponta"]), (float(c["x"]), float(c["ponta"][1]))) for c in els + cad
                      if c["tipo"] == "del" and c.get("x") is not None]   # linha do EL: solda não fica nela
    from nucleo.detalhe.detalhe_rota import texto_fora_das_linhas
    texto_fora_das_linhas(v, cad, chamadas)              # o texto da cota fora da linha do EL, das peças e do círculo
    ocup += [r for r in (OC.caixa([p for p in prims_cota(c, hw, hh, v.escala, v.cx, v.cy) if p[0] == "t"])
                         for c in cad if c.get("tm") is not None) if r is not None]
    sol, dirs = _juntas(m, v, nos)
    rot = _juntar_inclinacao(_rotulos(m, v, lista), inc, lista)   # inclinação: 2ª linha do rótulo da diagonal
    DL.rotulos(v, rot, ocup, chamadas, juntas=[c["ponta"] for c in sol])
    sol = DL.juntar(sol)
    linhas = [tuple(map(tuple, x)) for c in cad + els + ang          # o símbolo não fica sobre a linha/seta de
              for x in _segs(prims_cota(c, hw, hh, v.escala, v.cx, v.cy))]   # uma cota (29/dez, detalhe F: "25")
    DL.soldas(sol, dirs, S, ocup, chamadas + linhas, polis_papel(v))
    from nucleo.detalhe.detalhe_rota import aparar_setas
    aparar_setas(v, sol)
    from nucleo.detalhe import arco_livre as AL
    AL.marcar(v, ang)                                     # a chamada não termina na seta do ângulo nem cruza o arco
    DL.recruzar(v, rot, sol)
    from nucleo.detalhe.rotulos_esq import para_esquerda
    para_esquerda(v, rot, sol, ocup, linhas)              # peça só alcançável pela esquerda (rodada 8)
    from nucleo.detalhe.chamada_livrar import livrar
    livrar(v, rot, sol, ocup, ang)                        # chamada pelo lado livre, seta longe de nó/arco (8b)
    AL.afastar(v, rot, sol, ang, ocup, [tuple(map(tuple, x)) for c in cad + els   # seta junto do arco: outro
                                        for x in _segs(prims_cota(c, hw, hh, v.escala, v.cx, v.cy))])   # raio
    extra = []
    if str(v.id).startswith("lig:"):                      # detalhe típico de ligação: nota de execução
        from nucleo.detalhe import ligacoes as LG
        extra.append(LG.nota(v))
        extra += [c for c in [LF.tabela(m, v)] if c]
    return cad + els + ang + sol + rot + extra


def prims(c: dict) -> list:
    """Primitivas (no papel, relativas ao centro da vista) de uma anotação automática do detalhe."""
    if c["tipo"] == "dang":
        from nucleo.detalhe import cotas_usuario as CU
        return CU.prims(dict(c, tipo="uang"))
    if c["tipo"] in ("dtab", "dmarca"):                  # tabela de comprimentos / marca da treliça
        from nucleo.detalhe import trelicas_tipo as TT
        return TT.prims(c)
    if c["tipo"] == "dgeo":                                # desenho pronto (base do pilar: chumbadores, planta)
        return list(c["prims"])
    if c["tipo"] == "dtxt":                                # texto livre centrado, uma linha embaixo da outra
        x, y = c["pos"]
        return [("t", x, y - 4.0 * k, 2.2, t, "cb", 0.0) for k, t in enumerate(str(c["texto"]).split("\n"))]
    if c["tipo"] == "del":
        from nucleo.detalhe.primitivas import FINA, H_COTA
        (x0, y), x1 = c["ponta"], float(c["x"])
        return [("l", x0, y, x1 - 14.0, y, FINA), ("p", [(x1 - 1.5, y + 2.6), (x1 + 1.5, y + 2.6), (x1, y)], False),
                ("t", x1 - 2.5, y + 0.8, H_COTA, c["texto"], "db", 0.0)]
    if c["tipo"] == "dsolda":
        from nucleo.detalhe.anotacoes import prims_solda
        return prims_solda(c)
    from nucleo.detalhe import chamadas as CH
    return CH.prims({"tipo": "nota", "ponta": c["ponta"], "pos": c["pos"], "texto": c["texto"]})
