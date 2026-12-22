"""Análise de içamento: a estrutura pendurada no gancho pelas lingas, com os fatores da norma.

Modelo de içamento (cópia do modelo; o original não muda):
  1. peso W e centro de gravidade: a estrutura apoiada (rótula) nos olhais com os padrões escolhidos; das reações
     saem W = ΣF3 e o CG em planta (equilíbrio de momentos);
  2. gancho na vertical do CG, a uma altura h acima do olhal mais alto (padrão: linga mais aberta a 60°);
  3. uma linga (elemento linga, nucleo/lingas: só tração, sem momento nas pontas) do gancho a cada olhal;
     gancho fixo;
  4. estabilização (sem isso o conjunto gira em torno do gancho — pêndulo e giro): translações horizontais de dois
     olhais escolhidas para travar os 3 giros (e o giro em torno da linha dos olhais, se só houver 2). Com o gancho
     sobre o CG estas reações dão ≈ 0 — o resíduo é conferido e informado;
  5. combinações ICAM_ESTATICO (peso × contingência), ICAM_GERAL e ICAM_OLHAL (× fatores da norma).

Fatores (conferidos no acervo):
  - API RP 2A-WSD 22ª ed., 5.4.2.3: mar aberto 2,0 nos olhais e barras que chegam ao nó do olhal, 1,35 no resto;
    local abrigado (loadout) 1,5 e 1,15; 5.4.2.1: força lateral de 5 % da carga estática da linga no olhal;
    5.4.2.4: tensões admissíveis sem o acréscimo de 1/3.
  - DNV-ST-N001 (Sec. 16): DAF da Tabela 16-1 pelo peso no gancho e local; SKL (16.2.6: 1,0 determinado; 1,10;
    1,25 em 4 lingas indeterminado — aqui como multiplicador); γc da Tabela 16-5: 1,30 olhal, 1,15 barras que
    chegam ao olhal, 1,00 demais.
  - PACOTE "DNV-ST-N001 + AISC 360-16 LRFD (completo)": as combinações levam também γf = 1,3 (16.8.2.4); a
    verificação completa (barras, olhais, soldas, lingas e manilhas, tração) fica em nucleo/icamento_criterios.py.
"""
from __future__ import annotations

import copy
import itertools
import math
from pathlib import Path

import numpy as np

G = 9.80665
SECAO = "LINGA_ICAMENTO"
COMBOS = {"estatico": "ICAM_ESTATICO", "geral": "ICAM_GERAL", "olhal": "ICAM_OLHAL"}
PACOTE = "DNV-ST-N001 + AISC 360-16 LRFD (completo)"   # pacote de critérios (nucleo/icamento_criterios.py)
NORMAS = ["API RP 2A-WSD 5.4.2 — mar aberto", "API RP 2A-WSD 5.4.2 — abrigado (loadout)",
          "DNV-ST-N001 Sec. 16", "Manual", PACOTE]
GAMA_F = 1.30           # DNV-ST-N001 16.8.2.4: LRFD com os DAF padrão da Tab. 16-1 → fator de carga 1,3
LOCAIS = ["Onshore", "Inshore", "Offshore"]
# Tabela 16-1: peso estático no gancho (t) até → DAF (onshore, inshore, offshore). Na faixa 3 < SHL ≤ 100 t o
# inshore e o offshore são fórmulas do SHL (daf_dnv), que crescem para peças leves (22/dez: o programa usava 1,15 e
# 1,30 fixos; 5 t offshore dá 2,12).
DAF = [(300, (1.05, 1.12, 1.25)), (1000, (1.05, 1.10, 1.20)),
       (2500, (1.03, 1.08, 1.15)), (math.inf, (1.03, 1.05, 1.10))]
SKL = {"1,00 — içamento estaticamente determinado (16.2.6.9)": 1.0,
       "1,10 — pares casados com 2 ou mais balancins (16.2.6.10)": 1.10,
       "1,25 — 4 lingas, indeterminado (16.2.6.12/13)": 1.25}


def daf_dnv(peso_t: float, local: str) -> float:
    """DAF da Tabela 16-1 (em ar, sem jack-up) pelo peso estático no gancho (t); abaixo de 3 t vale 3 t (nota 1)."""
    if peso_t <= 100:
        r = math.sqrt(100 / max(peso_t, 3.0))
        return {"Onshore": 1.10, "Inshore": 1.07 + 0.05 * r, "Offshore": 1.0 + 0.25 * r}[local]
    return next(v[LOCAIS.index(local)] for lim, v in DAF if peso_t <= lim)


def fatores(norma: str, peso_kN: float, local: str = "Offshore", skl: float = 1.0, manual=(2.0, 1.35, 2.0)) -> dict:
    """{'olhal': barras que chegam ao olhal, 'geral': demais, 'ponto': carga de projeto do olhal, 'texto'}."""
    if norma.startswith("API") and "abrigado" in norma:
        return {"olhal": 1.5, "geral": 1.15, "ponto": 1.5, "texto": "API RP 2A 5.4.2.3 (abrigado): 1,5 / 1,15"}
    if norma.startswith("API"):
        return {"olhal": 2.0, "geral": 1.35, "ponto": 2.0, "texto": "API RP 2A 5.4.2.3 (mar aberto): 2,0 / 1,35"}
    if norma == PACOTE:
        d = daf_dnv(max(peso_kN / G, 3.0), local)
        base = GAMA_F * d * skl
        return {"olhal": base * 1.15, "geral": base, "ponto": base * 1.30, "daf": d, "skl": skl,
                "texto": f"DNV-ST-N001 (LRFD): γf {GAMA_F:.2f} (16.8.2.4) × DAF {d:.2f} (Tab. 16-1, {local}) × SKL "
                         f"{skl:.2f}; γc pela distância ao olhal (1,00 / 1,15 / 1,30 — Tab. 16-5)"}
    if norma.startswith("DNV"):
        d = daf_dnv(max(peso_kN / G, 3.0), local)
        base = d * skl
        return {"olhal": base * 1.15, "geral": base, "ponto": base * 1.30, "daf": d, "skl": skl,
                "texto": f"DNV-ST-N001: DAF {d:.2f} (Tab. 16-1, {local}) × SKL {skl:.2f} × γc (1,30 olhal; "
                         "1,15 barras do olhal; 1,00 demais — Tab. 16-5)"}
    o, g, p = (float(x) for x in manual)
    return {"olhal": o, "geral": g, "ponto": p, "texto": f"fatores manuais: {o:g} / {g:g} / olhal {p:g}"}


def _projeto(m):
    from .projeto import Projeto
    import tempfile
    pasta = Path(tempfile.gettempdir()) / "openfrim-icamento"
    return Projeto(pasta / "icamento.$2k", pasta, m)


def _olhais(m, olhais) -> list[int]:
    """Olhais sem repetição (na ordem dada); erro claro para nó inexistente ou menos de 2 olhais."""
    unicos = list(dict.fromkeys(int(j) for j in olhais))
    faltam = [j for j in unicos if j not in m.juntas]
    if faltam:
        raise ValueError(f"olhal(is) {', '.join(map(str, faltam))} não é(são) nó(s) do modelo")
    if len(unicos) < 2:
        raise ValueError("escolha ao menos 2 olhais (pontos de içamento) diferentes")
    return unicos


def _eixo_alinhados(m, olhais: list[int]) -> int | None:
    """Olhais todos numa reta (2 olhais ou mais, alinhados): a estrutura gira em torno dela → GDL de rotação
    (3–5) a travar, o do eixo mais próximo da reta; None se não estão alinhados."""
    P = np.array([m.juntas[j] for j in olhais], float)
    d = P - P[0]
    tam = max(float(np.abs(d).max()), 1.0)
    if np.linalg.matrix_rank(d, tol=1e-6 * tam) > 1:
        return None
    eixo = d[int(np.argmax(np.linalg.norm(d, axis=1)))]
    return 3 + int(np.argmax(np.abs(eixo)))


def _estabilizar(m, olhais: list[int], centro) -> list[tuple[int, int]]:
    """(junta, GDL 0–5) a travar para tirar os giros de corpo rígido em torno do gancho (e da linha dos olhais)."""
    P = {j: np.asarray(m.juntas[j], float) for j in olhais}
    c = np.asarray(centro, float)
    melhor, escolha = 0.0, []
    for a, b in itertools.permutations(olhais, 2):
        for gb in (0, 1):
            linhas = [np.cross(P[a] - c, e) for e in np.eye(3)[:2]] + [np.cross(P[b] - c, np.eye(3)[gb])]
            det = abs(np.linalg.det(np.array(linhas)))
            if det > melhor * (1 + 1e-9):
                melhor, escolha = det, [(a, 0), (a, 1), (b, gb)]
    g = _eixo_alinhados(m, olhais)
    if g is not None:                               # olhais alinhados: gira também em torno da linha entre eles
        escolha.append((olhais[0], g))
    return escolha


def peso_e_cg(m, olhais: list[int], padroes: list[str], motor: str = "interno") -> tuple[float, np.ndarray]:
    """(W em N, CG em planta [x, y] mm): estrutura apoiada nos olhais (rótula; com 2 olhais, giro travado)."""
    from .modelador import definir_combinacao
    olhais = _olhais(m, olhais)
    w = copy.deepcopy(m)
    w.restricoes, w.atrito, w.chumbadores = {}, {}, {}
    for j in olhais:
        w.restricoes[j] = (True, True, True, False, False, False)
    g = _eixo_alinhados(w, olhais)
    if g is not None:                       # olhais alinhados: trava o giro em torno da linha deles
        r = list(w.restricoes[olhais[0]])
        r[g] = True
        w.restricoes[olhais[0]] = tuple(r)
    w.combos = {}
    definir_combinacao(w, "ICAM_PESO", [(p, 1.0) for p in padroes], aco=False)
    pj = _projeto(w)
    rod = pj.rodar("ICAM_PESO", "1a", motor)
    nome = {w.nome_junta(j): j for j in w.juntas}
    W, mom = 0.0, np.zeros(3)
    for d in pj.reacoes(rod):
        j = nome.get(str(d["Joint"]))
        if j is None:
            continue
        F = np.array([d["F1"], d["F2"], d["F3"]]) * 1e3
        M = np.array([d.get("M1", 0.0), d.get("M2", 0.0), d.get("M3", 0.0)]) * 1e6
        W += F[2]
        mom += np.cross(w.juntas[j], F) + M
    if W <= 0:
        raise ValueError("os padrões escolhidos não têm peso (carga para baixo)")
    return W, np.array([-mom[1] / W, mom[0] / W])


def altura_automatica(m, olhais, cg, angulo: float = 60.0) -> float:
    """h (mm) acima do olhal mais alto para a linga mais aberta ficar a `angulo` graus da horizontal."""
    from .icamento_geo import altura_por_angulo
    return altura_por_angulo([m.juntas[j] for j in olhais], cg, angulo)


def montar(m, olhais: list[int], padroes: list[str], norma: str, altura: float = 0.0, local: str = "Offshore",
           skl: float = 1.0, contingencia: float = 1.0, diametro: float = 40.0, lateral: float = 0.05,
           manual=(2.0, 1.35, 2.0), motor: str = "interno", linga: dict | None = None) -> tuple:
    """Modelo de içamento (cópia) → (modelo, resumo dict). linga = dados do elemento linga (nucleo/lingas: tipo,
    d, wll, mbl, EA, peso); sem ela, cabo de aço do diâmetro dado. O peso da linga não entra na análise."""
    from . import lingas as LG
    from .modelador import adicionar_barra, adicionar_no, definir_combinacao
    if not padroes:
        raise ValueError("escolha os padrões de carga que formam o peso içado")
    if altura < 0:
        raise ValueError("a altura do gancho acima do olhal mais alto tem de ser positiva (0 = automática)")
    olhais = _olhais(m, olhais)
    W, cg = peso_e_cg(m, olhais, padroes, motor)
    if _eixo_alinhados(m, olhais) is not None:      # todos numa reta: o CG tem de estar sob ela (senão a peça gira)
        A, B = (np.asarray(m.juntas[j], float)[:2] for j in (olhais[0], olhais[-1]))
        L = float(np.linalg.norm(B - A))
        (ux, uy), (vx, vy) = B - A, cg - A
        e = abs(float(ux * vy - uy * vx)) / L if L > 1e-9 else float(np.linalg.norm(cg - A))
        if e > max(10.0, 0.005 * L):
            raise ValueError(f"os olhais estão alinhados e o CG fica a {e:.0f} mm da linha deles: a peça gira ao ser "
                             "içada — escolha ao menos um olhal fora dessa linha")
    W *= contingencia
    h = altura or altura_automatica(m, olhais, cg)
    zmax = max(float(m.juntas[j][2]) for j in olhais)
    f = fatores(norma, W / 1e3, local, skl, manual)
    n = copy.deepcopy(m)
    n.restricoes, n.atrito, n.chumbadores = {}, {}, {}
    gancho = adicionar_no(n, float(cg[0]), float(cg[1]), zmax + h, tol=0.0)
    dados = LG.normalizar({"tipo": "cabo", "d": diametro, **(linga or {})})
    nome = LG.secao(n, dados, SECAO, com_peso=False)      # sem peso na análise: tiraria o gancho do CG (o peso
    lingas = []                                           # por metro fica nos dados, só informado)
    for j in olhais:                          # elemento linga: só tração (nucleo/cabos), pontas rotuladas
        b = adicionar_barra(n, gancho, j, nome)
        LG.definir(n, b, dados, nome, com_peso=False)
        lingas.append(b)
    n.restricoes[gancho] = (True,) * 6
    estab = _estabilizar(n, olhais, n.juntas[gancho])
    for j, g in estab:
        r = list(n.restricoes.get(j, (False,) * 6))
        r[g] = True
        n.restricoes[j] = tuple(r)
    for c in COMBOS.values():
        n.combos.pop(c, None)
    for c in n.combos.values():
        c["aco"] = None                       # no modelo de içamento só valem as combinações de içamento
    definir_combinacao(n, COMBOS["estatico"], [(p, contingencia) for p in padroes], aco=False)
    definir_combinacao(n, COMBOS["geral"], [(p, contingencia * f["geral"]) for p in padroes])
    definir_combinacao(n, COMBOS["olhal"], [(p, contingencia * f["olhal"]) for p in padroes])
    J = n.nome_junta
    n.verificacao.update({"IcNorma": norma, "IcOlhais": ";".join(J(j) for j in olhais), "IcGancho": J(gancho),
                          "IcLingas": ";".join(n.nome_barra(b) for b in lingas), "IcPonto": f"{f['ponto']:.4g}",
                          "IcLateral": f"{lateral:.4g}", "IcPeso": f"{W:.6g}", "IcFatores": f["texto"],
                          "IcEstab": ";".join(f"{J(j)}:{g}" for j, g in estab)})
    if "daf" in f:                            # DNV: DAF e SKL separados (manilha: carga estática sem DAF, 16.5.2.5)
        n.verificacao.update({"IcDAF": f"{f['daf']:.10g}", "IcSKL": f"{f['skl']:.4g}", "IcLocal": local})
    return n, {"W": W, "cg": cg, "h": h, "gancho": gancho, "lingas": lingas, "fatores": f}


def _rot(x) -> str:
    """Rótulo lido do .$2k (o leitor devolve 7.0 para '7')."""
    return str(int(x)) if isinstance(x, float) and x.is_integer() else str(x)


def config(m) -> dict | None:
    """Configuração do içamento gravada no modelo (None = não é modelo de içamento)."""
    v = getattr(m, "verificacao", {}) or {}
    if not v.get("IcOlhais"):
        return None
    jn = {m.nome_junta(j): j for j in m.juntas}
    fn = {m.nome_barra(f): f for f in m.barras}
    try:
        return {"norma": v.get("IcNorma", ""), "olhais": [jn[x] for x in _rot(v["IcOlhais"]).split(";")],
                "gancho": jn[_rot(v["IcGancho"])], "lingas": [fn[x] for x in _rot(v["IcLingas"]).split(";")],
                "ponto": float(v.get("IcPonto", 1.0)), "lateral": float(v.get("IcLateral", 0.0)),
                "fatores": v.get("IcFatores", ""),
                "estab": [jn[x.rsplit(":", 1)[0]] for x in str(v.get("IcEstab", "")).split(";") if x]}
    except (KeyError, ValueError):
        return None


def verificar(proj, motor: str = "interno", analise: str = "1a") -> dict:
    """Verificação das barras (norma do modelo) com ICAM_OLHAL nas barras ligadas aos olhais e ICAM_GERAL nas
    demais; forças nas lingas e nos olhais; resíduo da estabilização."""
    m = proj.sap
    cfg = config(m)
    if cfg is None:
        raise ValueError("este não é um modelo de içamento — gere-o em Análise › Içamento")
    rg = proj.verificar_aisc(analise, True, motor, combos=[COMBOS["geral"]])
    ro = proj.verificar_aisc(analise, True, motor, combos=[COMBOS["olhal"]])
    ol = set(cfg["olhais"])
    junto = {f for f, b in m.barras.items() if f not in cfg["lingas"] and (b["i"] in ol or b["j"] in ol)}
    barras = {f: (ro.get(f) if f in junto else rg.get(f)) for f in set(rg) | set(ro)}
    barras = {f: dict(r, combo=r["combo"] + (" (olhal)" if f in junto else "")) for f, r in barras.items() if r}
    lingas, W, resid = forcas_lingas(proj, cfg, analise, motor)
    avisos = []
    if W and resid > 0.01 * W:
        avisos.append(f"Estabilização com {resid / 1e3:.3g} kN ({100 * resid / W:.1f} % do peso): o gancho não está "
                      "sobre o CG — gere o modelo de novo depois de mudar cargas ou olhais")
    if cfg["norma"].startswith("DNV") and any(not 45 <= x["angulo"] <= 80 for x in lingas):
        avisos.append("DNV-ST-N001 16.2.6.2: linga fora de 45°–80° com a horizontal — o SKL tem de ser calculado "
                      "caso a caso")
    if any(x["F"] < 0 for x in lingas):
        avisos.append("Linga comprimida: o arranjo não funciona (gancho baixo demais ou olhais mal posicionados)")
    return {"barras": barras, "lingas": lingas, "W": W, "residuo": resid, "avisos": avisos, "fatores": cfg["fatores"],
            "olhal": sorted(junto)}


def forcas_lingas(proj, cfg: dict, analise: str = "1a", motor: str = "interno") -> tuple[list, float, float]:
    """(lingas, W no gancho em N, resíduo da estabilização em N) da combinação ICAM_ESTATICO: força de cada linga
    (N, > 0 tração), comprimento, ângulo com a horizontal, carga de projeto do olhal e força lateral."""
    m = proj.sap
    rod = proj.rodadas.get((COMBOS["estatico"], analise)) or proj.rodar(COMBOS["estatico"], analise, motor)
    esf = proj.esforcos(rod)
    gz = np.asarray(m.juntas[cfg["gancho"]], float)
    lingas = []
    for f, j in zip(cfg["lingas"], cfg["olhais"]):
        P = max((r["P"] for r in esf if r["Frame"] == f), default=0.0) * 1e3
        v = np.asarray(m.juntas[j], float) - gz
        L = float(np.linalg.norm(v))
        ang = math.degrees(math.asin(abs(v[2]) / L)) if L else 90.0
        lingas.append({"linga": f, "olhal": j, "L": L, "angulo": ang, "F": P, "F_proj": P * cfg["ponto"],
                       "lateral": P * cfg["lateral"]})
    nome = {m.nome_junta(j): j for j in m.juntas}
    W, resid = 0.0, 0.0
    for d in proj.reacoes(rod):
        j = nome.get(str(d["Joint"]))
        if j == cfg["gancho"]:
            W = d["F3"] * 1e3
        elif j in cfg["estab"]:
            resid = max(resid, math.hypot(d["F1"], d["F2"], d["F3"]) * 1e3)
    return lingas, W, resid


def tabela(res: dict, m) -> tuple:
    """Lingas e olhais; "Sling weight (kg)" = comprimento × peso por metro, só informativo (fora da análise)."""
    from .lingas import normalizar
    cols = ["Sling", "Lift point", "Length (mm)", "Angle (°)", "Static (kN)", "Design (kN)", "Lateral (kN)",
            "Sling weight (kg)"]
    kgm = {x["linga"]: normalizar((m.barras.get(x["linga"]) or {}).get("linga"))["peso"] for x in res["lingas"]}
    lin = [[m.nome_barra(x["linga"]), m.nome_junta(x["olhal"]), x["L"], x["angulo"], x["F"] / 1e3,
            x["F_proj"] / 1e3, x["lateral"] / 1e3, x["L"] / 1e3 * kgm[x["linga"]]] for x in res["lingas"]]
    return ("Lifting - Slings and Lift Points", cols, lin)


def olhais_sugeridos(m, tol: float = 1.0) -> list[int]:
    """Nós do nível mais alto nos 4 cantos em planta (extremos de ±x ±y) — ponto de partida para os olhais."""
    if not m.juntas:
        return []
    zmax = max(float(p[2]) for p in m.juntas.values())
    topo = {j: np.asarray(p, float) for j, p in m.juntas.items() if float(p[2]) >= zmax - tol}
    out = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        j = max(topo, key=lambda k: sx * topo[k][0] + sy * topo[k][1])
        if j not in out:
            out.append(j)
    return out


def padroes_peso(m) -> list[str]:
    """Padrões que formam o peso içado, por padrão: os permanentes (Dead/SuperDead) e os com peso próprio."""
    from .edicao.links_cargas import tipo_padrao
    return [n for n, p in m.padroes.items() if p.peso_proprio or tipo_padrao(p) in ("Dead", "Super Dead", "SuperDead")]
