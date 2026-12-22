"""Geometria do içamento para o painel com o modelo à vista (pedido de 18/dez): lingas do gancho a cada olhal com
ângulo (com a horizontal e com a vertical) e comprimento, altura do gancho ↔ ângulo mínimo ↔ comprimento da linga
mais longa (os três ligados), avisos, o esboço 3D "Içamento" e os parâmetros do painel gravados no modelo.

O gancho fica sempre na vertical do CG (como em nucleo/icamento.montar), a uma altura h acima do olhal mais alto.
Unidades: mm e graus. Nada aqui roda análise — o peso e o CG vêm de nucleo/icamento.peso_e_cg."""
from __future__ import annotations

import math

import numpy as np

ESBOCO = "Içamento"                     # nome do esboço 3D com as lingas e o gancho
H_MIN = 100.0                           # mm: altura mínima do gancho acima do olhal mais alto (como em montar)
MODOS = ("angulo", "altura", "comprimento")
PREFIXO = "Icp"                         # chaves dos parâmetros do painel em m.verificacao (o .$2k as grava)


def _pts(P) -> np.ndarray:
    return np.asarray(list(P.values()) if isinstance(P, dict) else P, float).reshape(-1, 3)


def _raios(P, cg) -> tuple[np.ndarray, np.ndarray, float]:
    """(distância em planta de cada olhal ao CG, z de cada olhal, z do olhal mais alto)."""
    A = _pts(P)
    r = np.hypot(A[:, 0] - cg[0], A[:, 1] - cg[1])
    return r, A[:, 2], float(A[:, 2].max())


def altura_por_angulo(P, cg, angulo: float) -> float:
    """h (mm) acima do olhal mais alto para a linga mais aberta ficar a `angulo` graus da horizontal."""
    r, z, zmax = _raios(P, cg)
    t = math.tan(math.radians(angulo))
    return max(float((r * t - (zmax - z)).max()), H_MIN)


def angulo_por_altura(P, cg, h: float) -> float:
    """Menor ângulo (graus, com a horizontal) entre as lingas com o gancho h acima do olhal mais alto."""
    r, z, zmax = _raios(P, cg)
    return float(np.degrees(np.arctan2(zmax + h - z, r)).min())


def comprimento_por_altura(P, cg, h: float) -> float:
    """Comprimento (mm) da linga mais longa com o gancho h acima do olhal mais alto."""
    r, z, zmax = _raios(P, cg)
    return float(np.hypot(r, zmax + h - z).max())


def altura_por_comprimento(P, cg, comprimento: float) -> float:
    """h (mm) para a linga mais longa ter `comprimento`. ValueError se não alcança (gancho abaixo de H_MIN)."""
    r, z, zmax = _raios(P, cg)
    L = float(comprimento)
    if L <= float(r.max()):
        raise ValueError(f"linga de {L:.0f} mm não alcança o olhal mais afastado do CG ({r.max():.0f} mm em planta)")
    h = float((np.sqrt(L * L - r * r) - (zmax - z)).min())
    if h < H_MIN - 1e-6:
        raise ValueError(f"linga de {L:.0f} mm deixa o gancho baixo demais (mín. {H_MIN:.0f} mm acima do olhal "
                         "mais alto)")
    return h


def ligar(P, cg, modo: str, valor: float) -> dict:
    """Altura, ângulo mínimo e comprimento coerentes a partir do campo que o usuário mexeu (modo em MODOS).
    valor: graus (angulo) ou mm (altura, comprimento). {"altura", "angulo", "comprimento"}."""
    if modo == "angulo":
        h = altura_por_angulo(P, cg, valor)
    elif modo == "comprimento":
        h = altura_por_comprimento(P, cg, valor)
    elif modo == "altura":
        if valor < H_MIN - 1e-6:
            raise ValueError(f"o gancho tem de ficar ao menos {H_MIN:.0f} mm acima do olhal mais alto")
        h = float(valor)
    else:
        raise ValueError(modo)
    return {"altura": h, "angulo": angulo_por_altura(P, cg, h), "comprimento": comprimento_por_altura(P, cg, h)}


def gancho(P, cg, h: float) -> np.ndarray:
    return np.array([float(cg[0]), float(cg[1]), _raios(P, cg)[2] + float(h)])


def lingas(P: dict, g) -> list[dict]:
    """Uma linga por olhal {"olhal", "a" (gancho), "b" (olhal), "L", "ang_h", "ang_v"} (graus com a horizontal e
    com a vertical)."""
    g = np.asarray(g, float)
    out = []
    for j, p in P.items():
        p = np.asarray(p, float)
        v = g - p
        horiz = math.hypot(v[0], v[1])
        ah = math.degrees(math.atan2(v[2], horiz))
        out.append({"olhal": j, "a": g, "b": p, "L": float(np.linalg.norm(v)), "ang_h": ah, "ang_v": 90.0 - ah})
    return out


def desvio_alinhados(P, cg) -> float | None:
    """Olhais todos numa reta: distância (mm) do CG em planta a ela; None se não estão alinhados."""
    A = _pts(P)
    d = A - A[0]
    tam = max(float(np.abs(d).max()), 1.0)
    if len(A) < 2 or np.linalg.matrix_rank(d, tol=1e-6 * tam) > 1:
        return None
    a, b = A[0, :2], A[int(np.argmax(np.linalg.norm(d, axis=1))), :2]
    L = float(np.linalg.norm(b - a))
    (ux, uy), (vx, vy) = b - a, np.asarray(cg, float) - a
    return abs(float(ux * vy - uy * vx)) / L if L > 1e-9 else float(np.linalg.norm(np.asarray(cg) - a))


def avisos(P, cg, ls: list[dict], ang_min: float, norma: str = "", g_atual=None) -> list[str]:
    """Avisos da prévia: linga abaixo do ângulo mínimo, faixa da DNV, olhais alinhados com o CG fora da reta e
    gancho (do esboço gravado) fora da vertical do CG."""
    out = []
    baixas = [x for x in ls if x["ang_h"] < ang_min - 0.05]
    if baixas:
        out.append(f"abaixo do mínimo de {ang_min:g}° com a horizontal: "
                   + ", ".join(f"olhal {x['olhal']} ({x['ang_h']:.1f}°)" for x in baixas))
    if norma.startswith("DNV") and any(not 45 <= x["ang_h"] <= 80 for x in ls):
        out.append("DNV-ST-N001 16.2.6.2: linga fora de 45°–80° com a horizontal")
    e = desvio_alinhados(P, cg)
    if e is not None and e > max(10.0, 0.005 * max(x["L"] for x in ls)):
        out.append(f"olhais alinhados e o CG a {e:.0f} mm da linha deles: a peça gira — ponha um olhal fora dela")
    if g_atual is not None and math.hypot(g_atual[0] - cg[0], g_atual[1] - cg[1]) > 10.0:
        d = math.hypot(g_atual[0] - cg[0], g_atual[1] - cg[1])
        out.append(f"gancho do esboço gravado a {d:.0f} mm da vertical do CG — confirme (✓) para refazer")
    return out


# ---- esboço 3D "Içamento" ------------------------------------------------------------------------------------
def gravar_esboco(m, ls: list[dict], cg) -> str:
    """Troca o esboço 3D "Içamento" do modelo: uma linha por linga (gancho → olhal), o ponto do gancho e o prumo
    (construção) do gancho até o nível do olhal mais baixo, na vertical do CG. Devolve o nome do esboço."""
    from nucleo.esboco import ESBOCO_3D, esboco_do_modelo, nova_linha
    from nucleo.esboco_modelo import esbocos as ES
    from nucleo.esboco_rel import novo_id
    from nucleo.linha_tempo import agora
    e = esboco_do_modelo(m)
    t = next((s.get("t") for s in ES.lista(e) if s["nome"] == ESBOCO), None)
    ES.remover(e, ESBOCO)
    ES.lista(e).append({"nome": ESBOCO, "plano": ESBOCO_3D, "t": t or agora(m)})
    if not ls:
        return ESBOCO
    g = np.asarray(ls[0]["a"], float)
    for x in ls:
        nova_linha(e, g, x["b"], ESBOCO_3D)["esboco"] = ESBOCO
    zmin = min(float(x["b"][2]) for x in ls)
    nova_linha(e, g, [float(cg[0]), float(cg[1]), zmin], ESBOCO_3D, construcao=True)["esboco"] = ESBOCO
    e["pontos"].append({"id": novo_id(e), "plano": ESBOCO_3D, "p": g.copy(), "esboco": ESBOCO})
    return ESBOCO


def gancho_do_esboco(m) -> np.ndarray | None:
    """Ponto do gancho gravado no esboço "Içamento" (None se não houver)."""
    e = getattr(m, "esboco", None) or {}
    return next((np.asarray(o["p"], float) for o in e.get("pontos", []) if o.get("esboco") == ESBOCO), None)


# ---- parâmetros do painel no modelo (m.verificacao, gravados no .$2k) ----------------------------------------
def gravar_parametros(m, prm: dict, modo: str, angulo_min: float, olhais_nomes: list[str], peso: float = 0.0) -> None:
    """Parâmetros do painel (e o peso W em N, com a contingência) em m.verificacao — reabrir o painel os relê."""
    v = m.verificacao
    v[f"{PREFIXO}Peso"] = f"{peso:.6g}"
    v.update({f"{PREFIXO}Olhais": ";".join(olhais_nomes), f"{PREFIXO}Padroes": ";".join(prm["padroes"]),
              f"{PREFIXO}Norma": prm["norma"], f"{PREFIXO}Local": prm["local"], f"{PREFIXO}Skl": f"{prm['skl']:.4g}",
              f"{PREFIXO}Cont": f"{prm['contingencia']:.4g}", f"{PREFIXO}Altura": f"{prm['altura']:.6g}",
              f"{PREFIXO}Modo": modo, f"{PREFIXO}AngMin": f"{angulo_min:.4g}",
              f"{PREFIXO}Diam": f"{prm['diametro']:.4g}", f"{PREFIXO}Lat": f"{prm['lateral']:.4g}",
              f"{PREFIXO}Manual": ";".join(f"{x:.4g}" for x in prm["manual"])})
    lg = prm.get("linga")                     # elemento linga (22/dez): tipo;WLL;MBL;EA;peso (o Ø fica em Diam)
    if lg:
        v[f"{PREFIXO}Linga"] = (f"{lg.get('tipo', 'cabo')};{lg.get('wll', 0):.6g};{lg.get('mbl', 0):.6g};"
                                f"{lg.get('EA', 0):.8g};{lg.get('peso', 0):.6g}")


def ler_parametros(m) -> dict | None:
    """Parâmetros gravados por gravar_parametros (olhais como nós; None se não houver ou não baterem com o
    modelo)."""
    v = getattr(m, "verificacao", {}) or {}
    if not v.get(f"{PREFIXO}Olhais"):
        return None

    def txt(k):
        x = v.get(PREFIXO + k, "")
        return str(int(x)) if isinstance(x, float) and x.is_integer() else str(x)
    nomes = {m.nome_junta(j): j for j in m.juntas}
    try:
        return {"olhais": [nomes[x] for x in txt("Olhais").split(";") if x],
                "padroes": [p for p in txt("Padroes").split(";") if p in m.padroes],
                "norma": txt("Norma"), "local": txt("Local"), "skl": float(txt("Skl") or 1),
                "contingencia": float(txt("Cont") or 1), "altura": float(txt("Altura") or 0),
                "modo": txt("Modo") if txt("Modo") in MODOS else "angulo", "angulo_min": float(txt("AngMin") or 60),
                "diametro": float(txt("Diam") or 40), "lateral": float(txt("Lat") or 0.05),
                "manual": tuple(float(x) for x in txt("Manual").split(";")) if txt("Manual") else (2.0, 1.35, 2.0),
                "linga": _linga(txt("Linga"), float(txt("Diam") or 40))}
    except (KeyError, ValueError):
        return None


def _linga(txt: str, d: float) -> dict:
    """Dados da linga gravados (tipo;WLL;MBL;EA;peso); arquivo antigo: cabo de aço do diâmetro; sem o peso (antes
    de 22/dez), sem a chave "peso" — o painel mostra o típico."""
    p = (txt.split(";") + [""] * 5)[:5] if txt else ["cabo", "", "", "", ""]
    out = {"tipo": p[0] or "cabo", "d": d, "wll": float(p[1] or 0), "mbl": float(p[2] or 0), "EA": float(p[3] or 0)}
    if p[4]:
        out["peso"] = float(p[4])
    return out


def do_esboco(m) -> dict | None:
    """Lingas do esboço "Içamento" gravado (para as figuras da memória): {"lingas", "cg", "W", "angulo_min"};
    o olhal de cada linga é o nó na ponta dela. None se não houver esboço."""
    g = gancho_do_esboco(m)
    if g is None:
        return None
    e = m.esboco
    nos = list(m.juntas.items())
    P = {}
    for ln in e.get("linhas", []):
        if ln.get("esboco") != ESBOCO or ln.get("construcao"):
            continue
        b = ln["b"] if np.linalg.norm(ln["a"] - g) < np.linalg.norm(ln["b"] - g) else ln["a"]
        j = min(nos, key=lambda kv: float(np.linalg.norm(np.asarray(kv[1], float) - b)))[0] if nos else None
        P[m.nome_junta(j) if j is not None else f"{len(P) + 1}"] = np.asarray(b, float)
    v = getattr(m, "verificacao", {}) or {}
    try:
        W, amin = float(v.get(f"{PREFIXO}Peso", 0) or 0), float(v.get(f"{PREFIXO}AngMin", 45) or 45)
    except ValueError:
        W, amin = 0.0, 45.0
    return {"lingas": lingas(P, g), "cg": g[:2].copy(), "W": W, "angulo_min": amin}


def tabela(m) -> tuple | None:
    """Tabela das lingas do esboço "Içamento" (memória): olhal, ângulos e comprimento."""
    d = do_esboco(m)
    if not d:
        return None
    lin = [[x["olhal"], round(x["ang_h"], 1), round(x["ang_v"], 1), round(x["L"] / 1e3, 3)] for x in d["lingas"]]
    return ("Içamento — lingas do esboço", ["Olhal (nó)", "Ângulo c/ horizontal (°)", "Ângulo c/ vertical (°)",
                                             "Comprimento (m)"], lin)
