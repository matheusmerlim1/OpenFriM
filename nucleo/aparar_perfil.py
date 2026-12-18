"""Aparar/Estender de PERFIL como feature (Trim/Extend dos Weldments do SOLIDWORKS, pedido de 18/dez): corta ou alonga
os "corpos a aparar" (barras com perfil) até um limite — uma face/plano (face de um perfil, plano de referência ou
face de chapa) ou outros corpos (perfis) — com os 4 tipos de canto do SOLIDWORKS:

- "fim"        Aparar no limite (End Trim): cada corpo termina na face do limite que está virada para ele.
- "esquadria"  Meia-esquadria (End Miter): um corpo e um limite cortados no plano bissetor.
- "topo1"      Topo 1 (End Butt 1): o LIMITE passa; o corpo para encostado na face dele.
- "topo2"      Topo 2 (End Butt 2): o CORPO passa; o limite para encostado na face dele.

Guardado no esboço do modelo (e["aparos"], uma feature por item, editável: reabrir, mudar o limite, Recarregar, Ctrl+Z,
.$2k na tabela TABELA). Os corpos e limites guardam a barra e o eixo ORIGINAL (antes de aparar): assim a feature
reencontra a barra quando o andaime/treliça é regenerado (barras novas, números novos) e volta a ponta ao lugar ao ser
editada ou excluída.

Modelo de análise (decisão de 18/dez): o EIXO ANALÍTICO da barra vai até o NÓ DE ENCONTRO — com limite de corpos (ou
face de um perfil) a ponta vai até o eixo do perfil-limite e as duas ficam ligadas num nó comum (o limite é partido
ali, como no SAP2000: barras se encontram nos eixos); com plano de referência ou face de chapa, a ponta vai até o
ponto onde o eixo fura o plano (nó novo, sem ligação). O SÓLIDO 3D (vista, solda, gravação no SOLIDWORKS) é cortado
no corte real: a face do limite, o plano bissetor ou o plano escolhido (cantos.planos_de_corte junta os dois).
"Permitir extensão" desligado: corpo que não chega ao limite fica como está (só apara o que passa)."""
from __future__ import annotations

import numpy as np

TIPOS = {"fim": "Aparar no limite (End Trim)", "esquadria": "Meia-esquadria (End Miter)",
         "topo1": "Topo 1 — o limite passa (End Butt 1)", "topo2": "Topo 2 — o corpo passa (End Butt 2)"}
MODOS = {"plano": "Face / plano", "corpos": "Corpos"}
COND_SW = {"fim": 4, "esquadria": 1, "topo1": 2, "topo2": 3}      # swSolidworksWeldmentEndCondOptions_e
TOL = 1.0                                                          # mm


def lista(e: dict) -> list[dict]:
    return e.setdefault("aparos", [])


def por_nome(e: dict, nome: str) -> dict | None:
    return next((a for a in lista(e) if a["nome"] == nome), None)


def novo_nome(e: dict) -> str:
    usados = {a["nome"] for a in lista(e)}
    k = 1
    while f"Aparar-Estender{k}" in usados:
        k += 1
    return f"Aparar-Estender{k}"


# ---- barras: referência e reencontro -------------------------------------------------------------------------------
def _eixo(m, f):
    b = m.barras[f]
    return np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)


def ref(m, f: int) -> dict:
    """Referência de um corpo: a barra e o eixo dela agora (o eixo ORIGINAL quando a feature nasce)."""
    A, B = _eixo(m, f)
    return {"barra": int(f), "a": [float(x) for x in A], "b": [float(x) for x in B]}


def _colinear(m, f, a, b, tol=TOL) -> bool:
    A, B = _eixo(m, f)
    u = (b - a) / max(np.linalg.norm(b - a), 1e-12)
    return all(np.linalg.norm(np.cross(q - a, u)) <= tol for q in (A, B))


def candidatas(m, r: dict, tol: float = TOL, todas: bool = False) -> list[int]:
    """Barras que são o corpo da referência: a própria (se continua na mesma reta) ou, depois de regenerar ou partir,
    as barras na reta do eixo original que se sobrepõem a ele (todas=True: sempre todas — o limite partido)."""
    a, b = np.asarray(r["a"], float), np.asarray(r["b"], float)
    f = r["barra"]
    if not todas and f in m.barras and _colinear(m, f, a, b, tol):
        return [f]
    L = float(np.linalg.norm(b - a))
    u = (b - a) / max(L, 1e-12)
    out = []
    for g in m.barras:
        if not _colinear(m, g, a, b, tol):
            continue
        s = sorted(float((q - a) @ u) for q in _eixo(m, g))
        if s[1] > tol and s[0] < L - tol:
            out.append(g)
    return out or ([f] if f in m.barras else [])


def _dist_reta(P, C, v):
    """Distância do ponto P à reta C + t v (v unitário)."""
    return float(np.linalg.norm(np.cross(P - C, v)))


def achar(m, r: dict, perto=None, tol: float = TOL) -> int | None:
    """Barra do corpo; com várias (corpo partido), a que tem a ponta mais perto de `perto` (função ponto → distância
    ao limite)."""
    cs = candidatas(m, r, tol)
    if not cs:
        return None
    if perto is None or len(cs) == 1:
        return cs[0]
    return min(cs, key=lambda g: min(perto(q) for q in _eixo(m, g)))


def encontro_retas(A, u, C, v) -> tuple[np.ndarray, np.ndarray] | None:
    """(ponto na reta A + s u, ponto na reta C + t v) mais próximos; None se paralelas."""
    b = float(u @ v)
    den = 1.0 - b * b
    if den < 1e-9:
        return None
    w0 = A - C
    d, e = float(u @ w0), float(v @ w0)
    s, t = (b * e - d) / den, (e - b * d) / den
    return A + s * u, C + t * v


# ---- feature ------------------------------------------------------------------------------------------------------
def validar(a: dict) -> None:
    if a["tipo"] not in TIPOS or a["modo"] not in MODOS:
        raise ValueError("tipo de canto ou limite inválido")
    if not a["corpos"]:
        raise ValueError("escolha os corpos a aparar (clique nos perfis)")
    if a["tipo"] != "fim" and (a["modo"] != "corpos" or len(a["corpos"]) != 1 or len(a.get("limites", [])) != 1):
        raise ValueError("meia-esquadria e topo: um corpo a aparar e um corpo de limite")
    if a["modo"] == "corpos" and not a.get("limites"):
        raise ValueError("escolha o limite de corte (clique nos perfis que cortam)")
    if a["modo"] == "plano" and not a.get("plano"):
        raise ValueError("escolha o limite de corte (face de perfil, plano ou face de chapa)")
    if a["modo"] == "corpos" and {r["barra"] for r in a["corpos"]} & {r["barra"] for r in a["limites"]}:
        raise ValueError("um perfil não pode ser corpo e limite ao mesmo tempo")
    if float(a.get("folga", 0.0)) < 0:
        raise ValueError("a folga não pode ser negativa")


def montar(m, tipo: str, corpos, modo: str = "corpos", limites=(), plano: dict | None = None, estender: bool = True,
           folga: float = 0.0, nome: str | None = None) -> dict:
    """Feature (sem gravar): corpos/limites = barras; plano = {"o", "n", "ref" (texto), "barra" (face de perfil)}."""
    a = {"nome": nome or "", "tipo": tipo, "modo": modo, "corpos": [ref(m, f) for f in corpos],
         "limites": [ref(m, g) for g in limites] if modo == "corpos" else [], "estender": bool(estender),
         "folga": float(folga), "plano": None}
    if modo == "plano" and plano is not None:
        n = np.asarray(plano["n"], float)
        a["plano"] = {"o": [float(x) for x in plano["o"]], "n": [float(x) for x in n / np.linalg.norm(n)],
                      "ref": str(plano.get("ref") or "Plano"), "barra": plano.get("barra")}
    validar(a)
    return a


def gravar(m, e: dict, a: dict) -> tuple[dict, list[str]]:
    """Cria ou troca (mesmo nome: a anterior é desfeita antes) a feature e aplica no modelo de análise."""
    from .linha_tempo import agora
    velho = por_nome(e, a["nome"]) if a.get("nome") else None
    if velho is not None:
        restaurar(m, velho)
        a["t"] = velho.get("t")
        lista(e)[lista(e).index(velho)] = a
    else:
        a["nome"] = a.get("nome") or novo_nome(e)
        a["t"] = agora(m)
        lista(e).append(a)
    return a, aplicar(m, a)


def remover(m, e: dict, nome: str) -> None:
    """Exclui a feature: as pontas voltam ao comprimento original."""
    a = por_nome(e, nome)
    if a is not None:
        restaurar(m, a)
        lista(e).remove(a)


# ---- modelo de análise ----------------------------------------------------------------------------------------------
def _limpar_no(m, no):
    from .modelador import remover_no
    usados = {b[x] for b in m.barras.values() for x in ("i", "j")}
    carregados = {j for p in m.padroes.values() for j, _ in p.nos}
    if no in m.juntas and no not in usados and no not in m.restricoes and no not in carregados:
        remover_no(m, no)


def _levar(m, f: int, ponta: str, P, tol: float = TOL) -> None:
    """Leva a ponta da barra até P (nó que já está lá ou nó novo); a linha do esboço com o perfil acompanha."""
    from .esboco import esboco_do_modelo
    from .modelador import adicionar_no
    P = np.asarray(P, float)
    antes = np.asarray(m.juntas[m.barras[f][ponta]], float)
    if np.linalg.norm(antes - P) <= 1e-9:
        return
    no = next((j for j, q in m.juntas.items() if np.linalg.norm(np.asarray(q, float) - P) <= tol), None)
    if no is None:
        no = adicionar_no(m, *[float(x) for x in P])
    velho = m.barras[f][ponta]
    if no == m.barras[f]["j" if ponta == "i" else "i"]:
        return                                                  # a barra ficaria com comprimento zero
    m.barras[f][ponta] = no
    _limpar_no(m, velho)
    for ln in esboco_do_modelo(m)["linhas"]:
        if not ln.get("perfil"):
            continue
        for x in ("a", "b"):
            if np.linalg.norm(ln[x] - antes) <= tol:
                outra = ln["b" if x == "a" else "a"]
                if np.linalg.norm(np.cross(outra - antes, P - antes)) <= tol * max(np.linalg.norm(P - antes), 1.0):
                    ln[x] = P.copy()


def _ponta_mais_perto(m, f, dist) -> tuple[str, np.ndarray, np.ndarray]:
    """(ponta, ponto da ponta, ponto da outra) com a ponta de menor dist."""
    A, B = _eixo(m, f)
    return ("i", A, B) if dist(A) <= dist(B) else ("j", B, A)


def _precisa_estender(E, X2, P, tol=TOL) -> bool:
    """A ponta E (outra ponta X2) teria de andar para FORA da barra para chegar a P."""
    d = (X2 - E) / np.linalg.norm(X2 - E)
    return float((P - E) @ d) < -tol


def _ao_eixo(m, f: int, g: int, estender: bool, avisos: list) -> None:
    """Fim no limite de corpo: ponta de f até o eixo de g (nó comum, g partido) — aparar.aparar_estender."""
    from .aparar import _trecho_do_limite, aparar_estender, encontro
    try:
        g2 = _trecho_do_limite(m, f, g, TOL)
        P, _, _ = encontro(m, f, g2, TOL)
    except ValueError as ex:
        avisos.append(f"barra {f}: {ex}")
        _ao_ponto_mais_perto(m, f, g, estender, avisos)
        return
    ponta, E, X2 = _ponta_mais_perto(m, f, lambda q: float(np.linalg.norm(q - P)))
    if not estender and _precisa_estender(E, X2, P):
        avisos.append(f"barra {f}: não chega ao limite (Permitir extensão desligado)")
        return
    r = aparar_estender(m, f, g2, TOL)
    if r.get("partida") is not None:                          # limite partido: o pedaço novo fica na feature dele
        for t in (getattr(m, "esboco", None) or {}).get("trelicas", []):
            if g2 in t.get("barras", []):
                t["barras"].append(r["partida"])


def _ao_ponto_mais_perto(m, f, g, estender, avisos):
    """Eixos que não se cruzam: a ponta vai ao ponto do eixo de f mais perto do eixo de g (sem ligação)."""
    A, B = _eixo(m, f)
    C, D = _eixo(m, g)
    r = encontro_retas(A, (B - A) / np.linalg.norm(B - A), C, (D - C) / np.linalg.norm(D - C))
    if r is None:
        return
    P = r[0]
    ponta, E, X2 = _ponta_mais_perto(m, f, lambda q: float(np.linalg.norm(q - P)))
    if estender or not _precisa_estender(E, X2, P):
        _levar(m, f, ponta, P)
        avisos.append(f"barra {f}: os eixos não se cruzam — a ponta foi até o ponto mais perto, sem ligação")


def _ao_plano(m, f: int, o, n, estender: bool, avisos: list) -> None:
    A, B = _eixo(m, f)
    u = (B - A) / np.linalg.norm(B - A)
    den = float(u @ n)
    if abs(den) < 1e-6:
        avisos.append(f"barra {f}: paralela ao plano limite")
        return
    P = A + u * float((o - A) @ n) / den
    ponta, E, X2 = _ponta_mais_perto(m, f, lambda q: abs(float((q - o) @ n)))
    if not estender and _precisa_estender(E, X2, P):
        avisos.append(f"barra {f}: não chega ao plano (Permitir extensão desligado)")
        return
    _levar(m, f, ponta, P)


def _perto_de_limites(m, a):
    """Função ponto → distância ao limite da feature (para escolher o pedaço certo de um corpo partido)."""
    if a["modo"] == "plano":
        o, n = np.asarray(a["plano"]["o"], float), np.asarray(a["plano"]["n"], float)
        return lambda q: abs(float((q - o) @ n))
    retas = []
    for r in a["limites"]:
        C, D = np.asarray(r["a"], float), np.asarray(r["b"], float)
        retas.append((C, (D - C) / np.linalg.norm(D - C)))
    return lambda q: min(_dist_reta(q, C, v) for C, v in retas)


def aplicar(m, a: dict) -> list[str]:
    """Leva as pontas (modelo de análise) até o limite. Idempotente (aplicar de novo não muda nada). Devolve avisos."""
    avisos: list[str] = []
    perto = _perto_de_limites(m, a)
    est = bool(a.get("estender", True))
    if a["tipo"] != "fim":
        f, g = achar(m, a["corpos"][0], perto), achar(m, a["limites"][0])
        if f is None or g is None:
            return ["corpo ou limite não existe mais"]
        A, B = _eixo(m, f)
        C, D = _eixo(m, g)
        r = encontro_retas(A, (B - A) / np.linalg.norm(B - A), C, (D - C) / np.linalg.norm(D - C))
        if r is None or np.linalg.norm(r[0] - r[1]) > TOL:
            return [f"barras {f} e {g}: os eixos não se cruzam"]
        P = r[1]
        for h in (f, g):
            ponta, E, X2 = _ponta_mais_perto(m, h, lambda q: float(np.linalg.norm(q - P)))
            if not est and _precisa_estender(E, X2, P):
                avisos.append(f"barra {h}: não chega ao canto (Permitir extensão desligado)")
                continue
            _levar(m, h, ponta, P)
        return avisos
    for r in a["corpos"]:
        f = achar(m, r, perto)
        if f is None:
            avisos.append(f"corpo da barra {r['barra']} não existe mais")
            continue
        if a["modo"] == "plano":
            pl = a["plano"]
            g = pl.get("barra")
            if g is not None and g in m.barras and g != f:
                _ao_eixo(m, f, g, est, avisos)              # face de perfil: liga no eixo dele
            else:
                _ao_plano(m, f, np.asarray(pl["o"], float), np.asarray(pl["n"], float), est, avisos)
            continue
        A, B = _eixo(m, f)
        gs = [g for g in (achar(m, x) for x in a["limites"]) if g is not None and g != f]
        if not gs:
            avisos.append("limite não existe mais")
            continue

        def dist_g(g):
            C, D = _eixo(m, g)
            v = (D - C) / np.linalg.norm(D - C)
            return min(_dist_reta(A, C, v), _dist_reta(B, C, v))
        _ao_eixo(m, f, min(gs, key=dist_g), est, avisos)
    return avisos


def restaurar(m, a: dict) -> None:
    """Volta as pontas mexidas pela feature ao eixo original (editar/excluir)."""
    refs = list(a["corpos"]) + (list(a["limites"]) if a["tipo"] != "fim" else [])
    perto = _perto_de_limites(m, a)
    for r in refs:
        f = achar(m, r, perto)
        if f is None:
            continue
        a0, b0 = np.asarray(r["a"], float), np.asarray(r["b"], float)
        A, B = _eixo(m, f)
        casa = {x: min(np.linalg.norm(P - a0), np.linalg.norm(P - b0)) <= TOL for x, P in (("i", A), ("j", B))}
        if casa["i"] == casa["j"]:
            continue                                          # nada mexido (ou as duas pontas: não dá para saber)
        ponta = "j" if casa["i"] else "i"
        fixo = A if casa["i"] else B
        alvo = b0 if np.linalg.norm(fixo - a0) <= TOL else a0
        _levar(m, f, ponta, alvo)


def reaplicar(m) -> None:
    """Depois de regenerar barras (andaime/treliça): cada feature leva de novo as pontas até o limite."""
    e = getattr(m, "esboco", None) or {}
    for a in e.get("aparos", []):
        if not a.get("_previa"):
            try:
                aplicar(m, a)
            except (KeyError, ValueError, ZeroDivisionError, FloatingPointError):
                continue


def texto(a: dict) -> str:
    """Texto curto da feature (árvore)."""
    corpos = ", ".join(str(r["barra"]) for r in a["corpos"])
    lim = a["plano"]["ref"] if a["modo"] == "plano" and a.get("plano") else \
        "barra " + ", ".join(str(r["barra"]) for r in a.get("limites", []))
    t = f"{a['nome']}: {TIPOS[a['tipo']].split(' (')[0]} — barra(s) {corpos} até {lim}"
    return t + (f", folga {a['folga']:g} mm" if a.get("folga") else "")


from .aparar_perfil_geo import planos  # noqa: E402,F401  (cortes do sólido 3D)
from .aparar_perfil_s2k import TABELA, ler_s2k, linhas_s2k  # noqa: E402,F401  (.$2k)
