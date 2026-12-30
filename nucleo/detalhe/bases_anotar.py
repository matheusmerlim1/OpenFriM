"""Vista e anotações do detalhe típico da BASE DO PILAR (nucleo/detalhe/bases; pedido do usuário 29/dez: "ficou
confuso o detalhamento"). Tudo no papel relativo ao centro da elevação:
- cotas verticais à esquerda numa cadeia única (fundo do concreto, ponta do chumbador "hef", topo do concreto,
  pé do pilar na placa, 1º nó) e a total por fora; horizontais embaixo, em cadeia (bordas do bloco/placa,
  chumbadores, pernas); EL do topo e do fundo do concreto (e da junta bloco–laje) além das cotas verticais;
- um ângulo só (diagonal com a perna, no nó mais baixo que tem diagonal);
- uma solda TÍP. por tipo de junta (chumbador–perna ou perna–placa; barras no 1º nó), seta curta;
- rótulos à direita em ordem de altura, cada um no meio da peça (perfis da lista, chumbador, placa, graute,
  bloco e laje), sem cruzar;
- a planta A-A ao lado (nucleo/detalhe/bases_planta) e a marca do corte A-A na elevação."""
from __future__ import annotations

import numpy as np

from nucleo import idioma as I
from nucleo.detalhe import bases_desenho as BD

X_EL = 10.0                  # mm do papel além da cota total: o triângulo do EL
FOLGA_QUEBRA = 10.0          # mm do papel acima da linha de interrupção do pilar (dentro da vista)


def vista_elevacao(m, b, el, titulo: str, vid: str, g3d=None):
    """folha.Vista da elevação da base b (el = bases.elevacao), sem lugar ainda; anotação: anotar."""
    from nucleo.detalhe import aparar as AP, bases as BA, projecao as P
    from nucleo.detalhe.folha import Vista
    nome = el["nome"]
    geo = AP.aparar(P.projetar(el["geo3d"], nome), el["geo3d"])
    pernas_h = [P.ponto_vista(nome, m.juntas[j])[0] for j in b.js]
    con = BD.concreto(m, b, nome, pernas_h)
    geo.blocos = [np.asarray(p, float) for p in con["polys"]]
    geo.abertos = con["abertos"]
    nv = con["nv"]
    pts = [np.asarray(geo.eixos, float).reshape(-1, 2), np.asarray(geo.contorno, float).reshape(-1, 2)]
    pts += [np.asarray(p, float) for p in con["polys"]]
    pts += [np.array([(h, nv["ponta"]), (h, nv["alto"])]) for h in con["hs"]]
    a = np.concatenate([p for p in pts if len(p)])
    lo, hi = a.min(axis=0), a.max(axis=0)
    w, h = hi - lo
    esc = BA.escala(float(w), float(h))
    if el["cortes"]:                                  # pilar interrompido: a quebra fica longe da moldura (29/dez)
        hi = hi + (0.0, FOLGA_QUEBRA * esc)
    geo.caixa = (float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1]))
    v = Vista(nome, titulo, geo, esc, (0.0, 0.0), float(lo[0] + hi[0]) / 2, float(lo[1] + hi[1]) / 2, id=vid)
    v.base_pilar, v.el, v.con, v.anotar = b, el, con, anotar
    v.pecas_no = set(el["pecas"])
    v.pernas3d = P.parte(m, g3d, _pernas(m, b)) if g3d is not None else None
    return v


def _pernas(m, b) -> list:
    """Barras que nascem nos apoios da base (as pernas do pilar)."""
    js = set(b.js)
    return [f for f, br in m.barras.items() if br["i"] in js or br["j"] in js]


def _q(v, h, y) -> tuple[float, float]:
    return (h - v.cx) / v.escala, (y - v.cy) / v.escala


def _geo(v) -> list:
    return BD.prims_chumbadores(v.con, v.cx, v.cy, v.escala) + \
        BD.prims_quebras(v.el["cortes"], v.nome, v.cx, v.cy, v.escala)


def _cotas(m, v) -> tuple[list, list]:
    """(cotas h/v, EL) da elevação."""
    from nucleo.detalhe import cotas as C, projecao as P
    con, nv, el = v.con, v.con["nv"], v.el
    zs = [nv["fundo"], nv["ponta"], nv["topo"]] + ([nv["z"]] if nv["lig"] == "placa" else []) + \
        ([el["zU"]] if el.get("zU") is not None else [])
    zs = sorted({round(z, 1) for z in zs})
    hs = list(con["hs"]) + [P.ponto_vista(v.nome, m.juntas[j])[0] for j in el["frente"]]
    if con["ret"] is not None:
        hs += list(con["faixa"])
    hs = sorted({round(x, 1) for x in hs})
    x0 = v.geo.caixa[0]
    yb = min(nv["fundo"], v.geo.caixa[1])
    cs = C._cadeia(f"{v.id}:b", "v", zs, (zs[0], zs[-1]), C.PASSO) if len(zs) > 1 else []
    cs += C._cadeia(f"{v.id}:b", "h", hs, (hs[0], hs[-1]), C.PASSO) if len(hs) > 1 else []
    pts = np.concatenate([np.asarray(v.geo.eixos, float).reshape(-1, 2),
                          np.asarray(v.geo.contorno, float).reshape(-1, 2)]
                         + [np.asarray(p, float) for p in con["polys"]]
                         + [np.array([(h, nv["ponta"]), (h, nv["topo"])]) for h in con["hs"]])
    C.ancorar(cs, pts)
    for c in cs:
        c["base"] = (x0 - v.cx) / v.escala if c["tipo"] == "v" else (yb - v.cy) / v.escala
        if c["tipo"] == "v" and abs(c["a"] - nv["ponta"]) < 0.6 and abs(c["b"] - nv["topo"]) < 0.6:
            c["texto"] = f"{nv['hef']:.0f} (hef)"
    for t in ("v", "h"):                                  # texto do hef mudou: vizinhos da cadeia de novo
        C.vizinhos([c for c in cs if c["tipo"] == t and "viz" in c])
    nl = max([c["lado"] for c in cs if c["tipo"] == "v"] + [0.0])
    xe = (x0 - v.cx) / v.escala - nl - X_EL
    els = []
    for z in sorted({nv["topo"], nv["fundo"]} | ({nv["meio"]} if nv["bloco"] and nv["laje"] else set())):
        hz = min([float(np.asarray(p)[:, 0].min()) for p in con["polys"]
                  if float(np.asarray(p)[:, 1].min()) - 0.5 <= z <= float(np.asarray(p)[:, 1].max()) + 0.5] or [x0])
        els.append({"id": f"{v.id}:del:{z:.0f}", "tipo": "del", "texto": C.texto_el(z), "ponta": _q(v, hz, z),
                    "x": xe, "lado": 0.0})
    return cs, els


def _angulo(m, v) -> list[dict]:
    """O ângulo da diagonal com a perna, no nó mais baixo do detalhe que tem diagonal."""
    import math
    from nucleo.detalhe import detalhe_auto as DT, projecao as P
    por: dict = {}
    for f in v.geo.barras:
        for n in (m.barras[f]["i"], m.barras[f]["j"]):
            por.setdefault(n, []).append(f)
    for n in sorted(por, key=lambda n: float(m.juntas[n][2])):
        ds = [(f, d) for f, d in ((f, DT._dir(m, v, f, n)) for f in por[n]) if d is not None]
        pernas = [d for _f, d in ds if abs(d[0]) < 0.02]
        diag = [d for _f, d in ds if min(abs(d[0]), abs(d[1])) >= 0.02]
        if not pernas or not diag:
            continue
        d, r = diag[0], pernas[0] if float(diag[0] @ pernas[0]) >= 0 else -pernas[0]
        ang = math.degrees(math.acos(max(-1.0, min(1.0, float(d @ r)))))
        o = np.array(_q(v, *P.ponto_vista(v.nome, m.juntas[n])))
        txt = f"{ang:.1f}°".replace(".0°", "°").replace(".", I.decimal())
        return [{"id": f"{v.id}:ang:{n}", "tipo": "dang", "texto": txt, "lado": 7.0,
                 "pts": [tuple(o), tuple(o + 9.0 * r), tuple(o + 9.0 * d)]}]
    return []


def _soldas(m, v) -> tuple[list, dict]:
    """Uma solda TÍP. por tipo de junta: chumbador–perna (ou perna–placa) e a do 1º nó acima."""
    from nucleo.detalhe import detalhe_auto as DT, projecao as P
    nv, el = v.con["nv"], v.el
    pernas = [f for f in _pernas(m, v.base_pilar) if f in v.geo.barras]
    out, dirs = [], {}
    if pernas:
        k = list(v.geo.barras).index(pernas[0])
        dono = np.asarray(v.geo.dono, int)
        cont = np.asarray(v.geo.contorno, float)[dono == k].reshape(-1, 2) if len(dono) else np.zeros((0, 2))
        xl = float(cont[:, 0].min()) if len(cont) else float(np.asarray(v.geo.eixos[k])[:, 0].min())
        if nv["soldado"]:
            y = nv["topo"] + 0.5 * (nv["alto"] - nv["topo"])
            txt = f"{float(v.base_pilar.ch.get('solda_b') or 5):g}"
            tubo = False
        else:
            y, txt = nv["z"], DT._perna(m, pernas)
            tubo = str((m.secoes.get(m.barras[pernas[0]].get("secao")) or {}).get("Shape")) == "Pipe"
        c = {"id": f"{v.id}:solda:base", "tipo": "dsolda", "texto": txt, "contorno": tubo, "tip": True,
             "ponta": _q(v, xl, y), "lado": 0.0}
        out.append(c)
        dirs[c["id"]] = [(0.0, 1.0), (0.0, -1.0), (1.0, 0.0)]     # do lado de fora (esquerda): os rótulos vão à direita
    if el.get("zU") is not None:
        nos = {m.barras[f][x] for f in v.geo.barras for x in ("i", "j")}
        cand = [n for n in nos if abs(float(m.juntas[n][2]) - el["zU"]) < 1.0]
        for n in sorted(cand, key=lambda n: P.ponto_vista(v.nome, m.juntas[n])[0]):
            fs = [f for f in v.geo.barras if n in (m.barras[f]["i"], m.barras[f]["j"])]
            ds = [d for d in (DT._dir(m, v, f, n) for f in fs) if d is not None]
            if len(fs) < 2 or not any(abs(float(a @ b)) < 0.99 for a in ds for b in ds):
                continue
            tubo = all(str((m.secoes.get(m.barras[f].get("secao")) or {}).get("Shape")) == "Pipe" for f in fs)
            c = {"id": f"{v.id}:solda:{n}", "tipo": "dsolda", "texto": DT._perna(m, fs), "contorno": tubo,
                 "tip": True, "ponta": _q(v, *P.ponto_vista(v.nome, m.juntas[n])), "lado": 0.0}
            out.append(c)
            dirs[c["id"]] = [tuple(d) for d in ds]
            break
    return out, dirs


def _texto_peca(lista, f) -> str | None:
    num = lista.por_barra.get(f) if lista is not None else None
    if num is None:
        return None
    return f"{I.t('Item')} {num}: {lista.itens[num - 1].titulo}"


def quebrar(t: str, maximo: int = 34) -> str:
    """Rótulo comprido em 2 linhas, no " — " mais perto do meio (29/dez: o rótulo do chumbador empurrava a planta
    do corte para o outro lado da folha)."""
    if len(t) <= maximo or " — " not in t:
        return t
    ks = [k for k in range(len(t)) if t.startswith(" — ", k)]
    k = min(ks, key=lambda k: abs(k - len(t) / 2))
    return t[:k] + "\n" + t[k + 3:]


def _item(lista, nome: str, v) -> str:
    """ "Item N: " da peça da base na lista (nucleo/detalhe/lista_base), pelo 1º apoio da base que a tem."""
    por = getattr(lista, "por_no", None) or {}
    n = next((por[(nome, j)] for j in v.base_pilar.js if (nome, j) in por), None)
    return f"{I.t('Item')} {n}: " if n is not None else ""


def _rotulos(m, v, lista) -> list[dict]:
    """Rótulo de cada peça: os perfis (um por item) e as peças da base (com a ponta no meio delas)."""
    from nucleo.chumbadores_dados import texto_diametro
    con, nv = v.con, v.con["nv"]
    out, vistos = [], set()
    for f in v.geo.barras:
        t = _texto_peca(lista, f)
        if t and t not in vistos:
            vistos.add(t)
            out.append({"id": f"{v.id}:rot:{len(out)}", "tipo": "drot", "texto": t, "barra": f, "lado": 0.0,
                        "ponta": v.local(*v.geo.meio[f])})
    ch = v.base_pilar.ch
    n_ch = len(con["chs"])
    if con["hs"]:
        mat = str(ch.get("material") or "")
        t = f"{_item(lista, 'Chumbador', v)}{n_ch}× {I.t('Chumbador')} {texto_diametro(str(ch.get('d')))} {mat} — " \
            f"hef {nv['hef']:.0f}"
        if nv["soldado"]:
            t += f" — {I.t('soldado')} L {float(ch.get('solda_lw') or 100):.0f}"
        out.append({"id": f"{v.id}:rot:ch", "tipo": "drot", "texto": quebrar(t), "lado": 0.0,
                    "ponta": _q(v, con["hs"][-1], nv["topo"] - 0.5 * nv["hef"])})
    pecas = []
    if con["placa"] is not None:
        r = con["ret"]
        pecas.append((con["placa"], f"{_item(lista, 'Placa', v)}{I.t('Placa de base')} {r[2] - r[0]:.0f} × "
                                     f"{r[3] - r[1]:.0f} × {nv['tp']:g}"))
    if con["graute"] is not None:
        pecas.append((con["graute"], f"{I.t('Graute')} e = {nv['tg']:.0f}"))
    for P_ in con["polys"]:
        P_ = np.asarray(P_, float)
        alto = float(P_[:, 1].max())
        if nv["bloco"] and abs(alto - nv["topo"]) < 0.5:
            bl = v.base_pilar.bloco or {}
            nome = "Sapata de concreto" if bl.get("sapata") else "Bloco de concreto"
            t = (f"{_item(lista, 'Bloco', v) or _item(lista, nome, v)}{I.t(nome)} {float(bl.get('bx', 0)):.0f} × "
                 f"{float(bl.get('by', 0)):.0f} × {nv['bloco']:.0f}"
                 + (f" — f'c {float(bl.get('fc') or 0):g} MPa" if bl.get("fc") else ""))
        else:
            t = f"{I.t('Laje de concreto')} e = {nv['laje']:.0f}"
        pecas.append((P_, t))
    for P_, t in pecas:
        P_ = np.asarray(P_, float)
        lo, hi = P_.min(axis=0), P_.max(axis=0)
        out.append({"id": f"{v.id}:rot:{len(out)}", "tipo": "drot", "texto": quebrar(t), "lado": 0.0,
                    "ponta": _q(v, lo[0] + 0.85 * (hi[0] - lo[0]), (lo[1] + hi[1]) / 2)})
    return out


def _segs_extra(v, prims) -> np.ndarray:
    """Linhas das peças da base (chumbadores, placa) para as chamadas e soldas desviarem."""
    out = [np.asarray(p[1], float).reshape(-1, 2, 2) for p in prims if p[0] in ("ls", "le")]
    out += [np.array([[(p[1], p[2]), (p[3], p[4])]], float) for p in prims if p[0] == "l"]
    return np.concatenate(out) if out else np.zeros((0, 2, 2))


def anotar(m, v, lista) -> list[dict]:
    from nucleo.detalhe import bases_planta as BP, detalhe_lugar as DL, ocupacao as OC
    from nucleo.detalhe.primitivas import prims_cota
    geo = _geo(v)
    cad, els = _cotas(m, v)
    hw, hh = v.meia
    ocup = [r for r in (OC.caixa([p for p in prims_cota(c, hw, hh, v.escala, v.cx, v.cy) if p[0] == "t"])
                        for c in cad) if r is not None]
    S = np.concatenate([DL.segs_geo(v), _segs_extra(v, geo)])
    ang = _angulo(m, v)
    DL.angulos(ang, S, ocup)
    ocup += [OC.caixa(prims_cota(c, hw, hh, v.escala, v.cx, v.cy)) for c in ang]
    chamadas = [(tuple(c["ponta"]), (float(c["x"]), float(c["ponta"][1]))) for c in els]
    sol, dirs = _soldas(m, v)
    rot = _rotulos(m, v, lista)
    xr = (v.geo.caixa[2] - v.cx) / v.escala + 10.0
    DL.rotulos(v, rot, ocup, chamadas, x=xr, juntas=[c["ponta"] for c in sol])
    linhas_cota = _segs_extra(v, [p for c in cad + els for p in prims_cota(c, hw, hh, v.escala, v.cx, v.cy)])
    DL.soldas(sol, dirs, np.concatenate([S, linhas_cota]), ocup, chamadas)     # símbolo fora das cotas
    from nucleo.detalhe.detalhe_rota import aparar_setas
    aparar_setas(v, sol)
    DL.recruzar(v, rot, sol)
    from nucleo.detalhe import arco_livre as AL                 # seta do rótulo longe da seta do ângulo (CT A,
    AL.afastar(v, rot, sol, ang, ocup, linhas_cota)              # Item 17 na diagonal): outro raio
    feito = [{"id": f"{v.id}:geo", "tipo": "dgeo", "prims": geo, "lado": 0.0, "texto": ""}]
    feito += cad + els + ang + sol + rot
    return feito + BP.anotar(m, v, feito)
