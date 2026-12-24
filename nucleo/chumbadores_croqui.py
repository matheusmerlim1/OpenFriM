"""Croqui da base de cada configuração de chumbador na memória (24/dez, pedido "croqui da base por tipo de ligação,
planta e corte, como nos desenhos de detalhamento"). Geometria pura (mm), sem desenhar: a pintura é de
nucleo/memoria_calculo/secao_chumbador_fig. Unidades: mm; origem da planta = centro do ressalto (ou do apoio, na
placa e na laje); corte = vista pelo plano X–Z, z = 0 no topo do concreto.

configuracoes(res): uma entrada por configuração distinta (não uma por apoio) — o grupo de apoios que divide o ressalto
comum é UMA configuração (as barras de todos os apoios, na posição real ex/ey, e o contorno de cada montante); apoios
sozinhos com o mesmo chumbador, a mesma ligação e a mesma geometria também ficam juntos. Cada uma recebe uma letra
(A, B…), que é o código do rótulo na planta das bases (nucleo/chumbadores_planta).

desenho(cfg): {"planta": [primitivas], "corte": [primitivas]}; primitivas:
- {"t": "ret", "x0", "y0", "x1", "y1", "e"} (e = "ressalto" | "laje" | "placa" | "concreto");
- {"t": "circ", "c": (x, y), "r", "e"} (e = "barra" | "membro");
- {"t": "linha", "p": [(x, y), ...], "e"} (e = "chumbador" | "cabeca" | "borda" | "eixo");
- {"t": "cota", "nome", "p": ((x0, y0), (x1, y1)), "texto", "lado": +1 | -1} (texto ao lado da linha de cota)."""
from __future__ import annotations

import json

import numpy as np

from nucleo import chumbadores_geom as G

LETRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
FOLGA_PLACA = 50.0          # contorno ilustrativo da placa: 50 mm além dos chumbadores (placa não é dado)


def _da(ch: dict) -> float:
    """Diâmetro do chumbador (mm)."""
    from nucleo import chumbadores_catalogo as K, chumbadores_dados as D
    p = ch.get("produto")
    if p and p != D.TODOS:
        return float(K.item(p, ch["d"])["d_mm"])
    try:
        return float(D.diametro(ch["d"])[0])
    except ValueError:
        return 16.0


def _r_membro(ch: dict) -> float:
    return float(ch.get("r_membro") or G.R_MEMBRO_PADRAO)


def _texto_grupo(gch: dict, k: int, n_por: int) -> str:
    from nucleo import chumbadores as CH
    return (f"{CH._texto(gch)} em ressalto comum {float(gch['bx']):.0f} × {float(gch['by']):.0f} × "
            f"{float(gch['hp']):.0f} mm ({k} apoios, {n_por} por apoio), soldados nas barras")


def _chave(ch: dict, P: np.ndarray, membros: list) -> str:
    """Igualdade de configuração: chumbador, ligação, concreto e posições (mm arredondados)."""
    campos = ("ligacao", "tipo", "d", "material", "produto", "hef", "fc", "fissurado", "bx", "by", "hp", "laje", "ha",
              "borda", "linhas", "colunas", "sx", "sy", "ponta")
    d = {k: ch.get(k) for k in campos}
    if not G.ressalto(ch):
        d.pop("bx"), d.pop("by"), d.pop("hp")
    d["P"] = sorted([round(float(x)), round(float(y))] for x, y in P)
    d["M"] = sorted([round(float(x)), round(float(y)), round(float(r))] for x, y, r in membros)
    return json.dumps(d, sort_keys=True, default=str)


def configuracoes(res: list[dict]) -> list[dict]:
    """[{letra, chave, ch, P (n, 2) mm, membros [(x, y, r)], apoios [nomes], grupo (nome | None), razao, texto,
    rotulos [{"nome", "anchor_juntas"}]}] na ordem dos apoios; ver o cabeçalho do módulo."""
    from nucleo import chumbadores as CH, chumbadores_grupo as GR
    out: dict = {}
    vistos = set()
    for r in res:
        if r["junta"] in vistos:
            continue
        g = r.get("grupo")
        if g:
            rs = [x for x in res if x.get("grupo") and x["grupo"]["nome"] == g["nome"]]
            vistos.update(x["junta"] for x in rs)
            chs = [x["ch"] for x in rs]
            gch = GR.ch_grupo(chs)
            P = GR.posicoes_grupo(chs)
            membros = [(*G.excentricidade(c), _r_membro(c)) for c in chs]
            item = {"ch": gch, "P": P, "membros": membros, "apoios": [x["nome"] for x in rs], "grupo": g["nome"],
                    "juntas": [x["junta"] for x in rs], "razao": max(x["razao"] for x in rs),
                    "texto": _texto_grupo(gch, len(rs), CH.n_chumbadores(chs[0]))}
            chave = "grupo:" + _chave(gch, P, membros)
        else:
            vistos.add(r["junta"])
            ch = r["ch"]
            e = G.excentricidade(ch)
            P = G.posicoes(ch) + e
            membros = [(*e, _r_membro(ch))] if G.soldado(ch) else []
            item = {"ch": ch, "P": P, "membros": membros, "apoios": [r["nome"]], "grupo": None,
                    "juntas": [r["junta"]], "razao": r["razao"], "texto": r["texto"]}
            chave = "apoio:" + _chave(ch, P, membros)
        if chave in out:
            o = out[chave]
            o["apoios"] += item["apoios"]
            o["razao"] = max(o["razao"], item["razao"])
            o["unidades"].append(item)
        else:
            out[chave] = {**item, "chave": chave, "unidades": [item]}
    cfgs = list(out.values())
    for k, c in enumerate(cfgs):
        c["letra"] = LETRAS[k] if k < len(LETRAS) else f"Z{k}"
    return cfgs


# ---- desenho ---------------------------------------------------------------------------------------------------
def _cota(nome, p0, p1, texto, lado=1) -> dict:
    return {"t": "cota", "nome": nome, "p": (tuple(map(float, p0)), tuple(map(float, p1))), "texto": texto,
            "lado": lado}


def _contorno(cfg: dict) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) do concreto desenhado na planta: o ressalto; na laje/placa, os chumbadores + folga."""
    ch, P = cfg["ch"], np.asarray(cfg["P"], float)
    if G.ressalto(ch):
        bx, by = float(ch["bx"]) / 2, float(ch["by"]) / 2
        return -bx, -by, bx, by
    m = max(3 * FOLGA_PLACA, max((r for _, _, r in cfg["membros"]), default=0) + 2 * FOLGA_PLACA)
    return (float(P[:, 0].min()) - m, float(P[:, 1].min()) - m, float(P[:, 0].max()) + m, float(P[:, 1].max()) + m)


def planta(cfg: dict) -> list[dict]:
    """Primitivas da planta: concreto, montantes, barras na posição real e as cotas de borda por face."""
    ch, P = cfg["ch"], np.asarray(cfg["P"], float)
    da = _da(ch)
    x0, y0, x1, y1 = _contorno(cfg)
    out = []
    if G.ressalto(ch):
        out.append({"t": "ret", "x0": x0, "y0": y0, "x1": x1, "y1": y1, "e": "ressalto"})
    else:
        out.append({"t": "ret", "x0": x0, "y0": y0, "x1": x1, "y1": y1, "e": "laje" if G.laje(ch) else "concreto"})
        if not G.soldado(ch):
            f = FOLGA_PLACA + da / 2
            out.append({"t": "ret", "x0": float(P[:, 0].min()) - f, "y0": float(P[:, 1].min()) - f,
                        "x1": float(P[:, 0].max()) + f, "y1": float(P[:, 1].max()) + f, "e": "placa"})
        if ch.get("borda") is not None:                          # borda livre do lado +X
            xb = float(P[:, 0].max()) + float(ch["borda"])
            out.append({"t": "linha", "p": [(xb, y0), (xb, y1)], "e": "borda"})
            out.append(_cota("borda", (float(P[:, 0].max()), y0 + 0.25 * (y1 - y0)), (xb, y0 + 0.25 * (y1 - y0)),
                             f"ca = {float(ch['borda']):.0f}"))
    for x, y, r in cfg["membros"]:
        out.append({"t": "circ", "c": (float(x), float(y)), "r": float(r), "e": "membro"})
    for x, y in P:
        out.append({"t": "circ", "c": (float(x), float(y)), "r": da / 2, "e": "barra"})
    if G.ressalto(ch):
        out += _cotas_ressalto(ch, P, cfg)
    out += _cotas_arranjo(ch, P, cfg, x0, y0, x1, y1)
    return out


def _cotas_arranjo(ch: dict, P: np.ndarray, cfg: dict, x0, y0, x1, y1) -> list[dict]:
    """Raio da circunferência (ressalto/laje com 2+ chumbadores por apoio) e espaçamentos da placa."""
    out = []
    if G.soldado(ch) and cfg.get("grupo") is None and len(P) > 1:
        cx, cy = G.excentricidade(ch)
        k = int(np.argmax(P[:, 0] - P[:, 1]))                   # chumbador de baixo à direita
        out.append(_cota("R", (cx, cy), tuple(P[k]), f"R = {float(np.hypot(*(P[k] - (cx, cy)))):.0f}", 1))
    elif not G.soldado(ch):
        xs, ys = sorted({round(float(v), 1) for v in P[:, 0]}), sorted({round(float(v), 1) for v in P[:, 1]})
        f = 0.08 * (x1 - x0)
        if len(xs) > 1:
            out.append(_cota("sx", (xs[0], y1 - f), (xs[1], y1 - f), f"sx = {xs[1] - xs[0]:.0f}", 1))
        if len(ys) > 1:
            out.append(_cota("sy", (x1 - f, ys[0]), (x1 - f, ys[1]), f"sy = {ys[1] - ys[0]:.0f}", 1))
    return out


def _cotas_ressalto(ch: dict, P: np.ndarray, cfg: dict) -> list[dict]:
    """Cotas da planta do ressalto: B e L por fora, distância dos chumbadores a cada face e espaçamentos."""
    bx, by = float(ch["bx"]) / 2, float(ch["by"]) / 2
    fora = 0.22 * max(bx, by)
    out = [_cota("B", (-bx, -by - 2 * fora), (bx, -by - 2 * fora), f"B = {2 * bx:.0f}", -1),
           _cota("L", (-bx - 2 * fora, -by), (-bx - 2 * fora, by), f"L = {2 * by:.0f}", -1)]
    c = {"-x": bx + P[:, 0].min(), "+x": bx - P[:, 0].max(), "-y": by + P[:, 1].min(), "+y": by - P[:, 1].max()}
    ix = {f: int(np.argmin(P[:, 0])) if f == "-x" else int(np.argmax(P[:, 0])) if f == "+x" else
          int(np.argmin(P[:, 1])) if f == "-y" else int(np.argmax(P[:, 1])) for f in c}
    for f, v in c.items():
        x, y = P[ix[f]]
        if f == "-x":
            out.append(_cota("c-x", (-bx, y), (x, y), f"{v:.0f}", 1))
        elif f == "+x":
            out.append(_cota("c+x", (x, y), (bx, y), f"{v:.0f}", 1))
        elif f == "-y":
            out.append(_cota("c-y", (x, -by), (x, y), f"{v:.0f}", 1))
        else:
            out.append(_cota("c+y", (x, y), (x, by), f"{v:.0f}", 1))
    xs, ys = sorted({round(float(v), 1) for v in P[:, 0]}), sorted({round(float(v), 1) for v in P[:, 1]})
    if len(xs) == 2:
        out.append(_cota("sx", (xs[0], by + fora), (xs[1], by + fora), f"s = {xs[1] - xs[0]:.0f}", 1))
    if len(ys) == 2:
        out.append(_cota("sy", (bx + fora, ys[0]), (bx + fora, ys[1]), f"s = {ys[1] - ys[0]:.0f}", 1))
    if cfg.get("grupo") is None and len(P) and any(abs(v) > 0.5 for v in G.excentricidade(ch)):
        ex, ey = G.excentricidade(ch)
        out.append(_cota("ex", (0.0, by + fora), (ex, by + fora), f"ex = {ex:.0f}", 1))
        out.append(_cota("ey", (bx + fora, 0.0), (bx + fora, ey), f"ey = {ey:.0f}", 1))
    return out


def corte(cfg: dict) -> list[dict]:
    """Primitivas do corte (X–Z): ressalto sobre a laje (ou a laje, ou o bloco sob a placa), chumbadores até hef com
    a cabeça, cotas hef, H do ressalto e laje/ha."""
    ch, P = cfg["ch"], np.asarray(cfg["P"], float)
    hef, da = float(ch["hef"]), _da(ch)
    x0, _, x1, _ = _contorno(cfg)
    out = []
    xs = sorted({round(float(v), 1) for v in P[:, 0]})
    if G.ressalto(ch):
        hp, laje = float(ch["hp"]), float(ch.get("laje") or 0.0)
        larg = 0.5 * (x1 - x0)
        out.append({"t": "ret", "x0": x0, "y0": -hp, "x1": x1, "y1": 0.0, "e": "ressalto"})
        if laje > 0:
            out.append({"t": "ret", "x0": x0 - larg, "y0": -hp - laje, "x1": x1 + larg, "y1": -hp, "e": "laje"})
            out.append(_cota("laje", (x1 + 1.15 * larg, -hp), (x1 + 1.15 * larg, -hp - laje), f"laje = {laje:.0f}"))
        out.append(_cota("H", (x1 + 0.15 * larg, 0.0), (x1 + 0.15 * larg, -hp), f"H = {hp:.0f}"))
    else:
        ha = float(ch.get("ha") or ch.get("laje") or 0.0) if G.laje(ch) else float(ch.get("ha") or 0.0)
        fundo = -(ha if ha > 0 else 1.5 * hef)
        out.append({"t": "ret", "x0": x0, "y0": fundo, "x1": x1, "y1": 0.0, "e": "laje" if G.laje(ch) else "concreto"})
        if ha > 0:
            out.append(_cota("ha", (x1 + 0.1 * (x1 - x0), 0.0), (x1 + 0.1 * (x1 - x0), fundo),
                             f"{'laje' if G.laje(ch) else 'ha'} = {ha:.0f}"))
        if not G.soldado(ch):
            f = FOLGA_PLACA + da / 2
            out.append({"t": "ret", "x0": float(P[:, 0].min()) - f, "y0": 0.0, "x1": float(P[:, 0].max()) + f,
                        "y1": 25.0, "e": "placa"})
    topo = 60.0 if G.soldado(ch) else 50.0
    for x in xs:
        out.append({"t": "linha", "p": [(x, topo), (x, -hef)], "e": "chumbador", "d": da})
        out.append({"t": "linha", "p": [(x - 1.2 * da, -hef), (x + 1.2 * da, -hef)], "e": "cabeca"})
    for x, r in sorted({(round(float(x), 1), float(r)) for x, _, r in cfg["membros"]}):   # montantes em vista
        out.append({"t": "ret", "x0": x - r, "y0": 0.0, "x1": x + r, "y1": topo + 140.0, "e": "membro"})
    xc = xs[0]
    out.append(_cota("hef", (x0 - 0.12 * (x1 - x0), 0.0), (x0 - 0.12 * (x1 - x0), -hef), f"hef = {hef:.0f}", -1))
    out.append({"t": "linha", "p": [(xc, -hef), (x0 - 0.12 * (x1 - x0), -hef)], "e": "eixo"})
    return out


def desenho(cfg: dict) -> dict:
    """{"planta": [...], "corte": [...]} da configuração (ver o cabeçalho)."""
    return {"planta": planta(cfg), "corte": corte(cfg)}
