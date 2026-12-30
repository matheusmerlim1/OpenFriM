"""Vista de detalhe ampliada ligada à chamada de detalhe, como no SOLIDWORKS: o círculo na vista-mãe marca a região e a
vista "DETALHE A  ESC. 1:N" mostra só o que está dentro dele, ampliado, com os perfis em contorno e o círculo de
limite.

Chamada ligada (estado "chamadas", tipo "detalhe") — além de ponta/pos/numero:
    vista    — id da vista-mãe (na mesma folha)
    centro   — [x, y] centro da região em mm do modelo, nas coordenadas da vista-mãe
    raio_mod — raio da região em mm do modelo
O círculo acompanha a vista-mãe (mover/mudar a escala dela leva o círculo junto). A vista de detalhe tem id
"d:<id da chamada>"; as edições dela ficam em estado["vistas"] como as das outras vistas (pos, escala, título).
Escala automática: a da lista padrão que deixa o círculo com ~DIAM mm no papel (no mínimo 2× a da mãe). Posição
automática: o lugar livre da folha mais perto da vista-mãe; o usuário arrasta."""
from __future__ import annotations

import numpy as np

from nucleo import idioma as I
from nucleo.detalhe import folhas as FL, formatos as F, projecao as P, tabela as T

PREFIXO = "d:"
DIAM = 80.0                   # mm no papel do círculo ampliado (escala automática)
PAD = (10.0, 10.0, 16.0, 6.0)  # (esq, dir, baixo, cima) em volta do círculo: título embaixo
L_TITULO = 48.0               # mm: largura do título "DETALHE X  ESC. 1:N" (3,5 mm)
PASSO = 5.0                   # mm da busca do lugar livre
PAD_VISTA = 8.0               # mm em volta das outras vistas
PESO_CARIMBO = 10.0           # sem lugar livre: cobrir o carimbo pesa mais que cobrir uma vista
FATOR_BARRA = 2.0             # barra que sai de um nó do círculo e mede até isso × o raio: entra inteira
MARGEM = 0.12                 # fração do raio em volta dos nós da região ampliada
MAX_CRESCER = 3.0             # a região cresce no máximo isso × o raio pedido


def id_vista(c: dict) -> str:
    """Id da vista de detalhe/corte da chamada c: o prefixo da folha da vista-mãe ("f4/" numa 2ª folha do mesmo tipo,
    nucleo/detalhe/folhas.prefixos) + "d:" (detalhe) ou "s:" (corte) + id da chamada."""
    mae = str(c.get("vista") or "")
    return mae[:len(mae) - len(FL.base(mae))] + ("s:" if c.get("tipo") == "corte" else PREFIXO) + str(c.get("id"))


def ligadas(fo, est) -> list[dict]:
    from nucleo.detalhe import chamadas as CH
    ids = {v.id for v in fo.vistas}
    return [c for c in CH.da_folha(est, fo.id, fo.numero) if c.get("tipo") == "detalhe" and c.get("vista") in ids
            and isinstance(c.get("centro"), (list, tuple)) and float(c.get("raio_mod") or 0) > 0]


def do_papel(v, x, y) -> tuple[float, float]:
    """Ponto do papel → mm do modelo nas coordenadas da vista v."""
    return v.cx + (x - v.centro[0]) * v.escala, v.cy + (y - v.centro[1]) * v.escala


def no_papel(v, cx, cy) -> tuple[float, float]:
    return v.centro[0] + (cx - v.cx) / v.escala, v.centro[1] + (cy - v.cy) / v.escala


def circulo(fo, c) -> tuple | None:
    """(ponta, raio) do círculo da chamada no papel, pela vista-mãe (a região já com os nós inteiros, regiao);
    None = chamada solta (ponta/raio dela)."""
    v = next((v for v in fo.vistas if v.id == c.get("vista")), None)
    if v is None or not isinstance(c.get("centro"), (list, tuple)) or not float(c.get("raio_mod") or 0) > 0:
        return None
    ex = getattr(fo, "extras", None) or {}
    if any(c.get("id") == i for i, _l, _f in list(ex.get("tre_chamadas") or ()) + list(ex.get("base_chamadas") or ())):
        cx, cy, R = float(c["centro"][0]), float(c["centro"][1]), float(c["raio_mod"])    # treliça / base típica
    else:
        (cx, cy), R = regiao(v.geo, c["centro"], float(c["raio_mod"]))
    return no_papel(v, cx, cy), R / v.escala


def regiao(geo, centro, R: float) -> tuple[tuple[float, float], float]:
    """(centro, raio) da região do detalhe contendo os NÓS INTEIROS que ela mostra: toda barra que sai de um nó
    dentro do círculo e mede até FATOR_BARRA × o raio (diagonal, montante, trecho de banzo) entra inteira, com o
    ponto de trabalho da outra ponta — o círculo não corta a diagonal antes do nó onde ela chega. Barra longa ou
    que só atravessa o círculo continua recortada. A região cresce (e o centro anda) só o necessário, até
    MAX_CRESCER × o raio pedido; o usuário pode desenhar qualquer círculo."""
    c = np.asarray(centro, float)
    seg = np.asarray(geo.eixos, float).reshape(-1, 2, 2)
    if not len(seg) or R <= 0:
        return (float(c[0]), float(c[1])), float(R)
    dentro = np.linalg.norm(seg - c, axis=2) <= R
    L = np.linalg.norm(seg[:, 1] - seg[:, 0], axis=1)
    sel = dentro.any(1) & ~dentro.all(1) & (L <= FATOR_BARRA * R)
    bl = [np.asarray(b, float) for b in getattr(geo, "blocos", None) or ()                # bloco da base: inteiro
          if np.linalg.norm(np.asarray(b, float).mean(axis=0) - c) <= R]
    if not sel.any() and not bl:
        return (float(c[0]), float(c[1])), float(R)
    pts = np.concatenate([seg[dentro], seg[sel].reshape(-1, 2)] + bl)
    c2 = (pts.min(0) + pts.max(0)) / 2
    R2 = float(np.linalg.norm(pts - c2, axis=1).max()) * (1 + MARGEM)
    if float(np.linalg.norm(pts - c, axis=1).max()) <= R:
        return (float(c[0]), float(c[1])), float(R)
    return (float(c2[0]), float(c2[1])), float(min(max(R2, 1e-6), MAX_CRESCER * R))


def _recortar(seg: np.ndarray, c: np.ndarray, R: float):
    """Segmentos (k, 2, 2) recortados no círculo → (segmentos, índices de origem)."""
    if not len(seg):
        return np.zeros((0, 2, 2)), np.zeros(0, int)
    p, d = seg[:, 0] - c, seg[:, 1] - seg[:, 0]
    a = (d * d).sum(1)
    b = 2 * (p * d).sum(1)
    cc = (p * p).sum(1) - R * R
    disc = b * b - 4 * a * cc
    ok = (disc > 0) & (a > 1e-12)
    sq = np.sqrt(np.where(ok, disc, 0.0))
    a2 = np.where(ok, 2 * a, 1.0)
    t0 = np.clip((-b - sq) / a2, 0.0, 1.0)
    t1 = np.clip((-b + sq) / a2, 0.0, 1.0)
    ok &= t1 - t0 > 1e-9
    pts = np.where((a <= 1e-12)[:, None], seg[:, 0], 0.0)
    dentro = (a <= 1e-12) & (((pts - c) ** 2).sum(1) <= R * R)
    ix = np.nonzero(ok)[0]
    out = np.stack([seg[ix, 0] + t0[ix, None] * d[ix], seg[ix, 0] + t1[ix, None] * d[ix]], axis=1)
    iz = np.nonzero(dentro)[0]
    if len(iz):
        out = np.concatenate([out, seg[iz]])
        ix = np.concatenate([ix, iz])
    return out, ix


def recorte(geo, centro, R: float):
    """A vista (VistaGeo) só com o que está dentro do círculo (centro, R) — mm do modelo."""
    c = np.asarray(centro, float)
    ei, ki = _recortar(np.asarray(geo.eixos, float).reshape(-1, 2, 2), c, R)
    co, kc = _recortar(np.asarray(geo.contorno, float).reshape(-1, 2, 2), c, R)
    dono = np.asarray(geo.dono, int)
    donos = dono[kc] if len(dono) == len(geo.contorno) else np.zeros(len(kc), int)
    usadas = sorted(set(int(k) for k in ki) | set(int(k) for k in donos))
    nova = {k: n for n, k in enumerate(usadas)}
    fs = [geo.barras[k] for k in usadas]
    eixos = np.zeros((len(usadas), 2, 2))
    for s, k in zip(ei, ki):
        eixos[nova[int(k)]] = s
    meio = {geo.barras[int(k)]: tuple(s.mean(axis=0)) for s, k in zip(ei, ki)}
    for k in usadas:                                     # só o contorno dentro: o meio é o do contorno
        if geo.barras[k] not in meio:
            s = co[donos == k]
            eixos[nova[k]] = s[0]
            meio[geo.barras[k]] = tuple(s.reshape(-1, 2).mean(axis=0))
    caixa = (c[0] - R, c[1] - R, c[0] + R, c[1] + R)
    bl = [b for b in getattr(geo, "blocos", None) or [] if np.linalg.norm(np.asarray(b) - c, axis=1).max() <= R]
    return P.VistaGeo(geo.nome, eixos, co, fs, meio, caixa, np.array([nova[int(k)] for k in donos], int),
                      blocos=bl)


def escala_auto(R: float, esc_mae: float) -> float:
    """Da lista padrão: o círculo com ~DIAM mm no papel, no mínimo 2× a escala da mãe."""
    alvo = 2 * R / DIAM
    ok = [n for n in F.ESCALAS if n <= esc_mae / 2 + 1e-9]
    if not ok:
        return float(esc_mae / 2)
    return float(min(ok, key=lambda n: (abs(n - alvo) / alvo, n)))


def _ocupados(fo, extra=()) -> list:
    from nucleo.detalhe.folha import PAD as PO
    mod = fo.modelo
    out = [F.carimbo(fo.formato, mod)] + [b.ret for b in fo.blocos] + list(extra)
    rc = (getattr(fo, "extras", None) or {}).get("consolidada")
    if rc:
        out.append(rc[0])
    for k in ("obra", "tabela"):
        q = (getattr(fo, "extras", None) or {}).get(k)
        if isinstance(q, F.Ret):
            out.append(q)
    for v in fo.vistas:
        hw, hh = v.meia
        pe, pd, pb, pc = (PAD_VISTA,) * 4 if v.nome == "iso" else (PO["e"], PO["d"], PO["b"], PO["c"])
        out.append(F.Ret(v.centro[0] - hw - pe, v.centro[1] - hh - pb, 2 * hw + pe + pd, 2 * hh + pb + pc))
        out.append(_desenhado(v))
    return [o for o in out if o is not None] + notas(fo)


def _desenhado(v) -> F.Ret | None:
    """O que a vista desenha de fato (linhas, título, cotas, bolhas de eixos, balões), no papel."""
    from nucleo.detalhe import ocupacao as OC, primitivas as PR
    r = None
    for g in PR._vista(v):
        dx, dy = g.ancora if g.pai is None else (v.centro[0] + g.ancora[0], v.centro[1] + g.ancora[1])
        r = OC.unir(r, OC.caixa(g.prims, dx, dy))
    return r


def notas(fo) -> list:
    """Retângulos das notas da folha (bloco de notas gerais e notas soltas), com folga — a vista de detalhe/corte
    colocada depois não cai por cima delas."""
    from nucleo.detalhe import anotacoes as AN, ocupacao as OC, primitivas as PR
    out = []
    for nt in getattr(fo, "notas", None) or []:
        p = nt.get("pos") or (50.0, 50.0)
        r = OC.caixa(PR._nota(nt), float(p[0]), float(p[1]))
        if r is not None:
            g = AN.FOLGA_GERAIS
            out.append(F.Ret(r.x - g, r.y - g, r.w + 2 * g, r.h + 2 * g))
    return out


def _sobra(q: F.Ret, o: F.Ret) -> float:
    w = min(q.x2, o.x2) - max(q.x, o.x)
    h = min(q.y2, o.y2) - max(q.y, o.y)
    return w * h if w > 0 and h > 0 else 0.0


def lugar(fo, r_papel: float, perto, extra=(), aceitar: bool = False, pad=PAD) -> tuple[float, float] | None:
    """Centro livre mais perto de "perto" para um círculo de raio r_papel com o título embaixo. Sem lugar livre:
    None, ou (aceitar) o de menor área por cima de outras coisas (o usuário arrasta)."""
    mol = F.moldura(fo.formato, fo.modelo)
    g = T.FOLGA
    pe, pd, pb, pc = pad
    esq = max(pe + r_papel, L_TITULO / 2)                 # o título (centrado no círculo) pode ser mais largo
    w, h = esq + max(pd + r_papel, L_TITULO / 2), 2 * r_papel + pb + pc
    oc = _ocupados(fo, extra)
    melhor = None
    xs = np.arange(mol.x + g, mol.x2 - g - w + 1e-6, PASSO)
    ys = np.arange(mol.y + g, mol.y2 - g - h + 1e-6, PASSO)
    for x in xs:
        for y in ys:
            q = F.Ret(float(x), float(y), w, h)
            cx, cy = x + esq, y + pb + r_papel
            d = (cx - perto[0]) ** 2 + (cy - perto[1]) ** 2
            if melhor is not None and melhor[0] == 0.0 and d >= melhor[1]:
                continue
            area = (sum(_sobra(q, o) * (PESO_CARIMBO if k == 0 else 1.0) for k, o in enumerate(oc)) if aceitar
                    else (0.0 if not any(q.cruza(o) for o in oc) else None))
            if area is not None and (melhor is None or (area, d) < melhor[:2]):
                melhor = (area, d, (float(cx), float(cy)))
    return melhor[2] if melhor and (aceitar or melhor[0] == 0.0) else None


def vistas(fo, est, m=None) -> None:
    """Acrescenta à folha as vistas de detalhe das chamadas ligadas (com as edições delas: pos, escala, título,
    apagada). Com os detalhes de treliça ligados (m dado), o círculo sobre uma treliça aponta para o detalhe da
    treliça inteira (fo.extras["tre_chamadas"], nucleo/detalhe/trelicas_tipo.da_chamada) em vez de um recorte."""
    from nucleo.detalhe import bases as BA, trelicas_tipo as TT
    from nucleo.detalhe.folha import Vista
    ed = est["vistas"]
    novas, fora, cache = [], [], {}
    tre = m is not None and (est.get("opcoes") or {}).get("ligacoes")
    for c in ligadas(fo, est):
        vid = id_vista(c)
        e = ed.get(vid) or {}
        if e.get("apagada"):
            continue
        mae = next(v for v in fo.vistas if v.id == c["vista"])
        fs = TT.da_chamada(m, mae, c, cache) if tre and fo.tipo in ("vistas", "unica") else None
        if fs:
            fo.extras.setdefault("tre_chamadas", []).append((c.get("id"), str(c.get("numero") or "?"), fs))
            continue
        js = BA.da_chamada(m, mae, c) if tre and fo.tipo in ("vistas", "unica") else None
        if js:                                            # círculo sobre a base com chumbador: o detalhe típico dela
            fo.extras.setdefault("base_chamadas", []).append((c.get("id"), str(c.get("numero") or "?"), js))
            continue
        (cx, cy), R = regiao(mae.geo, c["centro"], float(c["raio_mod"]))
        n = float(e["escala"]) if e.get("escala") else escala_auto(R, mae.escala)
        tit = str(e.get("titulo") or "").strip() or f"{I.t('DETALHE')} {c.get('numero') or '?'}"
        pos = e.get("pos") if isinstance(e.get("pos"), (list, tuple)) and len(e["pos"]) == 2 else None
        auto = _posicionar(fo, R, n, mae, [_caixa(v) for v in novas], not e.get("escala"))
        v = Vista(mae.nome, tit, _aparado(m, mae, recorte(mae.geo, (cx, cy), R)), n, (0.0, 0.0), cx, cy, id=vid)
        v.circulo = R
        if auto is None and (pos is not None or e.get("escala")):   # editado pelo usuário: fica nesta folha
            from nucleo.detalhe.detalhe_auto import PAD_AUTO
            auto = (pos or lugar(fo, R / n, mae.centro, [_caixa(v) for v in novas], aceitar=True, pad=PAD_AUTO)
                    or mae.centro, n)
        if auto is None:                                  # sem lugar a >= 2x a mãe: vai para a folha de detalhes
            fora.append(v)
            continue
        v.centro, v.escala = auto
        if pos is not None:
            v.centro = (float(pos[0]), float(pos[1]))
        novas.append(v)
    fo.vistas += novas
    if fora:
        fo.extras["detalhes_fora"] = fora


def _aparado(m, mae, geo):
    """O recorte com as peças aparadas no nó (nucleo/detalhe/aparar), da geometria 3D da mãe ou do modelo."""
    from nucleo.detalhe import aparar as AP, projecao as P
    g = getattr(mae.geo, "fonte", None)
    if g is None or any(f not in g.barras for f in geo.barras):
        g = P.geo3d(m, geo.barras) if m is not None and geo.barras else None
    return AP.aparar(geo, g)


def _posicionar(fo, R, n, mae, extra, auto: bool):
    """(centro, 1:n): o lugar livre mais perto da mãe; não havendo, com escala automática, a próxima escala
    padrão menor (até 2× a da mãe); None = sem lugar livre na folha (vai para a folha de detalhes)."""
    from nucleo.detalhe.detalhe_auto import PAD_AUTO
    ks = [n] + ([x for x in F.ESCALAS if n < x <= mae.escala / 2] if auto else [])   # no mínimo 2x a mãe
    for k in ks:
        p = lugar(fo, R / k, mae.centro, extra, pad=PAD_AUTO)
        if p is not None:
            return p, float(k)
    return None


def _caixa(v, pad=None) -> F.Ret:
    from nucleo.detalhe.detalhe_auto import PAD_AUTO
    pe, pd, pb, pc = pad or PAD_AUTO
    r = v.circulo / v.escala
    esq, dir_ = max(pe + r, L_TITULO / 2), max(pd + r, L_TITULO / 2)
    return F.Ret(v.centro[0] - esq, v.centro[1] - r - pb, esq + dir_, 2 * r + pb + pc)
