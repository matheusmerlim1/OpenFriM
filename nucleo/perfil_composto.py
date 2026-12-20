"""Perfil COMPOSTO (pedido de 18/dez: "permitir adicionar perfis que são combinações" — ex. 2 cantoneiras soldadas
pelas pontas formando um U, como o contraventamento de treliça real): várias partes soldadas numa seção só.

Cada parte = um perfil do catálogo / paramétrico da treliça ({"perfil": "L 1.1/2\\"x1/8\\""}) OU uma forma editável
({"forma": "L", "dims": {d, bf, tf, tw, r}} — nucleo.perfil_editavel), com espelho (x → −x no próprio perfil, antes de
girar), rotação em graus (QUALQUER ângulo desde 20/dez, anti-horária, em torno do centro da caixa do perfil antes de
girar) e deslocamento (x, y em mm) desse centro. Convenção do programa (nucleo.perfil_3d): x = eixo local 3
(largura), y = eixo local 2 (altura).

Propriedades pelo contorno (nucleo.perfis_sw): área, inércias, produto de inércia, centroide, módulos elástico e
plástico (os anéis de cada parte entram com sinal — externo +, furo − — e as integrais somam; partes que só se tocam
não se sobrepõem). Torção:
- seção ABERTA (padrão): J = soma dos J das partes; se as partes cercam uma célula (caixão de 2 cantoneiras, U com
  cantoneira por cima…), sai um aviso — J fica do lado seguro;
- opção "solda contínua (seção fechada)" (opcoes["solda_continua"], 20/dez): J = 4·Am²/∮ds/t de cada célula (Bredt,
  nucleo.perfil_composto_celula) + o J aberto do que sobra das partes (abas fora da célula).
Cw = 0 (aviso). Centro de cisalhamento (x0, y0 a partir do centroide, para a flexo-torção da norma): seção fechada →
o da célula (aproximado); aberta → entrada do usuário (opcoes["x0"], ["y0"]; sem ela, 0 com aviso na verificação).
Partes que se sobrepõem → erro; partes sem contato com as demais → aviso (só trabalham juntas com presilhas/solda).

A seção vai para o SAP2000 como "General" com as propriedades (como os perfis "G" do SOLIDWORKS); "Contorno" (vista
3D), "Composto" (as partes, para reabrir a edição) e "CompostoDados" (opções + dados da verificação: paredes b/t,
célula, centro de cisalhamento) ficam só no programa (constantes.GEOMETRIA).
"""
from __future__ import annotations

import math

import numpy as np

from . import perfil_composto_celula as CEL
from . import perfis_sw as PS

ROTACOES = (0, 90, 180, 270)            # atalhos da tela; desde 20/dez vale qualquer ângulo
celula_fechada = CEL.celula_fechada         # nome antigo (detecção por malha)
TOL_CONTATO = 0.05                     # mm — partes a menos disto se tocam (solda)
MATERIAL_PARTE = "A36"                 # o material não muda a geometria: as partes só dão contorno, J e áreas de corte


# ---------------------------------------------------------------- partes

def normalizar(p: dict) -> dict:
    """Parte com todos os campos e tipos certos (ValueError se faltar o perfil). Rotação em graus, qualquer valor
    (0–360; múltiplo de 90 fica inteiro, como nos arquivos antigos)."""
    try:
        r = round(float(p.get("rot", 0) or 0), 6) % 360
    except (TypeError, ValueError):
        raise ValueError(f"rotação inválida: {p.get('rot')!r}") from None
    r = 0.0 if abs(r - 360) < 1e-9 else r
    q = {"x": float(p.get("x", 0) or 0), "y": float(p.get("y", 0) or 0), "rot": int(r) if r == int(r) else r,
         "espelho": bool(p.get("espelho", False))}
    if p.get("forma"):
        q["forma"] = str(p["forma"])
        q["dims"] = {k: float(v) for k, v in dict(p.get("dims") or {}).items()}
    elif str(p.get("perfil", "")).strip():
        q["perfil"] = str(p["perfil"]).strip()
    else:
        raise ValueError("parte sem perfil")
    return q


def rotulo(p: dict) -> str:
    """Nome da parte para a tela ("L 38.1x38.1x3.175" ou "[L] d=38.1 bf=38.1 …")."""
    if p.get("forma"):
        return f"[{p['forma']}] " + " ".join(f"{k}={v:g}" for k, v in p.get("dims", {}).items())
    return str(p.get("perfil", ""))


def de_rotulo(txt: str) -> dict:
    """Inverso de rotulo (só o perfil: sem posição)."""
    import re
    m = re.fullmatch(r"\s*\[(\w+)\]\s*(.*)", txt or "")
    if not m:
        return {"perfil": (txt or "").strip()}
    dims = {}
    for par in m.group(2).split():
        k, _, v = par.partition("=")
        dims[k] = float(v.replace(",", "."))
    return {"forma": m.group(1), "dims": dims}


def secao_parte(p: dict) -> dict:
    """Seção (campos do SAP2000) da parte, sem posição: forma editável, perfil do catálogo ou paramétrico."""
    if p.get("forma"):
        from .perfil_editavel import secao
        return secao("parte", MATERIAL_PARTE, p["forma"], p.get("dims", {}))
    nome = p["perfil"]
    from .edicao.secoes import catalogo, secao_de_entrada
    c = catalogo().get(nome)
    if c is not None:
        if c.get("Composto"):
            raise ValueError(f"'{nome}' já é composto: use as partes dele")
        return secao_de_entrada(c, nome, MATERIAL_PARTE)
    from .trelica_perfis import secao_parametrica       # só leitura: "L 1.1/2\"x1/8\"", "U 3\"x…", "CHATA 50x6"…
    s = secao_parametrica(nome, MATERIAL_PARTE)
    if s is None:
        raise ValueError(f"perfil '{nome}' não existe no catálogo nem é paramétrico (ex.: L 1.1/2\"x1/8\")")
    return s


def sinais(rs: list[np.ndarray]) -> list[int]:
    """+1 (material) ou −1 (furo) de cada anel pela profundidade de aninhamento: anel dentro de um nº ímpar de
    outros é furo. Não depende do sentido nem da ordem (2 cantoneiras = 2 externos; caixão = externo + furo)."""
    out = []
    for k, r in enumerate(rs):
        lo, hi = r.min(axis=0), r.max(axis=0)
        n = 0
        for j, o in enumerate(rs):
            if j == k:
                continue
            olo, ohi = o.min(axis=0), o.max(axis=0)
            if np.all(lo > olo + 1e-9) and np.all(hi < ohi - 1e-9) and PS.dentro(r[0], o):
                n += 1
        out.append(-1 if n % 2 else 1)
    return out


def _orientar(rs, sg) -> list[np.ndarray]:
    """Externos anti-horários, furos horários (as integrais de perfis_sw somam com sinal)."""
    return [r if (PS.area_assinada(r) > 0) == (s > 0) else r[::-1] for r, s in zip(rs, sg)]


def matriz_rotacao(graus: float) -> np.ndarray:
    """Rotação anti-horária; múltiplos de 90° exatos (sem 6e-17 de cos 90°)."""
    a = math.radians(float(graus or 0))
    c, s = math.cos(a), math.sin(a)
    if abs(float(graus or 0) / 90 - round(float(graus or 0) / 90)) < 1e-12:
        c, s = round(c), round(s)
    return np.array([[c, -s], [s, c]], float)


def aneis_parte(p: dict, sec: dict | None = None) -> list[np.ndarray]:
    """Anéis da parte já espelhada, girada e deslocada (orientados: externo +, furo −)."""
    from .perfil_3d import aneis
    sec = secao_parte(p) if sec is None else sec
    rs = [np.asarray(a, float).reshape(-1, 2) for a in aneis(sec)]
    tudo = np.vstack(rs)
    c = (tudo.min(axis=0) + tudo.max(axis=0)) / 2
    rs = [a - c for a in rs]                                  # centro da caixa da parte na origem
    sg = sinais(rs)
    if p.get("espelho"):
        rs = [a * [-1.0, 1.0] for a in rs]
    R = matriz_rotacao(p.get("rot", 0))
    rs = [a_ @ R.T + [p.get("x", 0.0), p.get("y", 0.0)] for a_ in rs]
    return _orientar(rs, sg)


# ---------------------------------------------------------------- sobreposição e contato

def _clip_convexo(sujeito: np.ndarray, corte: np.ndarray) -> np.ndarray:
    """Sutherland–Hodgman: polígono ∩ polígono convexo anti-horário."""
    out = sujeito
    n = len(corte)
    for i in range(n):
        if len(out) == 0:
            break
        a, b = corte[i], corte[(i + 1) % n]
        d = b - a
        lado = d[0] * (out[:, 1] - a[1]) - d[1] * (out[:, 0] - a[0])
        novo = []
        m = len(out)
        for k in range(m):
            p, q, lp, lq = out[k], out[(k + 1) % m], lado[k], lado[(k + 1) % m]
            if lp >= 0:
                novo.append(p)
            if (lp >= 0) != (lq >= 0):
                novo.append(p + (q - p) * (lp / (lp - lq)))
        out = np.array(novo) if novo else np.zeros((0, 2))
    return out


def _triangulos(r: np.ndarray):
    """Leque a partir do 1º vértice: [(triângulo anti-horário, sinal)] — 1_polígono = Σ sinal·1_triângulo."""
    out = []
    for i in range(1, len(r) - 1):
        t = np.array([r[0], r[i], r[i + 1]])
        a = PS.area_assinada(t)
        if abs(a) > 1e-12:
            out.append((t if a > 0 else t[::-1], 1 if a > 0 else -1))
    return out


def _area_comum(r1: np.ndarray, r2: np.ndarray) -> float:
    """Área de r1 ∩ r2 (polígonos simples quaisquer): soma com sinal das interseções dos triângulos dos leques."""
    t1, t2 = _triangulos(r1), _triangulos(r2)
    tot = 0.0
    for a, sa in t1:
        alo, ahi = a.min(axis=0), a.max(axis=0)
        for b, sb in t2:
            if np.any(b.min(axis=0) >= ahi) or np.any(b.max(axis=0) <= alo):
                continue
            c = _clip_convexo(a, b)
            if len(c) >= 3:
                tot += sa * sb * abs(PS.area_assinada(c))
    return tot


def area_sobreposta(ra: list, rb: list) -> float:
    """Área comum de duas partes (cada uma: anéis com sinal pelo sentido; furos descontados)."""
    tot = 0.0
    for a in ra:
        for b in rb:
            alo, ahi, blo, bhi = a.min(axis=0), a.max(axis=0), b.min(axis=0), b.max(axis=0)
            if np.any(blo >= ahi - 1e-9) or np.any(bhi <= alo + 1e-9):
                continue                                      # caixas só se tocam: nada em comum
            sa = 1 if PS.area_assinada(a) > 0 else -1
            sb = 1 if PS.area_assinada(b) > 0 else -1
            tot += sa * sb * _area_comum(a, b)
    return tot


def _dist_pts_segs(P: np.ndarray, r: np.ndarray) -> float:
    A, B = r, np.roll(r, -1, axis=0)
    d = B - A
    L2 = np.maximum((d ** 2).sum(axis=1), 1e-30)
    t = np.clip(((P[:, None, :] - A[None]) * d[None]).sum(axis=2) / L2, 0, 1)
    Q = A[None] + t[..., None] * d[None]
    return float(np.sqrt(((P[:, None, :] - Q) ** 2).sum(axis=2)).min())


def distancia(ra: list, rb: list) -> float:
    """Menor distância entre os contornos de duas partes (0 = se tocam)."""
    return min(min(_dist_pts_segs(a, b), _dist_pts_segs(b, a)) for a in ra for b in rb)


def _grupos_ligados(n: int, ligado) -> list[list[int]]:
    vistos, grupos = set(), []
    for i in range(n):
        if i in vistos:
            continue
        pilha, g = [i], []
        vistos.add(i)
        while pilha:
            k = pilha.pop()
            g.append(k)
            for j in range(n):
                if j not in vistos and ligado(k, j):
                    vistos.add(j)
                    pilha.append(j)
        grupos.append(sorted(g))
    return grupos


# ---------------------------------------------------------------- seção

OPCOES = {"solda_continua": False, "formado_frio": False, "x0": None, "y0": None}


def opcoes_de(dados: dict | None) -> dict:
    """Opções do usuário (solda contínua, formado a frio, x0/y0 do centro de cisalhamento) com os padrões."""
    d = dict(dados or {})
    out = {k: d.get(k, v) for k, v in OPCOES.items()}
    out["solda_continua"], out["formado_frio"] = bool(out["solda_continua"]), bool(out["formado_frio"])
    for k in ("x0", "y0"):
        out[k] = None if out[k] in (None, "") else float(out[k])
    return out


def _celulas(por: list) -> list:
    try:
        return CEL.celulas(por)
    except (ValueError, IndexError, ZeroDivisionError, FloatingPointError):
        return [None] if CEL.celula_fechada([a for rs in por for a in rs]) else []


def montar(partes: list[dict], opcoes: dict | None = None) -> dict:
    """Partes → {"partes", "secoes", "aneis" (por parte, no centro da caixa do composto), "celulas", "opcoes",
    "avisos"}. ValueError se não houver parte, se o perfil não existir ou se partes se sobrepuserem."""
    partes = [normalizar(p) for p in partes]
    opc = opcoes_de(opcoes)
    if not partes:
        raise ValueError("o perfil composto precisa de pelo menos uma parte")
    secs = [secao_parte(p) for p in partes]
    por = [aneis_parte(p, s) for p, s in zip(partes, secs)]
    areas = [sum(PS.area_assinada(a) for a in rs) for rs in por]
    for i in range(len(por)):
        for j in range(i + 1, len(por)):
            sob = area_sobreposta(por[i], por[j])
            if sob > 1e-4 * min(areas[i], areas[j]) + 1e-6:
                raise ValueError(f"as partes {i + 1} e {j + 1} se sobrepõem ({sob:.1f} mm²): afaste-as (x, y) "
                                 "até só se tocarem")
    avisos = []
    if len(por) > 1:
        grupos = _grupos_ligados(len(por), lambda a, b: distancia(por[a], por[b]) <= TOL_CONTATO)
        if len(grupos) > 1:
            txt = " | ".join(", ".join(str(k + 1) for k in g) for g in grupos)
            avisos.append(f"partes sem contato ({txt}): só trabalham juntas com solda/presilhas entre elas — as "
                          "propriedades supõem ação conjunta")
    tudo = np.vstack([a for rs in por for a in rs])
    c = (tudo.min(axis=0) + tudo.max(axis=0)) / 2
    por = [[a - c for a in rs] for rs in por]
    cels = _celulas(por) if len(por) > 1 else []
    if cels and not opc["solda_continua"]:
        avisos.append("as partes formam uma célula fechada (caixão): J considerado como a soma das partes ABERTAS "
                      "(a favor da segurança). Com solda contínua, marque \"Solda contínua (seção fechada)\" — J "
                      "pela fórmula de Bredt")
    elif any(k is None for k in cels):
        avisos.append("célula fechada não delimitada com precisão: J aberto (a favor da segurança)")
    elif opc["solda_continua"] and not cels:
        avisos.append("solda contínua marcada, mas as partes não cercam nenhuma célula: seção aberta (J das partes)")
    elif len(cels) > 1:
        avisos.append(f"{len(cels)} células: J de Bredt somado célula a célula (a favor da segurança)")
    avisos.append("Cw (empenamento) = 0 — perfil composto (conservador na flambagem lateral com torção)")
    return {"partes": partes, "secoes": secs, "aneis": por, "celulas": [k for k in cels if k is not None],
            "opcoes": opc, "avisos": avisos}


def torcao(mt: dict, cx: float, cy: float) -> dict:
    """J da seção e centro de cisalhamento (x0, y0 a partir do centroide (cx, cy)) — Bredt se fechada."""
    aberto = sum(float(s.get("TorsConst", 0) or 0) for s in mt["secoes"])
    opc = mt["opcoes"]
    out = {"J": aberto, "J_aberto": aberto, "J_bredt": 0.0, "Am": [], "fechada": False, "x0_calc": None,
           "y0_calc": None}
    if opc["solda_continua"] and mt["celulas"]:
        bs = [CEL.bredt(k, mt["aneis"]) for k in mt["celulas"]]
        jb = sum(b["J"] for b in bs)
        out.update(J=jb + max(aberto - sum(b["ab"] for b in bs), 0.0), J_bredt=jb, fechada=True,
                   Am=[round(b["Am"], 3) for b in bs])
        maior = max(bs, key=lambda b: b["J"])
        xs, ys = CEL.centro_cisalhamento(maior["linha"], maior["t"])
        out.update(x0_calc=round(float(xs - cx), 3), y0_calc=round(float(ys - cy), 3))
    return out


def secao(nome: str, material: str, partes: list[dict], montado: dict | None = None,
          opcoes: dict | None = None) -> dict:
    """Seção do modelo (campos do SAP2000, Shape "General") com as propriedades pelo contorno, "Contorno" (vista 3D),
    "Composto" (as partes) e "CompostoDados" (opções + dados da verificação)."""
    mt = montar(partes, opcoes) if montado is None else montado
    rs = [a for g in mt["aneis"] for a in g]
    p = PS.propriedades(rs)
    A, I33, I22, cx, cy = p["A"], p["I33"], p["I22"], p["cx"], p["cy"]
    tor = torcao(mt, cx, cy)
    AS2 = AS3 = 0.0
    for q, s in zip(mt["partes"], mt["secoes"]):              # corte: a parte girada reparte as duas direções
        a2, a3 = float(s.get("AS2", 0) or 0), float(s.get("AS3", 0) or 0)
        c2, s2 = math.cos(math.radians(q["rot"])) ** 2, math.sin(math.radians(q["rot"])) ** 2
        if q["rot"] % 90 == 0:
            c2, s2 = round(c2), round(s2)
        AS2, AS3 = AS2 + a2 * c2 + a3 * s2, AS3 + a3 * c2 + a2 * s2
    s = {"SectionName": nome, "Material": material, "Shape": "General", "t3": p["ymax"] - p["ymin"],
         "t2": p["xmax"] - p["xmin"], "Area": A, "I33": I33, "I22": I22, "I23": p["I23"], "TorsConst": tor["J"],
         "S33Top": I33 / (p["ymax"] - cy), "S33Bot": I33 / (cy - p["ymin"]), "S22Left": I22 / (cx - p["xmin"]),
         "S22Right": I22 / (p["xmax"] - cx), "Z33": p["Z33"], "Z22": p["Z22"], "AS2": AS2 or 5 / 6 * A,
         "AS3": AS3 or 5 / 6 * A, "Cw": 0.0, "CGOffset2": cy, "CGOffset3": cx,
         "R33": math.sqrt(I33 / A), "R22": math.sqrt(I22 / A)}     # sem eles o SAP2000 grava r = 0 (kl/r > 200)
    s = {k: (round(float(v), 6) if isinstance(v, (float, np.floating)) else v) for k, v in s.items()}
    s["Contorno"] = [np.round(a, 3).tolist() for a in rs]
    s["Composto"] = [dict(q, dims=dict(q["dims"])) if "dims" in q else dict(q) for q in mt["partes"]]
    from .normas.composto_elastico import paredes, wagner
    s["CompostoDados"] = {**mt["opcoes"], **{k: (round(v, 3) if isinstance(v, float) else v) for k, v in tor.items()},
                          "celulas": len(mt["celulas"]), "paredes": paredes(mt["secoes"]),
                          "wagner3": round(wagner(rs, cx, cy, "3"), 1), "wagner2": round(wagner(rs, cx, cy, "2"), 1)}
    return s


def entrada(partes: list[dict], familia: str = "Composto", opcoes: dict | None = None) -> dict:
    """Entrada no formato do catálogo (como perfis_sw.entrada para as formas "G"), com "Composto" para reabrir."""
    s = secao("composto", MATERIAL_PARTE, partes, opcoes=opcoes)
    sec = {k: v for k, v in s.items() if k not in ("SectionName", "Material", "Composto")}
    return {"familia": familia, "forma": "G", "A": s["Area"], "d": s["t3"], "bf": s["t2"], "secao": sec,
            "Composto": s["Composto"]}
