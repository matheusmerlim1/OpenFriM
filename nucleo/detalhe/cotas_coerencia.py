"""Conferência lógica das medidas do detalhamento (o que um engenheiro confere ao revisar a folha).

- cadeia que não soma: parciais (eixo a eixo) e o total da mesma cadeia na mesma referência (±1 mm);
- texto que não é a medida: cota h/v cujo número difere da distância entre os pontos (fora vista interrompida);
- "n × p" que não fecha: a cota parcial repetida com n·p diferente do trecho;
- EL sem Z: nível desenhado sem nó do modelo naquele Z (±1 mm), ou texto que não é o Z exato;
- nível com nome errado: TOPO DO PILAR / BANZO / BASE sem a peça correspondente naquele Z;
- cota fora do recorte: no detalhe (vista com círculo), cota que mede ponto fora do círculo;
- texto de cota longe da sua linha e setas fundidas nas cadeias curtas (nucleo/detalhe/cota_linear, rodada 8c);
- cota que mede o nada (detalhes): extremidade que não cai num ponto real da geometria visível — eixo/face de
  barra que cruza a direção medida, ou ponta livre de barra (nó de passagem de um banzo contínuo não é ponto da peça).
conferir(m, des) → lista de textos (vazia = coerente)."""
from __future__ import annotations

import math
import re

import numpy as np

TOL = 1.0


def _num(t) -> float | None:
    """Número do texto da cota ("700", "700 (EIXOS)"); "n × p" e texto livre → None."""
    r = re.match(r"\s*([\d.]+(?:,\d+)?)\s*(\(.*\))?\s*$", str(t))
    return float(r.group(1).replace(".", "").replace(",", ".")) if r else None


def _cadeias(fo, v, cs) -> list[str]:
    out = []
    for tipo in ("h", "v"):
        parc = [c for c in cs if c["tipo"] == tipo and f":{tipo}:" in c["id"]]
        tot = [c for c in cs if c["tipo"] == tipo and f":{tipo}T:" in c["id"]]
        for t in tot if parc else ():
            soma = sum(c["b"] - c["a"] for c in parc if t["a"] - TOL <= c["a"] and c["b"] <= t["b"] + TOL)
            if abs(soma - (t["b"] - t["a"])) > TOL:
                out.append(f"{fo.tipo}/{v.id}: cadeia {tipo} soma {soma:.0f} ≠ total {t['texto']}")
    return out


def _textos(fo, v, cs) -> list[str]:
    out = []
    if getattr(v.geo, "quebras", None):
        return out
    for c in cs:
        if c["tipo"] in ("h", "v") and not c.get("usuario"):
            n = _num(c.get("auto", c["texto"]))
            if n is not None and abs(n - abs(c["b"] - c["a"])) > TOL:
                out.append(f"{fo.tipo}/{v.id}: cota {c['id']} diz {c['texto']} e mede {abs(c['b'] - c['a']):.0f}")
        if c["tipo"] in ("hs", "h", "v"):
            r = re.match(r"\s*(\d+)\s*[×x]\s*([\d.,]+)", str(c["texto"]))
            if r and abs(int(r.group(1)) * float(r.group(2).replace(",", ".")) - abs(c["b"] - c["a"])) > TOL:
                out.append(f"{fo.tipo}/{v.id}: {c['texto']} ≠ trecho {abs(c['b'] - c['a']):.0f}")
    return out


def _z_reais(m) -> np.ndarray:
    return np.array(sorted({round(float(p[2]), 1) for p in m.juntas.values()}))


def _pecas_no_nivel(m, z) -> set:
    """O que existe no Z: apoio, topo de barra vertical, barra horizontal."""
    out = set()
    rs = [n for n, r in (getattr(m, "restricoes", None) or {}).items() if any(r)]
    if any(abs(float(m.juntas[n][2]) - z) <= TOL for n in rs):
        out.add("BASE")
    for b in m.barras.values():
        a, c = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
        if abs(a[2] - z) <= TOL and abs(c[2] - z) <= TOL:
            out.add("BANZO")
        elif math.hypot(*(a - c)[:2]) < TOL and abs(max(a[2], c[2]) - z) <= TOL:
            out.add("TOPO")
    return out


def _niveis(m, fo, v, cs, zs) -> list[str]:
    from nucleo.detalhe import cotas as C, eixos as EX
    out = []
    for c in cs:
        if c["tipo"] != "el":
            continue
        z = float(c["a"])
        if not len(zs) or float(np.abs(zs - z).min()) > TOL:
            out.append(f"{fo.tipo}/{v.id}: {c['texto']} sem nó do modelo nesse Z")
            continue
        esperado = EX.texto_m(z) if "nome" in c else C.texto_el(z)
        if str(c.get("auto", c["texto"])) != esperado:
            out.append(f"{fo.tipo}/{v.id}: nível {c['texto']} ≠ Z {z:.0f} ({esperado})")
        pecas = _pecas_no_nivel(m, z) if c.get("nome") else set()
        nome = str(c.get("nome") or "").upper()
        for chave, palavra in (("TOPO", "TOPO DO PILAR"), ("BANZO", "BANZO"), ("BASE", "BASE DOS PILARES")):
            if palavra in nome and chave not in pecas:
                out.append(f"{fo.tipo}/{v.id}: nível {c['texto']} '{c['nome']}' sem {chave.lower()} nesse Z")
    return out


def _recorte(fo, v, cs) -> list[str]:
    R = getattr(v, "circulo", None)
    if not R:
        return []
    out = []
    for c in cs:
        if c["tipo"] not in ("h", "v"):
            continue
        for ch in ("a", "b"):
            if "p" + ch not in c:
                continue
            x, y = (c[ch], c["p" + ch]) if c["tipo"] == "h" else (c["p" + ch], c[ch])
            if math.hypot(x - v.cx, y - v.cy) > float(R) * 1.001:
                out.append(f"{fo.tipo}/{v.id}: cota {c['texto']} mede ponto fora do recorte")
                break
    return out


def _ponto_real(S: np.ndarray, p, k: int) -> bool:
    """p (mm do modelo) é ponto da peça para uma cota que mede a coordenada k (0: horizontal, 1: vertical): sobre
    um segmento desenhado não paralelo à direção medida, ou ponta de segmentos todos de um só lado (ponta livre)."""
    if not len(S):
        return True
    a, b = S[:, 0], S[:, 1]
    d = b - a
    L2 = (d * d).sum(1)
    t = np.clip(((p - a) * d).sum(1) / np.where(L2 > 0, L2, 1.0), 0.0, 1.0)
    dist = np.hypot(*(a + t[:, None] * d - p).T)
    L = np.sqrt(L2)
    cruza = (L > TOL) & (np.abs(d[:, k]) < 0.985 * np.where(L > 0, L, 1.0))
    if bool(((dist <= TOL) & cruza).any()):
        return True
    ponta = (L > TOL) & ((np.hypot(*(a - p).T) <= TOL) | (np.hypot(*(b - p).T) <= TOL))
    if not ponta.any():
        return False
    lados = {int(np.sign(round(float(x), 3))) for x in ((a + b) / 2 - p)[ponta, k]}
    return len(lados - {0}) <= 1


def _pontos_reais(fo, v, cs) -> list[str]:
    """Só nos detalhes (recorte, treliça, ligação): as cotas deles vêm dos nós; nas vistas gerais as cotas de eixo
    medem a malha (pé de pilar, barra de topo na vista)."""
    from nucleo.detalhe import folhas as FL
    if getattr(v.geo, "quebras", None) or not (getattr(v, "circulo", None) or
                                               FL.base(v.id).startswith(("tre:", "lig:"))):
        return []
    bl = [np.stack([P, np.roll(P, -1, axis=0)], axis=1) for P in
          (np.asarray(b, float) for b in getattr(v.geo, "blocos", None) or ()) if len(P) > 2]   # arestas do bloco
    S = np.concatenate([np.asarray(v.geo.eixos, float).reshape(-1, 2, 2),
                        np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)] + bl)
    out = []
    for c in cs:
        if c["tipo"] not in ("h", "v") or c.get("usuario"):
            continue
        k = 0 if c["tipo"] == "h" else 1
        for ch in ("a", "b"):
            if "p" + ch not in c:
                continue
            p = np.array((c[ch], c["p" + ch]) if k == 0 else (c["p" + ch], c[ch]), float)
            if not _ponto_real(S, p, k):
                out.append(f"{fo.tipo}/{v.id}: cota {c['texto']} mede ponto sem peça ({p[0]:.0f}, {p[1]:.0f})")
                break
    return out


def conferir(m, des) -> list[str]:
    zs = _z_reais(m)
    out: list[str] = []
    for fo in des.folhas:
        for v in fo.vistas:
            cs = [c for c in v.cotas if not c.get("oculta")]
            out += _cadeias(fo, v, cs) + _textos(fo, v, cs) + _niveis(m, fo, v, cs, zs) + _recorte(fo, v, cs)
            out += _pontos_reais(fo, v, cs)
    from nucleo.detalhe import cota_linear as CL
    return out + CL.conferir(des)
