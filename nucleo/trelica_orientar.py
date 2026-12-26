"""Orientação, ponto de inserção e excentricidade dos perfis abertos da Treliça/Torre, por função (17/dez).

Com tubo nada muda (giro não faz diferença). Para os perfis abertos o programa acha sozinho a posição de cada barra
pela geometria da própria feature e depois soma o giro escolhido no painel (0/90/180/270°, ou outro valor):
- banzo em U: abas para DENTRO da seção (para o outro banzo na treliça plana) — o jeito comum da treliça de chapa
  dobrada, com montantes e diagonais soldados entre as abas; 180° = abas para fora;
- banzo em cantoneira: vértice (talão) para FORA do canto, uma aba ao longo de cada face da seção (treliça de 4
  cantoneiras nos cantos); na treliça plana, uma aba para o outro banzo e a outra para fora do plano;
- banzo em 2L: abas verticais para dentro, afastamento no plano da face;
- montante/diagonal/planta em cantoneira: uma aba encostada na face (lado de fora), a outra para dentro; em U: alma
  na face, abas para dentro; em 2L: o afastamento no plano da face.
- 2 cantoneiras soldadas em U (2LU, nucleo.trelica_perfis): a seção é um U (Shape "Channel", alma 2b) — orientação,
  dorso no nó e excentricidade iguais às do U, sem regra própria (a alma de 2 abas encosta na face).
Perfis I/W, caixão e chata: só o giro digitado (como antes, 0 = eixos do SAP2000).

Inserção "vertice": o nó fica no vértice da cantoneira / dorso do U / costas da 2L (b × h da treliça = medidas
externas) — pontos cardinais 1, 6 e 2 (convenção de nucleo.perfil_3d e da análise, nucleo.sap.geometria).
Excentricidade e (mm): o eixo da barra sai do nó e (para fora da face; banzo: para fora da seção) — joint offset do
SAP2000 ("jt_off"), que a análise liga ao nó por trecho rígido."""
from __future__ import annotations

import math

import numpy as np

from nucleo.trelica_perfis import COM_VERTICE, REDONDAS

PAPEIS = ("banzo", "montante", "diagonal", "planta")
GIROS = {0.0: "Automática", 90.0: "Girada 90°", 180.0: "Virada (180°)", 270.0: "Girada 270°"}
INSERCAO = {"eixo": "Eixo do perfil no nó (centroide)", "vertice": "Vértice / dorso no nó (b × h = medidas externas)",
            "canto3": "U: canto do dorso no nó (alma para um lado do plano)",
            "canto9": "U: canto do dorso no nó (alma para o outro lado do plano)",
            "cantoA": "U: canto do dorso — banzo de cima para um lado, o de baixo para o outro",
            "cantoB": "U: canto do dorso — banzo de cima para o outro lado, o de baixo para um"}
CARDINAL = {"Angle": 1, "Channel": 6, "Double Angle": 8}   # 2L: dorso das abas horizontais, em cima (+2; SAP2000)
# 22/dez: U com o nó num canto do dorso (como a linha do esboço no SOLIDWORKS — a alma toda de um lado do plano da
# treliça); pontos cardinais 3 e 9 do SAP2000 (os dois cantos das costas da alma). Na treliça plana o lado é físico:
# canto3 = alma para o lado + da normal do plano em TODAS as barras (banzo de cima e de baixo, virados 180° um em
# relação ao outro, pedem cardinais trocados — calcular escolhe barra a barra)
CANTOS = {"canto3": 3, "canto9": 9, "cantoA": 3, "cantoB": 9}
_LADO = {"canto3": 1.0, "canto9": -1.0, "cantoA": 1.0, "cantoB": -1.0}     # lado da alma (+/− normal do plano)


def cardinal(ins: str, sh: str) -> int:
    """Ponto cardinal da barra pela inserção escolhida e a forma do perfil (10 = centroide)."""
    if ins == "vertice" and sh in COM_VERTICE:
        return CARDINAL.get(sh, 10)
    if ins in CANTOS and sh == "Channel":
        return CANTOS[ins]
    return 10
# l2_/l3_ (22/dez): deslocamento do eixo da barra a partir do nó nos eixos LOCAIS 2 e 3 da barra (mm) — o mesmo em
# todas as barras da função mesmo quando o banzo de cima e o de baixo estão virados (ex.: U + L com o nó fora do
# centroide, vindo de outro programa); soma-se à excentricidade e (para fora da face)
PADRAO = {**{f"g_{p}": 0.0 for p in PAPEIS}, **{f"e_{p}": 0.0 for p in PAPEIS}, **{f"i_{p}": "eixo" for p in PAPEIS},
          **{f"{k}_{p}": 0.0 for k in ("l2", "l3") for p in PAPEIS}}
NUM = tuple(f"{k}_{p}" for k in ("g", "e", "l2", "l3") for p in PAPEIS)
TXT = tuple(f"i_{p}" for p in PAPEIS)


def _un(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else None


def _perp(v, *eixos):
    for e in eixos:
        v = v - float(v @ e) * e
    return v


def _angulo(xi, xj, e3=None, e2=None) -> float:
    """Ângulo da barra (graus, SAP2000) que leva o eixo local 3 para e3 (ou o 2 para e2)."""
    from nucleo.perfil_3d import eixos_barra
    _, a2, a3 = eixos_barra(xi, xj, 0.0)
    if e3 is not None:
        return math.degrees(math.atan2(-float(e3 @ a2), float(e3 @ a3))) % 360.0
    return math.degrees(math.atan2(float(e2 @ a3), float(e2 @ a2))) % 360.0


class _Geo:
    """Geometria da feature: eixo u, centro C dos banzos, normal do plano (treliça plana) e banzos paralelos."""

    def __init__(self, X: dict, banzos: list):
        dirs = [X[f][1] - X[f][0] for f in banzos] or [X[f][1] - X[f][0] for f in X]
        d0 = _un(max(dirs, key=lambda d: float(d @ d)))
        # eixo: só os trechos ~paralelos ao banzo mais longo — os da ponta fechada (do banzo ao pino no eixo) entravam
        # na soma e entortavam u na treliça de 3 banzos inclinada: o giro do banzo mudava de trecho a trecho (18/dez)
        dirs = [d for d in dirs if abs(float(_un(d) @ d0)) > 0.95] if d0 is not None else dirs
        self.u = _un(sum(d if d @ d0 >= 0 else -d for d in dirs))
        pts = np.array([p for f in (banzos or X) for p in X[f]], float)
        self.C = pts.mean(axis=0)
        todos = np.array([p for f in X for p in X[f]], float)
        _, s, vt = np.linalg.svd(todos - todos.mean(axis=0))
        self.N = None
        if len(s) == 3 and s[2] < 1e-6 * max(s[0], 1.0):            # tudo num plano: treliça plana
            n = vt[2]
            self.N = n if n[int(np.argmax(np.abs(n)))] > 0 else -n
        self.banzos = [(f, X[f][0], X[f][1]) for f in banzos]
        self._U = None                                               # direções dos banzos (vizinhos)

    def vizinhos(self, f, xi, xj):
        """(d1, d2): direções (unitárias, ⟂ à barra) para os banzos vizinhos mais perto — as duas faces do canto.
        (18/dez, tempo: direções dos banzos calculadas uma vez; o teste de paralelo em lote só decide longe do
        limite 0,98 — perto dele, a conta de antes.)"""
        x1 = _un(xj - xi)
        M = (xi + xj) / 2
        if self._U is None:
            self._U = np.array([_un(b - a) for _, a, b in self.banzos], float).reshape(-1, 3)
        c = np.abs(self._U @ x1)
        cand = []
        for k, (g, a, b) in enumerate(self.banzos):
            if g == f or c[k] < 0.98 - 1e-9 or (c[k] < 0.98 + 1e-9 and abs(float(self._U[k] @ x1)) < 0.98):
                continue
            for q in (a, b):
                v = _perp(q - M, x1)
                dist = float(np.linalg.norm(v))
                if dist > 1.0:
                    cand.append((dist, v / dist))
        cand.sort(key=lambda c: c[0])
        if not cand:
            return None, None
        d1 = cand[0][1]
        d2 = next((v for _, v in cand if abs(float(v @ d1)) < 0.9), None)
        if d2 is None and self.N is not None:
            d2 = self.N
        return d1, d2

    def dentro(self, xi, xj):
        x1 = _un(xj - xi)
        return _un(_perp(self.C - (xi + xj) / 2, self.u, x1) if abs(float(self.u @ x1)) < 0.999 else
                   _perp(self.C - (xi + xj) / 2, x1))

    def fora_da_face(self, xi, xj, papel):
        """Normal da face onde a barra (montante/diagonal/planta) está, para fora da seção."""
        if self.N is not None:
            return self.N
        x1 = _un(xj - xi)
        if papel == "planta" or abs(float(x1 @ self.u)) > 0.999:
            return self.u
        n = _un(np.cross(x1, self.u))
        w = _perp((xi + xj) / 2 - self.C, self.u)
        return -n if n is not None and float(n @ w) < 0 else n


def _na_face(geo: _Geo, sh: str, xi, xj, N) -> float:
    """Ângulo da barra encostada numa face de normal N (para fora): U com a alma na face e as abas para dentro;
    cantoneira com uma aba na face e a outra para dentro; 2L com o afastamento no plano da face. A cantoneira não é
    simétrica: com e3 = N, a aba da face iria para +2 local, que inverte com o sentido i→j da barra — dois trechos
    colineares desenhados em sentidos opostos saíam espelhados (18/dez). A aba da face vai sempre para p (sentido
    fixo da feature) e, na barra invertida, o par de abas é o mesmo com os eixos trocados (e3 = −p)."""
    if sh != "Angle":
        return _angulo(xi, xj, e3=-N if sh in ("Channel", "Double Angle") else N)
    x1 = _un(xj - xi)
    p = _un(np.cross(x1, N))                                       # ⟂ à barra, no plano da face
    if p is None:
        return _angulo(xi, xj, e3=N)
    refs = [geo.u, geo.N, geo.C - (xi + xj) / 2, np.array([0.0, 0, 1]), np.array([1.0, 0, 0]), np.array([0, 1.0, 0])]
    d = next((float(p @ r) for r in refs if r is not None and abs(float(p @ r)) > 1e-3), 1.0)
    p = p if d > 0 else -p                                         # sentido que não depende de i→j
    if float(x1 @ np.cross(p, N)) >= 0:
        return _angulo(xi, xj, e3=N)
    return _angulo(xi, xj, e3=-p)


def automatico(geo: _Geo, f, papel: str, sh: str, xi, xj, angulo: bool = True) -> tuple[float, np.ndarray | None]:
    """(ângulo automático, direção "para fora" da excentricidade) da barra. angulo=False: só a direção (ângulo 0)."""
    banzo = papel == "banzo"
    if banzo:
        n = geo.dentro(xi, xj)
        fora = -n if n is not None else None
        x1 = _un(xj - xi)
        if angulo and sh in ("Channel", "Angle", "Double Angle") and abs(float(geo.u @ x1)) < 0.5:
            # ponta fechada: o banzo desce até o pino no eixo, na seção da ponta — é a face da ponta (normal para
            # fora da treliça, ao longo do eixo); antes saía 0° em cada trecho, e os dois trechos colineares de
            # sentidos opostos (acima e abaixo do pino) ficavam girados um em relação ao outro (18/dez)
            N = _un(_perp((xi + xj) / 2 - geo.C, x1))
            if N is not None:
                return _na_face(geo, sh, xi, xj, N), fora
        if n is None or not angulo or sh not in ("Channel", "Angle", "Double Angle"):
            return 0.0, fora
        if sh == "Channel":
            return _angulo(xi, xj, e3=n), fora
        if sh == "Double Angle":                     # abas horizontais (+2) para fora da treliça
            return _angulo(xi, xj, e2=-n), fora
        d1, d2 = geo.vizinhos(f, xi, xj)
        if d1 is None:
            return 0.0, fora
        x1 = _un(xj - xi)
        e2 = d1 if d2 is None or float(np.cross(x1, d1) @ d2) < 0 else d2
        return _angulo(xi, xj, e2=e2), fora
    N = geo.fora_da_face(xi, xj, papel)
    if N is None or sh not in ("Channel", "Angle", "Double Angle"):
        return 0.0, N
    return _na_face(geo, sh, xi, xj, N), N


def sentido(geo: _Geo, xi, xj, papel: str) -> float:
    """+1 / −1 no giro do painel. Diagonal (22/dez): o giro é somado em torno do eixo da diagonal orientado para
    CIMA (e3 da seção da feature) — as diagonais "/" e "\\" ficam com as abas para o mesmo lado, como as peças
    cortadas iguais no SOLIDWORKS (antes, com 90°/270°, metade ficava virada). Banzo, montante e planta: +1 (como
    antes, features já gravadas não mudam)."""
    if papel != "diagonal" or geo.u is None:
        return 1.0
    x1 = _un(np.asarray(xj, float) - np.asarray(xi, float))
    if x1 is None:
        return 1.0
    from nucleo.trelica_geo import base_local
    c = float(x1 @ base_local(geo.u)[2])
    return -1.0 if c < -1e-6 else 1.0


def _canto(geo: _Geo, ins: str, papel: str, xi, xj, ang: float) -> int:
    """Cardinal 3 ou 9 que põe a alma do U no lado pedido do plano (treliça plana). cantoA/B: o banzo de baixo
    (abaixo do centro, no e3 da seção) fica do lado oposto ao de cima — banzos defasados, como sai do SOLIDWORKS quando
    as linhas de cima e de baixo foram desenhadas em sentidos contrários."""
    from nucleo.perfil_3d import eixos_barra
    from nucleo.trelica_geo import base_local
    lado = _LADO[ins]
    if ins in ("cantoA", "cantoB") and papel == "banzo":
        meio = (np.asarray(xi, float) + np.asarray(xj, float)) / 2
        if float((meio - geo.C) @ base_local(geo.u)[2]) < 0:
            lado = -lado
    mais = float(eixos_barra(xi, xj, ang)[1] @ geo.N) >= 0          # cardinal 3: alma para +e2
    return 3 if mais == (lado > 0) else 9


def local(t: dict, p: str, xi, xj, ang: float):
    """Deslocamento global vindo de l2_/l3_ (eixos locais da barra com o ângulo final); None se zero."""
    l2, l3 = float(t.get(f"l2_{p}", 0) or 0), float(t.get(f"l3_{p}", 0) or 0)
    if not (l2 or l3):
        return None
    from nucleo.perfil_3d import eixos_barra
    _, e2, e3 = eixos_barra(xi, xj, ang)
    return l2 * e2 + l3 * e3


def calcular(t: dict, itens: list, formas: dict, angulos=None) -> dict:
    """itens = [(chave, xi, xj, papel)], formas = {chave: Shape} → {chave: (ângulo ou None, cardinal ou None,
    deslocamento global ou None)} — None = não mexe (perfil redondo / sem excentricidade). angulos: só essas chaves
    precisam do ângulo (as outras: só a direção da excentricidade — o banzo dispensa a busca dos vizinhos)."""
    X = {k: (np.asarray(a, float), np.asarray(b, float)) for k, a, b, _ in itens}
    papel_de = {k: p for k, _, _, p in itens}
    geo = _Geo(X, [k for k in X if papel_de[k] == "banzo"])
    out = {}
    for k, (xi, xj) in X.items():
        p, sh = papel_de[k], formas.get(k, "")
        ang, fora = automatico(geo, k, p, sh, xi, xj, angulos is None or k in angulos)
        e = float(t.get(f"e_{p}", 0) or 0)
        off = e * fora if e and fora is not None else None
        g = float(t.get(f"g_{p}", 0) or 0) * sentido(geo, xi, xj, p)
        ang_f = None if sh in REDONDAS else round((ang + g) % 360.0, 6)
        loc = local(t, p, xi, xj, ang_f or 0.0)
        if loc is not None:
            off = loc if off is None else off + loc
        if sh in REDONDAS:
            out[k] = (None, None, off)
        else:
            ins = str(t.get(f"i_{p}", "eixo"))
            card = cardinal(ins, sh)
            if ins in CANTOS and sh == "Channel" and geo.N is not None:
                card = _canto(geo, ins, p, xi, xj, ang_f)
            out[k] = (ang_f, card, off)
    return out


def aplicar(m, t: dict, papel_de: dict) -> None:
    """Ângulo, ponto de inserção e excentricidade das barras {barra: papel} da feature (só perfis não redondos
    ganham ângulo/inserção; excentricidade vale para todos)."""
    fs = [f for f in papel_de if f in m.barras]
    from nucleo.trelica_perfis import forma_orient
    sh = {f: forma_orient(m.secoes.get(m.barras[f]["secao"], {})) for f in fs}
    usa_e = any(float(t.get(f"{k}_{p}", 0) or 0) for k in ("e", "l2", "l3") for p in PAPEIS)
    if not fs or (all(sh[f] in REDONDAS for f in fs) and not usa_e):
        return
    J = m.juntas
    res = calcular(t, [(f, J[m.barras[f]["i"]], J[m.barras[f]["j"]], papel_de[f]) for f in fs], sh)
    for f, (ang, card, off) in res.items():
        b = m.barras[f]
        if ang is not None:
            b["ang"], b["cardinal"] = ang, card
        if off is not None:
            v = [float(x) for x in off]
            b["jt_off"] = {"sis": "GLOBAL", "i": v, "j": list(v)}
        else:
            b.pop("jt_off", None)


def previa(m, t: dict, segs: list) -> list:
    """[(anéis 3D na ponta i, vetor do eixo)] dos perfis como vão ficar (prévia do painel, sem mexer no modelo);
    vazio se todos os perfis são redondos e sem excentricidade (a prévia em linhas basta)."""
    from nucleo.perfil_3d import aneis_3d
    from nucleo.trelica_perfis import canonico, secao_dict
    mat = t.get("material") or None
    secs = {}
    for p in {p for _, _, p in segs}:
        try:
            nm = t.get(f"p_{p}", "")
            secs[p] = secao_dict(m, nm if m is not None and nm in m.secoes else canonico(nm), mat)
        except (ValueError, KeyError):
            return []
    from nucleo.trelica_perfis import forma_orient
    formas = {k: forma_orient(secs[p]) for k, (_, _, p) in enumerate(segs)}
    usa_e = any(float(t.get(f"{k}_{p}", 0) or 0) for k in ("e", "l2", "l3") for p in PAPEIS)
    if all(f in REDONDAS for f in formas.values()) and not usa_e:
        return []
    res = calcular(t, [(k, a, b, p) for k, (a, b, p) in enumerate(segs)], formas)
    out = []
    for k, (a, b, p) in enumerate(segs):
        ang, card, off = res[k]
        o = np.zeros(3) if off is None else off
        xi, xj = np.asarray(a, float) + o, np.asarray(b, float) + o
        if np.linalg.norm(xj - xi) > 1e-6:
            out.append((aneis_3d(xi, xj, secs[p], card or 10, ang or 0.0), xj - xi))
    return out
