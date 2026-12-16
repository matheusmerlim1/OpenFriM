"""Membros estruturais (corpos prismáticos retos) a partir da topologia Parasolid — eixo, comprimento e seção.

Para cada corpo:
- eixo: a direção (das retas das arestas e eixos dos cilindros) com mais faces "laterais" (plano com normal
  perpendicular, cilindro com eixo paralelo); empate → a de maior extensão, salvo bloco chato e não comprido
  (espessura ≤ 1/4 da largura e comprimento ≤ 4 × largura) → a espessura (chapa);
- prismático: toda face é lateral ou é "tampa" (plano não lateral); toro/cone/esfera ou cilindro torto = não;
- seção: o contorno da tampa perpendicular ao eixo (ou, se as pontas são cortadas em ângulo, a projeção da tampa
  mais perpendicular) em coordenadas locais (e1, e2), como os segmentos de esboço de nucleo.perfis_sw:
  ["L", x1, y1, x2, y2], ["A", sx, sy, ex, ey, cx, cy, sentido], ["C", cx, cy, r] (mm);
- a, b: centroide da seção nas duas pontas (mm); "corte": contorno da seção no meio do membro (pontos 3D), no
  formato que nucleo.leitor_sw espera de cada barra."""
from __future__ import annotations

import numpy as np

from . import topologia as T

TOL_ANG = 1e-6


def _unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


def _lateral(sup: dict, d: np.ndarray) -> bool:
    if sup["tipo"] == "plano":
        return abs(float(sup["normal"] @ d)) < TOL_ANG
    if sup["tipo"] == "cilindro":
        return abs(abs(float(sup["eixo"] @ d)) - 1) < TOL_ANG
    return False


def _pontos(corpo: dict) -> np.ndarray:
    pts = list(corpo["vertices"].values())
    for ar in corpo["arestas"].values():
        if ar["curva"] is not None and ar["curva"]["tipo"] != "reta":
            pts += list(T.pontos_da_aresta(ar, 15.0))
    return np.array(pts).reshape(-1, 3)


def _candidatos(corpo: dict) -> list[np.ndarray]:
    dirs = []
    for ar in corpo["arestas"].values():
        c = ar["curva"]
        if c is not None and c["tipo"] == "reta":
            dirs.append(c["dir"])
    for f in corpo["faces"].values():
        if f["sup"]["tipo"] == "cilindro":
            dirs.append(f["sup"]["eixo"])
    unicos: list[np.ndarray] = []
    for d in dirs:
        d = _unit(d)
        if not any(abs(abs(float(d @ u)) - 1) < TOL_ANG for u in unicos):
            unicos.append(d)
    return unicos


def eixo(corpo: dict) -> np.ndarray | None:
    """Direção do eixo do membro (unitária, componente dominante positiva) ou None sem candidatos."""
    cands = _candidatos(corpo)
    if not cands:
        return None
    P = _pontos(corpo)
    faces = [f["sup"] for f in corpo["faces"].values()]

    def nota(d):
        t = P @ d if len(P) else np.zeros(1)
        return (sum(_lateral(s, d) for s in faces), float(t.max() - t.min()))

    notas = [(nota(c), c) for c in cands]
    topo = max(n[0] for n, _c in notas)
    empate = sorted((n[1], tuple(c)) for n, c in notas if n[0] == topo)
    d = np.array(empate[-1][1])                               # empate: a maior extensão (barra chata comprida)
    if len(empate) >= 3:
        fino, meio, longo = empate[0][0], empate[len(empate) // 2][0], empate[-1][0]
        if fino <= 0.25 * meio and longo <= 4 * meio:         # bloco "chato" e não comprido: chapa (espessura)
            d = np.array(empate[0][1])
    k = int(np.argmax(np.abs(d)))
    return d if d[k] > 0 else -d


def base(corpo: dict, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(e1, e2) da seção: e1 = reta mais comprida perpendicular ao eixo (o lado do perfil); e2 = d × e1."""
    melhor, comp = None, 0.0
    for ar in corpo["arestas"].values():
        c = ar["curva"]
        if c is None or c["tipo"] != "reta" or ar["a"] is None or ar["b"] is None:
            continue
        if abs(float(c["dir"] @ d)) < TOL_ANG:
            L = float(np.linalg.norm(ar["b"] - ar["a"]))
            if L > comp + 1e-6:
                melhor, comp = c["dir"], L
    if melhor is None:
        ref = np.eye(3)[int(np.argmin(np.abs(d)))]
        melhor = np.cross(d, ref)
    e1 = _unit(melhor - d * float(melhor @ d))
    k = int(np.argmax(np.abs(e1)))
    if e1[k] < 0:
        e1 = -e1
    return e1, np.cross(d, e1)


def _tampa(corpo: dict, d: np.ndarray):
    """Face plana mais perpendicular ao eixo (a tampa) e se é exatamente perpendicular."""
    planos = [f for f in corpo["faces"].values() if f["sup"]["tipo"] == "plano"]
    if not planos:
        return None, False
    f = max(planos, key=lambda f: (abs(float(f["sup"]["normal"] @ d)), -len(f["lacos"])))
    return f, abs(abs(float(f["sup"]["normal"] @ d)) - 1) < TOL_ANG


def segmentos_secao(corpo: dict, d, e1, e2, origem) -> list:
    """Segmentos 2D (mm, sistema e1/e2 com origem em `origem`) do contorno da tampa projetado ao longo do eixo."""
    f, exata = _tampa(corpo, d)
    if f is None:
        return []

    def p2(p):
        q = p - origem
        return [round(float(q @ e1), 4), round(float(q @ e2), 4)]

    segs = []
    for laco in f["lacos"]:
        for ia, _sent in laco:
            ar = corpo["arestas"].get(ia)
            if ar is None:
                continue
            c = ar["curva"]
            if c is not None and c["tipo"] == "circulo" and exata:
                cc = p2(c["centro"])
                if ar["a"] is None or ar["b"] is None:
                    segs.append(["C", cc[0], cc[1], round(c["raio"], 4)])
                else:
                    sent = 1 if float(c["normal"] @ d) * c["sentido"] > 0 else -1
                    segs.append(["A", *p2(ar["a"]), *p2(ar["b"]), *cc, sent])
                continue
            pts = T.pontos_da_aresta(ar, 5.0)
            q = [p2(p) for p in pts]
            if ar["a"] is None and len(q) > 2:
                q.append(q[0])
            segs += [["L", *q[i], *q[i + 1]] for i in range(len(q) - 1)]
    return segs


def _reamostrar(aneis, passo: float) -> np.ndarray:
    """Pontos a cada `passo` mm ao longo dos anéis (o "corte" denso que nucleo.leitor_sw.encaixar compara)."""
    out = []
    for a in aneis:
        b = np.vstack([a, a[:1]])
        for p, q in zip(b[:-1], b[1:]):
            n = max(1, int(np.ceil(np.linalg.norm(q - p) / max(passo, 1e-6))))
            out.append(p + (q - p) * (np.arange(n)[:, None] / n))
    return np.vstack(out)


def _deslocar(segs: list, dx: float, dy: float) -> list:
    out = []
    for s in segs:
        if s[0] == "L":
            out.append(["L", s[1] + dx, s[2] + dy, s[3] + dx, s[4] + dy])
        elif s[0] == "A":
            out.append(["A", s[1] + dx, s[2] + dy, s[3] + dx, s[4] + dy, s[5] + dx, s[6] + dy, s[7]])
        else:
            out.append(["C", s[1] + dx, s[2] + dy, s[3]])
    return [[round(float(v), 4) if isinstance(v, float) else v for v in s] for s in out]


def _secao_cache(segs: list, cache: dict):
    """(propriedades, forma, anéis) do contorno; seções iguais (a menos de translação) são calculadas uma vez."""
    from .. import perfis_sw as PS
    if not segs:
        return None, "", []
    x0, y0 = segs[0][1], segs[0][2]
    chave = tuple(tuple(_deslocar([sg], -x0, -y0)[0]) for sg in segs)
    if chave not in cache:
        try:
            aneis = PS.aneis_de_segmentos(_deslocar(segs, -x0, -y0))
            cache[chave] = (PS.propriedades(aneis), PS.classificar(aneis)[0], aneis)
        except (ValueError, ZeroDivisionError, IndexError):
            cache[chave] = (None, "", [])
    pr, forma, aneis = cache[chave]
    if pr is None:
        return None, "", []
    pr = dict(pr, cx=pr["cx"] + x0, cy=pr["cy"] + y0, xmin=pr["xmin"] + x0, xmax=pr["xmax"] + x0,
              ymin=pr["ymin"] + y0, ymax=pr["ymax"] + y0)
    return pr, forma, [a + (x0, y0) for a in aneis]


def membro(corpo: dict, cache: dict | None = None) -> dict:
    """Eixo, pontas, comprimento e seção do corpo; "prismatico" diz se é um membro reto (senão, só a caixa).
    cache = dicionário compartilhado entre corpos (seções iguais calculadas uma só vez)."""
    mn, mx = T.caixa(corpo)
    out = {"faces": len(corpo["faces"]), "arestas": len(corpo["arestas"]),
           "superficies": sorted({f["sup"]["tipo"] for f in corpo["faces"].values()}),
           "caixa": [mn.round(3).tolist(), mx.round(3).tolist()], "prismatico": False}
    d = eixo(corpo)
    if d is None:
        return out
    tampas = [f for f in corpo["faces"].values() if not _lateral(f["sup"], d)]
    out["prismatico"] = bool(len(tampas) >= 2 and all(f["sup"]["tipo"] == "plano" for f in tampas))
    P = _pontos(corpo)
    if not len(P):                                     # arestas só de interseção (boca de lobo): sem pontos
        return _tubo_sem_vertices(corpo, d, out, cache if cache is not None else {})
    e1, e2 = base(corpo, d)
    t = P @ d
    t0, t1 = float(t.min()), float(t.max())
    segs = segmentos_secao(corpo, d, e1, e2, np.zeros(3))     # 2D = (p·e1, p·e2): origem na reta pela origem
    out.update(eixo=d.round(9).tolist(), e1=e1.round(9).tolist(), e2=e2.round(9).tolist(),
               comprimento=round(t1 - t0, 3), segs=segs)
    pr, forma, aneis = _secao_cache(segs, cache if cache is not None else {})
    if pr is None:
        q = np.c_[P @ e1, P @ e2]
        c2 = (q.min(axis=0) + q.max(axis=0)) / 2
        out["avisos"] = ["contorno da seção não fechou — eixo pelo centro da caixa"]
    else:
        c2 = np.array([pr["cx"], pr["cy"]])
        raios = sorted({round(s[3], 3) for s in segs if s[0] == "C"}, reverse=True)
        out["secao"] = {"forma": forma, "largura": round(pr["xmax"] - pr["xmin"], 3),
                        "altura": round(pr["ymax"] - pr["ymin"], 3), "A": round(pr["A"], 3),
                        "I_e1": round(pr["I33"], 1), "I_e2": round(pr["I22"], 1), "raios": raios}
        if len(raios) == 2 and forma == "Pipe":
            out["secao"].update(D=round(2 * raios[0], 3), t=round(raios[0] - raios[1], 3))
    out["segs"] = _deslocar(segs, -c2[0], -c2[1])      # perfil no próprio sistema: origem no centroide
    lin = c2[0] * e1 + c2[1] * e2
    a, b = lin + d * t0, lin + d * t1
    out.update(a=a.round(3).tolist(), b=b.round(3).tolist())
    meio = (t0 + t1) / 2
    if aneis:
        pts = _reamostrar(aneis, max(pr["xmax"] - pr["xmin"], pr["ymax"] - pr["ymin"]) / 80) - c2
        out["corte"] = (np.outer(pts[:, 0], e1) + np.outer(pts[:, 1], e2) + lin + d * meio).round(3).tolist()
    return out


def _tubo_sem_vertices(corpo: dict, d: np.ndarray, out: dict, cache: dict) -> dict:
    """Tubo com as duas pontas cortadas por outros tubos (boca de lobo; 16/dez): as arestas são curvas de
    interseção, sem vértices. Eixo e diâmetros pelas faces cilíndricas coaxiais; pontas = onde o eixo encontra
    o eixo/posição das faces das pontas (nó de ligação com o tubo vizinho)."""
    lat = [f["sup"] for f in corpo["faces"].values() if f["sup"]["tipo"] == "cilindro" and _lateral(f["sup"], d)]
    pontas = [f["sup"] for f in corpo["faces"].values() if not _lateral(f["sup"], d) and "pos" in f["sup"]]
    if not lat or not pontas:
        out["avisos"] = ["sem vértices e sem faces cilíndricas no eixo — não lido"]
        return out
    p0 = np.asarray(lat[0]["pos"], float)
    ts = sorted(float((np.asarray(s["pos"], float) - p0) @ d) for s in pontas)
    raios = sorted({round(float(s["raio"]), 3) for s in lat}, reverse=True)[:2]
    if ts[-1] - ts[0] < 1.0:
        out["avisos"] = ["tubo sem vértices com comprimento nulo — não lido"]
        return out
    segs = [["C", 0.0, 0.0, r] for r in raios]
    pr, forma, aneis = _secao_cache(segs, cache)
    if pr is None:
        return out
    ref = np.eye(3)[int(np.argmin(np.abs(d)))]
    e1 = np.cross(ref, d)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    a, b = p0 + d * ts[0], p0 + d * ts[-1]
    out.update(prismatico=True, eixo=d.round(9).tolist(), e1=e1.round(9).tolist(), e2=e2.round(9).tolist(),
               comprimento=round(ts[-1] - ts[0], 3), segs=segs, a=a.round(3).tolist(), b=b.round(3).tolist(),
               avisos=["pontas em boca de lobo: comprimento entre os eixos dos tubos vizinhos"])
    out["secao"] = {"forma": forma, "largura": round(2 * raios[0], 3), "altura": round(2 * raios[0], 3),
                    "A": round(pr["A"], 3), "I_e1": round(pr["I33"], 1), "I_e2": round(pr["I22"], 1), "raios": raios}
    if len(raios) == 2:
        out["secao"].update(D=round(2 * raios[0], 3), t=round(raios[0] - raios[1], 3))
    ang = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    meio = (a + b) / 2
    out["corte"] = [(meio + r * (np.cos(t) * e1 + np.sin(t) * e2)).round(3).tolist() for r in raios for t in ang]
    return out


def membros(corpos: dict, progresso=None) -> dict[int, dict]:
    """membro() de cada corpo {corpo: dados}. progresso(k, n): andamento (abrir com barra de progresso, 16/dez)."""
    out, cache = {}, {}
    for k, (i, c) in enumerate(corpos.items()):
        if progresso and k % 25 == 0:
            progresso(k, len(corpos))
        try:
            out[i] = membro(c, cache)
        except (ValueError, ZeroDivisionError, IndexError, KeyError) as e:
            out[i] = {"prismatico": False, "avisos": [f"falha na geometria: {e!r}"]}
    return out

