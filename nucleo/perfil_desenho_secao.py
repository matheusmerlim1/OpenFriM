"""Perfil desenhado (nucleo.perfil_desenho) → regiões, verificação de contorno fechado e seção do modelo.

- verificar: pontas soltas (ponta de linha/arco que não encontra outra) = contorno ABERTO, com o lugar de cada uma;
- regiões fechadas (nucleo.regioes_esboco: cruzamentos partem as linhas; contorno dentro de contorno = furo), escolhidas
  por pontos-semente (e["regioes"]) como os "Contornos selecionados" do SOLIDWORKS; sem escolha valem as de nível par
  (tubo = quadrado externo menos o interno);
- propriedades pelo polígono com furos (nucleo.perfis_sw: A, I, S, Z, r, centroide; arcos/círculos discretizados a
  cada 3°). Forma reconhecida (I, U, tubo, caixão, cantoneira, tê, barras) só se o desenho já está na orientação do
  programa — senão "General"; J aproximado (Bredt por célula na seção fechada, placas/Saint-Venant na aberta), Cw das
  fórmulas da forma (0 na General).

A seção leva "Contorno" (vista 3D com a forma real, centrada na caixa) e "Desenho" (o esboço em JSON, para reabrir e
editar); as duas são geometria só do programa (constantes.GEOMETRIA) e vão no .$2k pela tabela própria.
"""
from __future__ import annotations

import math

import numpy as np

from . import perfil_desenho as D
from . import perfis_sw as PS
from . import regioes_esboco as RE
from .relacoes.referencias import raio

PASSO = PS.PASSO_ARCO                 # 3°: o círculo vira polígono de 120 lados (erro de área ~0,02 %)
TOL = 0.05                            # mm — pontas que se encontram


def segmentos(e: dict) -> list[tuple[np.ndarray, np.ndarray]]:
    """Linhas e arcos (discretizados) como segmentos 2D."""
    out = [(D.p2(o["a"]), D.p2(o["b"])) for o in e["linhas"]]
    for o in e["arcos"]:
        c, r = D.p2(o["c"]), raio(o)
        t0 = math.atan2(*(D.p2(o["a"]) - c)[::-1])
        var = 2 * math.pi if o.get("circulo") else (math.atan2(*(D.p2(o["b"]) - c)[::-1]) - t0) % (2 * math.pi)
        n = max(2, math.ceil(var / PASSO))
        pts = [c + r * np.array([math.cos(t0 + var * k / n), math.sin(t0 + var * k / n)]) for k in range(n + 1)]
        if o.get("circulo"):
            pts[-1] = pts[0]
        else:
            pts[-1] = D.p2(o["b"])
        out += list(zip(pts[:-1], pts[1:]))
    return out


def pontas_soltas(e: dict, tol: float = TOL) -> list[np.ndarray]:
    """Pontas de linha/arco que não encontram nenhuma outra ponta nem passam sobre outra entidade (contorno aberto)."""
    pontas = []
    for o in e["linhas"]:
        pontas += [D.p2(o["a"]), D.p2(o["b"])]
    for o in e["arcos"]:
        if not o.get("circulo"):
            pontas += [D.p2(o["a"]), D.p2(o["b"])]
    segs = segmentos(e)
    out = []
    for i, p in enumerate(pontas):
        n = sum(1 for j, q in enumerate(pontas) if j != i and np.linalg.norm(p - q) <= tol)
        if n:
            continue
        toca = 0                                       # ponta no meio de outra entidade (T) também fecha
        for a, b in segs:
            d = b - a
            t = (p - a) @ d / max(d @ d, 1e-30)
            if 1e-6 < t < 1 - 1e-6 and np.linalg.norm(a + t * d - p) <= tol:
                toca += 1
        if not toca:
            out.append(p)
    return out


def regioes(e: dict) -> list[dict]:
    return RE.regioes(segmentos(e), TOL) if (e["linhas"] or e["arcos"]) else []


def regiao_em(rs: list[dict], p) -> int | None:
    """A menor região que contém o ponto (fora dos furos dela)."""
    from .malha_poligono import _dentro
    q = np.asarray(p, float)[None]
    cands = [k for k, r in enumerate(rs) if _dentro(q, r["anel"])[0] and not any(_dentro(q, f)[0] for f in r["furos"])]
    return min(cands, key=lambda k: rs[k]["bruta"]) if cands else None


def selecionadas(e: dict, rs: list[dict] | None = None) -> list[int]:
    """Regiões escolhidas (pelas sementes); sem semente nenhuma, as de nível par (como a extrusão do SOLIDWORKS)."""
    rs = regioes(e) if rs is None else rs
    if not e.get("regioes"):
        return RE.padrao(rs)
    ks = [regiao_em(rs, q) for q in e["regioes"]]
    return sorted({k for k in ks if k is not None})


def alternar(e: dict, p) -> list[int]:
    """Clique numa região: entra ou sai da escolha (a 1ª escolha parte das de nível par). Devolve a escolha."""
    rs = regioes(e)
    k = regiao_em(rs, p)
    sel = selecionadas(e, rs)
    if k is not None:
        sel = sorted(set(sel) ^ {k})
    e["regioes"] = [RE._interior(rs[i]) for i in sel]
    return sel


def manter_escolha(e: dict, rs_antes: list[dict], sel_antes: list[int]) -> None:
    """Depois de mudar o desenho: se as regiões continuam as mesmas (mesmo número), a escolha vai junto."""
    rs = regioes(e)
    if e.get("regioes") and len(rs) == len(rs_antes):
        e["regioes"] = [RE._interior(rs[k]) for k in sel_antes if k < len(rs)]
    elif e.get("regioes"):
        e["regioes"] = []


def verificar(e: dict) -> dict:
    """{"fechado", "soltas": [pontos], "regioes": n, "escolhidas": [k], "msg"}."""
    soltas = pontas_soltas(e)
    rs = regioes(e)
    sel = selecionadas(e, rs)
    if not (e["linhas"] or e["arcos"]):
        msg = "Desenhe o perfil (linhas, retângulos, círculos, arcos)."
    elif soltas:
        lugares = "; ".join(f"({p[0]:.4g}, {p[1]:.4g})" for p in soltas[:6])
        msg = f"Contorno ABERTO: {len(soltas)} ponta(s) solta(s) em {lugares} mm — feche o desenho nesses pontos."
    elif not rs:
        msg = "Nenhuma região fechada."
    elif not sel:
        msg = "Contorno fechado: clique a(s) região(ões) que formam o perfil."
    else:
        A = sum(rs[k]["area"] for k in sel)
        furos = sum(len(rs[k]["furos"]) for k in sel)
        msg = (f"Contorno fechado: {len(sel)} região(ões) escolhida(s), {furos} furo(s), A = {A / 100:.4g} cm². "
               "Clique uma região para tirar/pôr.")
    return {"fechado": not soltas and bool(rs), "soltas": soltas, "regioes": len(rs), "escolhidas": sel, "msg": msg}


def aneis(e: dict) -> list[np.ndarray]:
    """Anéis da seção (externos anti-horários, furos horários), na ordem: maior externo primeiro."""
    v = verificar(e)
    if not v["fechado"]:
        raise ValueError(v["msg"])
    rs = regioes(e)
    sel = selecionadas(e, rs)
    if not sel:
        raise ValueError("nenhuma região escolhida")
    out = []
    for k in sorted(sel, key=lambda k: -rs[k]["bruta"]):
        out.append(np.asarray(rs[k]["anel"], float))
        out += [np.asarray(f, float) for f in rs[k]["furos"]]
    return out


def _mesma(a: list[np.ndarray], b: list[np.ndarray]) -> bool:
    if len(a) != len(b):
        return False
    return all(x.shape == y.shape and (np.allclose(x, y, atol=1e-6) or np.allclose(x, y[::-1], atol=1e-6))
               for x, y in zip(a, b))


def _j_celulas(rs: list[np.ndarray], A: float) -> float:
    """J aproximado da seção com furos: Bredt por célula, J = 4·Am²·t/s, Am = média das áreas do contorno de fora e
    do furo, s = média dos perímetros, t = A / soma dos perímetros médios."""
    ext = [r for r in rs if PS.area_assinada(r) > 0]
    furos = [r for r in rs if PS.area_assinada(r) < 0]
    per = [float(np.linalg.norm(np.roll(r, -1, axis=0) - r, axis=1).sum()) for r in rs]
    pe = sum(p for r, p in zip(rs, per) if PS.area_assinada(r) > 0)
    J = 0.0
    for f, pf in ((f, p) for f, p in zip(rs, per) if PS.area_assinada(f) < 0):
        dono = next((x for x in ext if PS.dentro(f[0], x)), ext[0])
        am = (abs(PS.area_assinada(dono)) / max(len(furos), 1) + abs(PS.area_assinada(f))) / 2
        s = (pe / max(len(furos), 1) + pf) / 2
        t = A / max(sum(per) / 2, 1e-9)
        J += 4 * am ** 2 * t / max(s, 1e-9)
    return J


def entrada(e: dict, familia: str = "Desenhado") -> dict:
    """Entrada no formato do catálogo (nucleo.perfis_sw.entrada) com os anéis centrados na caixa envolvente."""
    rs = aneis(e)
    tudo = np.vstack(rs)
    c = (tudo.min(axis=0) + tudo.max(axis=0)) / 2
    rs = [r - c for r in rs]
    forma = "G"
    if len(rs) <= 2 and (len(rs) == 1 or PS.area_assinada(rs[1]) < 0):
        f, rc = PS.classificar([r.copy() for r in rs])
        if _mesma(rc, rs) or f in ("Pipe", "O"):
            forma, rs = f, rc
    ent = PS.entrada(forma, rs, familia)
    if forma == "G" and any(PS.area_assinada(r) < 0 for r in rs):
        ent["secao"]["TorsConst"] = round(_j_celulas(rs, ent["A"]), 6)
    ent["forma_desenho"] = forma
    return ent


def secao(nome: str, material: str, e: dict) -> dict:
    """Seção do modelo (campos do SAP2000) com "Contorno" (vista 3D) e "Desenho" (o esboço, para reabrir)."""
    from .modelador import secao_de_entrada
    ent = entrada(e)
    contorno = ent.pop("contorno", None) or [np.round(np.asarray(r, float), 3).tolist() for r in aneis(e)]
    ent.pop("forma_desenho", None)
    s = secao_de_entrada(ent, nome, material)
    s["SectionName"], s["Material"] = nome, material
    if s.get("Area") and "R33" not in s:
        s["R33"], s["R22"] = math.sqrt(s["I33"] / s["Area"]), math.sqrt(s["I22"] / s["Area"])
    s = {k: (float(v) if isinstance(v, np.floating) else v) for k, v in s.items()}
    s["Contorno"] = contorno
    s["Desenho"] = D.exportar(e)
    return s


def entrada_catalogo(nome: str, e: dict, familia: str) -> dict:
    """Entrada para Meus perfis: forma "G" com a seção pronta em "secao" (com Contorno e Desenho)."""
    s = secao(nome, "A36", e)
    sec = {k: v for k, v in s.items() if k not in ("SectionName", "Material")}
    return {"familia": familia, "forma": "G", "A": s["Area"], "d": s.get("t3", 0.0), "bf": s.get("t2", 0.0),
            "secao": sec}
