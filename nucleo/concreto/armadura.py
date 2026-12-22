"""Arranjo da armadura da seção de concreto (pedido de 22/dez: "toda a parte de escolher bitola, se botar 2 em cima,
4 em baixo, todo possível ajuste"): a posição real de cada barra sai daqui e é usada no desenho, no As, no d e na
verificação.

Dados (seção["Concreto"]):
    elemento "pilar" | "viga"; cobrimento {"sup", "inf", "lat"} (mm, até a face do estribo — cobrimento nominal);
    agregado (dimensão máxima, mm); classe (de agressividade); aco_long / aco_estribo (materiais Rebar);
    modo "Design" (projetar) | "Check" (verificar a existente), como o ReinfType do SAP2000;
    estribo {"d", "s", "s_ext" (0 = igual), "L_ext" (zona das pontas, mm), "ramos2", "ramos3", "grampos"};
    pilar {"n_b" (barras na face de largura b, com os cantos), "n_h" (na face de altura h), "d_canto", "d_face",
           "n_circ" (seção circular)};
    camadas [{"face": "sup" | "inf", "barras": [[n, Ø], …]}] — viga: 1ª camada de cada face é a mais externa;
    extras [[y, z, Ø]] (barras a mais) e removidas [[y, z]] (barras tiradas do arranjo automático).
Coordenadas da seção: y ao longo do eixo local 2 (altura h = t3, + em cima), z ao longo do 3 (largura b = t2), origem
no centro. Bitolas da série brasileira (NBR 7480)."""
from __future__ import annotations

import math

BITOLAS = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0, 32.0, 40.0)
BITOLAS_ESTRIBO = (5.0, 6.3, 8.0, 10.0, 12.5)
TOL = 1.0                                   # mm: barra removida/extra "no mesmo lugar"


def area(d: float) -> float:
    return math.pi * float(d) ** 2 / 4.0


def fmt(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def padrao(elemento: str = "pilar") -> dict:
    """Armadura de partida (como o SAP2000 propõe ao criar a seção)."""
    c = {"elemento": elemento, "cobrimento": {"sup": 30.0, "inf": 30.0, "lat": 30.0}, "agregado": 19.0,
         "classe": "II", "aco_long": "CA-50", "aco_estribo": "CA-50", "modo": "Check",
         "estribo": {"d": 6.3, "s": 150.0, "s_ext": 0.0, "L_ext": 0.0, "ramos2": 2, "ramos3": 2, "grampos": 0},
         "extras": [], "removidas": []}
    if elemento == "pilar":
        c["pilar"] = {"n_b": 2, "n_h": 2, "d_canto": 12.5, "d_face": 12.5, "n_circ": 6}
    else:
        c["camadas"] = [{"face": "sup", "barras": [[2, 10.0]]}, {"face": "inf", "barras": [[3, 12.5]]}]
    return c


def _arranjo_linha(ds: list[float]) -> list[float]:
    """Bitolas de uma linha com as maiores nos cantos (a 1ª e a última)."""
    ds = sorted(ds, reverse=True)
    esq, dir_ = [], []
    for k, d in enumerate(ds):
        (esq if k % 2 == 0 else dir_).append(d)
    return esq + dir_[::-1]


def _linha(ds: list[float], zmax_de) -> list[tuple[float, float]]:
    """[(z, Ø)] das barras de uma linha: as das pontas encostadas no estribo, as demais igualmente espaçadas."""
    ds = _arranjo_linha(ds)
    if not ds:
        return []
    if len(ds) == 1:
        return [(0.0, ds[0])]
    z0, z1 = -zmax_de(ds[0]), zmax_de(ds[-1])
    passo = (z1 - z0) / (len(ds) - 1)
    return [(z0 + k * passo, d) for k, d in enumerate(ds)]


def expandir(grupos) -> list[float]:
    out = []
    for n, d in grupos or []:
        out += [float(d)] * int(n)
    return out


def folga_vertical(dmax: float, agregado: float) -> float:
    """Espaço livre mínimo entre camadas (18.3.2.2): 20 mm, Ø e 0,5·dmáx do agregado."""
    return max(20.0, dmax, 0.5 * agregado)


def folga_horizontal(dmax: float, agregado: float) -> float:
    """Espaço livre mínimo entre barras da mesma camada (18.3.2.2): 20 mm, Ø e 1,2·dmáx do agregado."""
    return max(20.0, dmax, 1.2 * agregado)


def barras_auto(c: dict, forma: str, b: float, h: float) -> list[tuple[float, float, float]]:
    """Barras do arranjo automático [(y, z, Ø)], antes de extras/removidas."""
    cob = c.get("cobrimento") or {}
    cs, ci, cl = (float(cob.get(k, 30.0)) for k in ("sup", "inf", "lat"))
    et = float((c.get("estribo") or {}).get("d", 0.0))
    if forma == "Circle":
        p = c.get("pilar") or {}
        n, d = int(p.get("n_circ", 6)), float(p.get("d_face", 12.5))
        r = h / 2 - cl - et - d / 2
        return [(r * math.cos(2 * math.pi * k / n + math.pi / 2), r * math.sin(2 * math.pi * k / n + math.pi / 2), d)
                for k in range(n)] if n > 0 and r > 0 else []
    if c.get("elemento") == "pilar":
        return _pilar_ret(c.get("pilar") or {}, b, h, cs, ci, cl, et)
    return _viga(c, b, h, cs, ci, cl, et)


def _pilar_ret(p, b, h, cs, ci, cl, et):
    nb, nh = max(int(p.get("n_b", 2)), 2), max(int(p.get("n_h", 2)), 2)
    dc = float(p.get("d_canto", 12.5))
    df = float(p.get("d_face", dc))
    yt, yb = h / 2 - cs - et - dc / 2, -(h / 2 - ci - et - dc / 2)
    zr = b / 2 - cl - et - dc / 2
    out = [(yt, -zr, dc), (yt, zr, dc), (yb, -zr, dc), (yb, zr, dc)]
    for y, yf in ((yt, h / 2 - cs - et - df / 2), (yb, -(h / 2 - ci - et - df / 2))):   # faces de largura b
        for k in range(1, nb - 1):
            out.append((yf, -zr + 2 * zr * k / (nb - 1), df))
    zf = b / 2 - cl - et - df / 2
    for s in (-1, 1):                                                                       # faces de altura h
        for k in range(1, nh - 1):
            out.append((yb + (yt - yb) * k / (nh - 1), s * zf, df))
    return out


def _viga(c, b, h, cs, ci, cl, et):
    out = []
    ag = float(c.get("agregado", 19.0))
    for face, cob, sinal in (("inf", ci, -1), ("sup", cs, 1)):
        y_ant, d_ant = None, 0.0
        for cam in [k for k in c.get("camadas") or [] if k.get("face") == face]:
            ds = expandir(cam.get("barras"))
            if not ds:
                continue
            dmax = max(ds)
            if y_ant is None:
                y = h / 2 - cob - et - dmax / 2
            else:
                y = y_ant - (d_ant / 2 + folga_vertical(max(dmax, d_ant), ag) + dmax / 2)
            out += [(sinal * y, z, d) for z, d in _linha(ds, lambda d: b / 2 - cl - et - d / 2)]
            y_ant, d_ant = y, dmax
    return out


def barras(c: dict, forma: str, b: float, h: float) -> list[tuple[float, float, float]]:
    """Barras reais [(y, z, Ø)]: o arranjo automático menos as removidas mais as extras."""
    rem = [tuple(map(float, r[:2])) for r in c.get("removidas") or []]
    out = [q for q in barras_auto(c, forma, b, h)
           if not any(abs(q[0] - y) <= TOL and abs(q[1] - z) <= TOL for y, z in rem)]
    return out + [(float(y), float(z), float(d)) for y, z, d in c.get("extras") or []]


def area_aco(bs) -> float:
    return sum(area(d) for _, _, d in bs)


def contar(ds) -> str:
    """[16, 16, 12.5] → '2Ø16 + 1Ø12,5' (bitolas da maior para a menor)."""
    cont: dict = {}
    for d in ds:
        cont[float(d)] = cont.get(float(d), 0) + 1
    return " + ".join(f"{n}Ø{fmt(d)}" for d, n in sorted(cont.items(), reverse=True))


def legenda(c: dict, forma: str, b: float, h: float) -> str:
    """'2Ø10 sup. / 3Ø12,5 inf. / Ø6,3 c/15 (2 ramos)' (viga) ou '8Ø16 · Ø6,3 c/15' (pilar)."""
    bs = barras(c, forma, b, h)
    e = c.get("estribo") or {}
    s = float(e.get("s", 150))
    est = f"Ø{fmt(float(e.get('d', 6.3)))} c/{fmt(s / 10)}"
    if float(e.get("s_ext") or 0) and float(e.get("L_ext") or 0):
        est += f" (pontas c/{fmt(float(e['s_ext']) / 10)})"
    if c.get("elemento") == "viga":
        sup = contar(d for y, _, d in bs if y > 0)
        inf = contar(d for y, _, d in bs if y <= 0)
        ramos = int(e.get("ramos2", 2))
        return " / ".join(t for t in (sup and f"{sup} sup.", inf and f"{inf} inf.",
                                      f"{est} ({ramos} ramos)") if t)
    return f"{contar(d for *_, d in bs)} · {est}"


def capacidade_camada(b: float, cl: float, et: float, d: float, agregado: float) -> int:
    """Quantas barras de Ø d cabem numa camada (espaço livre mínimo de 18.3.2.2)."""
    livre = b - 2 * (cl + et)
    a = folga_horizontal(d, agregado)
    return max(int((livre + a) // (d + a)), 1)


def sugerir_camadas(c: dict, b: float) -> list[str]:
    """Camadas que não cabem na largura → sugestão de dividir em 2 (ou mais) camadas."""
    cob = c.get("cobrimento") or {}
    cl, et = float(cob.get("lat", 30)), float((c.get("estribo") or {}).get("d", 0))
    ag = float(c.get("agregado", 19.0))
    out = []
    for k, cam in enumerate(c.get("camadas") or []):
        ds = expandir(cam.get("barras"))
        if not ds:
            continue
        cap = capacidade_camada(b, cl, et, max(ds), ag)
        if len(ds) > cap:
            out.append(f"{'Superior' if cam.get('face') == 'sup' else 'Inferior'} (camada {k + 1}): {len(ds)} barras "
                       f"não cabem em b = {fmt(b)} mm (máx. {cap} de Ø{fmt(max(ds))}) — use {cap} na 1ª camada e "
                       f"{len(ds) - cap} numa 2ª camada.")
    return out


def dividir_camadas(c: dict, b: float) -> dict:
    """Aplica a sugestão: o excedente de cada camada vai para uma camada nova logo atrás (mesma face)."""
    cob = c.get("cobrimento") or {}
    cl, et = float(cob.get("lat", 30)), float((c.get("estribo") or {}).get("d", 0))
    ag = float(c.get("agregado", 19.0))
    novas = []
    for cam in c.get("camadas") or []:
        ds = sorted(expandir(cam.get("barras")), reverse=True)
        while ds:
            cap = capacidade_camada(b, cl, et, max(ds), ag)
            parte, ds = ds[:cap], ds[cap:]
            grupos: dict = {}
            for d in parte:
                grupos[d] = grupos.get(d, 0) + 1
            novas.append({"face": cam.get("face", "inf"), "barras": [[n, d] for d, n in grupos.items()]})
    return {**c, "camadas": novas}


def altura_util(c: dict, forma: str, b: float, h: float, comprimida_em_cima: bool = True) -> float:
    """d: da fibra mais comprimida ao centro de gravidade das barras tracionadas (metade oposta da seção)."""
    bs = [q for q in barras(c, forma, b, h) if (q[0] < 0 if comprimida_em_cima else q[0] > 0)]
    if not bs:
        return 0.9 * h
    A = area_aco(bs)
    yc = sum(area(d) * y for y, _, d in bs) / A
    return h / 2 + (-yc if comprimida_em_cima else yc)


def alternar_barra(c: dict, forma: str, b: float, h: float, y: float, z: float, d: float) -> dict:
    """Clique no desenho: se (y, z) cai numa barra, tira-a (extra sai da lista; automática vai para "removidas");
    senão põe uma barra extra de Ø d ali. Devolve a armadura nova (c não muda)."""
    out = {**c, "extras": [list(e) for e in c.get("extras") or []],
           "removidas": [list(r) for r in c.get("removidas") or []]}
    for k, (ye, ze, de) in enumerate(out["extras"]):
        if math.hypot(ye - y, ze - z) <= max(de, 8.0):
            del out["extras"][k]
            return out
    for yb, zb, db in barras_auto(c, forma, b, h):
        if math.hypot(yb - y, zb - z) <= max(db, 8.0):
            rem = [r for r in out["removidas"] if abs(r[0] - yb) <= TOL and abs(r[1] - zb) <= TOL]
            if rem:                                       # já tirada: volta
                out["removidas"] = [r for r in out["removidas"] if r not in rem]
            else:
                out["removidas"].append([round(yb, 3), round(zb, 3)])
            return out
    out["extras"].append([round(y, 1), round(z, 1), float(d)])
    return out
