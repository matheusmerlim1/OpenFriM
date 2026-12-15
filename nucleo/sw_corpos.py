"""Corpos da peça do SOLIDWORKS que NÃO são membros estruturais: chapas e os demais componentes.

A malha das faces (triângulos, mm) de cada corpo é classificada aqui, em Python puro:
- CHAPA: duas faces planas grandes, paralelas e opostas, que somam a maior parte da área do corpo e estão perto uma
  da outra (espessura ≤ 1/4 do lado) → contorno (com furos) da face, espessura e normal. No modelo vira um plano
  na face que encosta nas vigas, um esboço com o contorno e uma Chapa (nucleo.chapas) da espessura lida.
- OUTRO CORPO (olhal, bloco, tubo fechado…): volume e centro (teorema da divergência) → peso no nó mais próximo do
  centro, no padrão DEAD (o SAP2000 também não tem sólido; o peso não se perde).

A leitura pelo COM (corpos_do_doc) só funciona com o SOLIDWORKS; o resto é puro e testado com malhas feitas aqui."""
from __future__ import annotations

import numpy as np

TOL_NORMAL = 1e-3                   # normais iguais (componentes arredondadas)
TOL_PLANO = 0.05                    # mm: mesma face plana


def _normais_areas(tri: np.ndarray):
    c = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    a = 0.5 * np.linalg.norm(c, axis=1)
    n = c / np.maximum(2 * a, 1e-300)[:, None]
    return n, a


def volume_centro(tri: np.ndarray) -> tuple[float, np.ndarray]:
    """Volume (mm³) e centroide de uma malha fechada (triângulos orientados para fora)."""
    v = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])) / 6.0
    V = float(v.sum())
    if abs(V) < 1e-9:
        return 0.0, tri.reshape(-1, 3).mean(axis=0)
    return abs(V), (v[:, None] * tri.sum(axis=1) / 4.0).sum(axis=0) / V


def faces_planas(tri: np.ndarray) -> list[dict]:
    """Grupos de triângulos no mesmo plano com a mesma normal: [{"n", "d" (n·p), "area", "idx"}], maior área primeiro."""
    n, a = _normais_areas(tri)
    ok = a > 1e-9
    grupos: dict = {}
    for k in np.nonzero(ok)[0]:
        nk = np.round(n[k] / TOL_NORMAL) * TOL_NORMAL
        d = float(n[k] @ tri[k, 0])
        chave = (tuple(nk), round(d / TOL_PLANO))
        g = grupos.setdefault(chave, {"n": n[k], "d": d, "area": 0.0, "idx": []})
        g["area"] += float(a[k])
        g["idx"].append(int(k))
    return sorted(grupos.values(), key=lambda g: -g["area"])


def _base(n):
    from .esboco_modelo.planos import eixos_alinhados
    return eixos_alinhados(np.asarray(n, float))


def _lacos(tri: np.ndarray, idx: list[int]) -> list[np.ndarray]:
    """Contornos (laços fechados de pontos 3D) da face: arestas que só um triângulo do grupo usa."""
    chave = {}

    def k(p):
        t = tuple(np.round(p, 3))
        chave.setdefault(t, p)
        return t
    cont: dict = {}
    for i in idx:
        v = [k(tri[i, j]) for j in range(3)]
        for a, b in ((v[0], v[1]), (v[1], v[2]), (v[2], v[0])):
            e = (a, b) if a < b else (b, a)
            cont[e] = cont.get(e, 0) + 1
    viz: dict = {}
    for (a, b), c in cont.items():
        if c == 1:
            viz.setdefault(a, []).append(b)
            viz.setdefault(b, []).append(a)
    lacos, visto = [], set()
    for ini in viz:
        if ini in visto:
            continue
        laco, ant, at = [ini], None, ini
        visto.add(ini)
        while True:
            prox = [x for x in viz[at] if x != ant and (x not in visto or (x == ini and len(laco) > 2))]
            if not prox:
                break
            ant, at = at, prox[0]
            if at == ini:
                break
            laco.append(at)
            visto.add(at)
        if len(laco) >= 3:
            lacos.append(np.array([chave[p] for p in laco]))
    return lacos


def _simplificar(P2: np.ndarray, tol: float = 1e-3) -> np.ndarray:
    """Tira pontos colineares (o SOLIDWORKS divide as arestas retas em vários triângulos)."""
    keep = []
    n = len(P2)
    for i in range(n):
        a, b, c = P2[i - 1], P2[i], P2[(i + 1) % n]
        u, v = b - a, c - b
        if abs(u[0] * v[1] - u[1] * v[0]) > tol * max(np.linalg.norm(u) * np.linalg.norm(v), 1e-12):
            keep.append(i)
    return P2[keep] if len(keep) >= 3 else P2


def _area2(P2):
    return 0.5 * float(np.dot(P2[:, 0], np.roll(P2[:, 1], -1)) - np.dot(P2[:, 1], np.roll(P2[:, 0], -1)))


def classificar(tri, nome: str = "", material: str = "") -> dict:
    """Malha (n, 3, 3) mm de UM corpo → {"tipo": "chapa", "normal", "espessura", "origem" (ponto da face),
    "anel" (n, 3), "furos": [...], ...} ou {"tipo": "corpo", "volume", "centro"} — com "nome" e "material"."""
    tri = np.asarray(tri, float).reshape(-1, 3, 3)
    _, a = _normais_areas(tri)
    total = float(a.sum())
    V, cen = volume_centro(tri)
    base = {"nome": nome, "material": material, "volume": V, "centro": cen}
    gs = faces_planas(tri)
    if not gs or total <= 0:
        return {**base, "tipo": "corpo"}
    g1 = gs[0]
    n1 = np.asarray(g1["n"], float)
    s1 = float(n1 @ tri[g1["idx"][0], 0])
    g2 = next((g for g in gs[1:] if abs(float(g["n"] @ n1)) > 1 - 1e-6
               and abs(float(n1 @ tri[g["idx"][0], 0]) - s1) > TOL_PLANO), None)
    if g2 is None:
        return {**base, "tipo": "corpo"}
    s2 = float(n1 @ tri[g2["idx"][0], 0])
    t = abs(s1 - s2)                               # distância entre as duas faces (vale com qualquer orientação)
    lado = float(np.sqrt(g1["area"]))
    if not (abs(g1["area"] - g2["area"]) <= 0.1 * g1["area"] and g1["area"] + g2["area"] >= 0.6 * total
            and 0 < t <= 0.25 * lado):
        return {**base, "tipo": "corpo"}
    n = n1 if s1 > s2 else -n1                    # normal da face lida, para fora da chapa
    u, v = _base(n)
    lacos = _lacos(tri, g1["idx"])
    if not lacos:
        return {**base, "tipo": "corpo"}
    o = lacos[0][0]
    L2 = [_simplificar(np.c_[(L - o) @ u, (L - o) @ v]) for L in lacos]
    k = int(np.argmax([abs(_area2(p)) for p in L2]))
    para3 = [o + p[:, :1] * u + p[:, 1:] * v for p in L2]
    return {**base, "tipo": "chapa", "normal": n, "espessura": t, "origem": o, "anel": para3[k],
            "furos": [p for i, p in enumerate(para3) if i != k], "area": g1["area"]}


# ---------------------------------------------------------------- no modelo
def _face_da_analise(m, c: dict, tol: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """(ponto, normal para dentro da chapa) da face que encosta nas vigas: a que tem mais pontas de barra no plano
    dela; empate → a de baixo (a outra face fica a espessura para dentro)."""
    n, t, o = np.asarray(c["normal"], float), float(c["espessura"]), np.asarray(c["origem"], float)
    faces = [(o, -n), (o - n * t, n)]              # face lida (normal para fora = n) e a oposta
    J = np.array(list(m.juntas.values()), float) if m.juntas else np.zeros((0, 3))

    def conta(p, nn):
        return int((np.abs((J - p) @ nn) <= tol).sum()) if len(J) else 0
    cs = [conta(p, nn) for p, nn in faces]
    if cs[0] != cs[1]:
        return faces[int(np.argmax(cs))]
    return min(faces, key=lambda f: float(f[0] @ np.array([0, 0, 1.0])))


def aplicar_corpos(m, corpos: list[dict], tol: float = 1.0) -> dict:
    """Chapas → plano + esboço + Chapa; demais corpos → peso no nó mais próximo (DEAD). Devolve
    {"chapas": [nomes], "pesos": [(nome, N, nó)], "avisos": [...]}."""
    from . import chapas as CH
    from . import esboco as S
    from .edicao.links_cargas import carga_nodal
    from .esboco_modelo import esbocos as ES
    from .esboco_modelo.plano_ref import plano_normal
    from .leitor_sw import material_do_sw
    out = {"chapas": [], "pesos": [], "avisos": []}
    e = S.esboco_do_modelo(m)
    for c in corpos:
        mat, props, av = material_do_sw(c.get("material", ""), m.materiais)
        if props is not None:
            m.materiais[mat] = props
        if av and av not in out["avisos"]:
            out["avisos"].append(av)
        if c["tipo"] == "chapa":
            p, nn = _face_da_analise(m, c, tol)
            nomes = {q.nome for q in S.planos_do_modelo(m)}
            nome_pl, k = f"Plano {c['nome'] or 'chapa'}", 2
            while nome_pl in nomes:
                nome_pl, k = f"Plano {c['nome'] or 'chapa'} ({k})", k + 1
            pl = plano_normal(p, nn, nome=nome_pl)
            e["planos"].append(pl)
            from nucleo.linha_tempo import agora
            esb = ES.novo(e, nome_pl, agora(m))
            desloc = p - np.asarray(c["origem"], float)           # contorno lido na outra face: leva para esta
            for L in [c["anel"], *c["furos"]]:
                L = np.asarray(L, float) + desloc if np.linalg.norm(desloc) > 1e-9 else np.asarray(L, float)
                for i in range(len(L)):
                    S.adicionar_linha(m, L[i], L[(i + 1) % len(L)], nome_pl)
            ES.marcar(e, esb, nome_pl)
            ch = CH.nova(e, esb, float(round(c["espessura"], 3)), mat, "cego", t=agora(m))
            CH.reconstruir(m, ch["nome"])
            out["chapas"].append(ch["nome"])
            continue
        if not m.juntas or c.get("volume", 0) <= 0:
            out["avisos"].append(f"{c.get('nome') or 'corpo'}: não é chapa e não há nó para pôr o peso — ignorado")
            continue
        gama = float(m.materiais.get(mat, {}).get("gama", 0.0))
        P = gama * float(c["volume"])
        js = list(m.juntas)
        jn = js[int(np.argmin([np.linalg.norm(m.juntas[j] - np.asarray(c["centro"], float)) for j in js]))]
        if "DEAD" in m.padroes and P > 0:
            carga_nodal(m, "DEAD", jn, [0, 0, -P, 0, 0, 0])
            out["pesos"].append((c.get("nome", ""), P, jn))
    return out


# ---------------------------------------------------------------- COM (só com o SOLIDWORKS)
def corpos_do_doc(doc, log=lambda t: None, dos_membros: set | None = None) -> list[dict]:
    """Corpos sólidos visíveis que não são de membro estrutural, já classificados. dos_membros = nomes dos corpos
    dos membros (lidos junto com a malha deles); sem ele, procura face a face (lento: ~40 s numa peça grande)."""
    from .sw_com import _material, prop
    f = None if dos_membros is not None else prop(doc, "FirstFeature")
    dos_membros = set(dos_membros or ())
    while f is not None:
        if prop(f, "GetTypeName2") == "WeldMemberFeat":
            for fc in prop(f, "GetFaces") or ():
                try:
                    dos_membros.add(str(prop(prop(fc, "GetBody"), "Name")))
                except Exception:  # noqa: BLE001
                    pass
        f = prop(f, "GetNextFeature")
    out = []
    for b in prop(doc, "GetBodies2", 0, True) or ():                    # 0 = swSolidBody, só visíveis
        nome = str(prop(b, "Name"))
        if nome in dos_membros:
            continue
        ts = [np.asarray(t, float).reshape(-1, 3, 3) * 1000 for fc in prop(b, "GetFaces") or ()
              for t in [prop(fc, "GetTessTriangles", True)] if t]
        if not ts:
            continue
        try:
            mat = _material(b)
        except Exception:  # noqa: BLE001
            mat = ""
        c = classificar(np.vstack(ts), nome, mat)
        log(f"{nome}: " + (f"chapa {c['espessura']:.1f} mm" if c["tipo"] == "chapa" else
                           f"corpo {c['volume'] / 1e6:.2f} dm³ (peso no nó mais próximo)"))
        out.append({k: (v.tolist() if isinstance(v, np.ndarray) else
                        [x.tolist() for x in v] if k == "furos" else v) for k, v in c.items()})
    return out
