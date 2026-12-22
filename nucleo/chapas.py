"""Chapas: o "Ressalto extrudado" do SOLIDWORKS aplicado a um esboço — regiões fechadas × espessura.

Definição (``e["chapas"]``, gravada com o esboço):
    {"nome": "Chapa1", "esboco": "Esboço2", "regioes": None (= as do padrão) ou [índices],
     "espessura": 9.5 (mm), "direcao": "cego" | "medio", "inverter": False, "material": "A36",
     "tipo": "casca" | "membrana" | "placa", "malha": 0 (mm; 0 = o tamanho geral do modelo),
     "ligacao": "soldada" (nós comuns com as vigas) | "rotulada" (só translações: gira livre na borda)}

- Cego: o sólido vai do plano do esboço até a espessura, para o lado da normal (ou o contrário, com inverter);
  Plano médio: metade para cada lado — como no SOLIDWORKS.
- Na análise a chapa é uma área de casca NO PLANO DO ESBOÇO (onde estão as linhas das vigas desenhadas no mesmo
  plano), com a espessura dada — a casca não sai do eixo das vigas por causa do lado da extrusão (como o SAP2000
  sem deslocamento de casca). O sólido desenhado na vista mostra a posição de verdade.
- ``reconstruir`` refaz as áreas de cada chapa a partir do esboço (ao sair do esboço, ao editar a chapa): as áreas
  marcadas com "chapa" são trocadas e as cargas de área delas passam para as novas.
"""
from __future__ import annotations

import numpy as np

from . import areas as AR
from .esboco_modelo import esbocos as ES
from .regioes_esboco import padrao, regioes, segmentos

DIRECOES = {"cego": "Cego", "medio": "Plano médio"}
TIPOS = dict(AR.TIPOS)              # na análise: só carga (None), diafragma, corpo rígido, membrana, placa, casca
LIGACOES = {"soldada": "Soldada (transmite momento)", "rotulada": "Rotulada na borda (só forças)"}


def lista(e: dict) -> list[dict]:
    return e.setdefault("chapas", [])


def nova(e: dict, esboco: str, espessura: float, material: str, direcao: str = "cego", inverter: bool = False,
         tipo: str = "casca", regioes_sel=None, malha: float = 0.0, ligacao: str = "soldada",
         t: int | None = None, barras=None, carga: dict | None = None) -> dict:
    """Chapa / Área nova: de um esboço (esboco) ou de barras (barras, esboco None); carga = {"padrao", "dir", "q"}
    (q em N/mm²) opcional, refeita nas áreas a cada reconstruir."""
    if not espessura > 0:
        raise ValueError("a espessura da chapa tem de ser maior que zero")
    if direcao not in DIRECOES or tipo not in TIPOS or ligacao not in LIGACOES:
        raise ValueError("direção ou tipo de chapa inválido")
    n = 1 + max((int(c["nome"][5:]) for c in lista(e) if c["nome"][5:].isdigit()), default=0)
    c = {"nome": f"Chapa{n}", "esboco": esboco, "regioes": None if regioes_sel is None else list(regioes_sel),
         "espessura": float(espessura), "direcao": direcao, "inverter": bool(inverter), "material": material,
         "tipo": tipo, "malha": float(malha or 0.0), "ligacao": ligacao, **({"t": t} if t else {}),
         **({"barras": [int(f) for f in barras]} if barras else {}), **({"carga": dict(carga)} if carga else {})}
    lista(e).append(c)
    return c


def plano_da(m, c: dict):
    if c.get("barras"):
        from .chapa_barras import plano_das_barras
        return plano_das_barras(m, c["barras"])
    from .esboco import planos_do_modelo
    nome = ES.plano_de(m.esboco, c["esboco"])
    return next((p for p in planos_do_modelo(m) if p.nome == nome), None)


def regioes_da(m, c: dict, todas: bool = False) -> tuple[object, list[dict]]:
    """(plano, regiões 2D usadas pela chapa) — todas=True: todas as do esboço (para escolher)."""
    p = plano_da(m, c)
    if p is None:
        return None, []
    if c.get("barras"):
        from .chapa_barras import segmentos as seg_barras
        rs = regioes(seg_barras(m, c["barras"], p))
    else:
        rs = regioes(segmentos(m.esboco, p, lambda o: o.get("esboco") == c["esboco"]))
    if todas:
        return p, rs
    sel = padrao(rs) if c.get("regioes") is None else [k for k in c["regioes"] if k < len(rs)]
    rs = [dict(rs[k]) for k in sel]
    if c.get("cortes") or c.get("furos_assist") or c.get("chanfros") or c.get("furos_esboco"):   # Corte, Furo, Chanfro
        from .chapa_recursos import aplicar
        rs, _ = aplicar(m, c, p, rs)
    return p, rs


def faixa(c: dict) -> tuple[float, float]:
    """(de, até) ao longo da normal do plano do esboço."""
    t = float(c["espessura"])
    if c.get("direcao") == "medio":
        return -t / 2, t / 2
    return (-t, 0.0) if c.get("inverter") else (0.0, t)


def solido(m, c: dict) -> list[dict]:
    """Prismas da chapa para desenhar/escolher face: [{"base": anel 3D, "furos": [...], "n": normal, "de", "ate"}]."""
    p, rs = regioes_da(m, c)
    if p is None:
        return []
    de, ate = faixa(c)
    return [{"anel": np.array([p.para_3d(q) for q in r["anel"]]),
             "furos": [np.array([p.para_3d(q) for q in f]) for f in r["furos"]],
             "n": p.normal, "de": de, "ate": ate} for r in rs]


def faces(m, c: dict) -> list[dict]:
    """Faces planas da chapa (para esboço na face): [{"nome", "origem", "normal", "anel" 3D}] — de cima, de baixo e
    as laterais de cada lado do contorno."""
    out = []
    for k, s in enumerate(solido(m, c)):
        n = np.asarray(s["n"], float)
        for nome, d, sinal in (("de cima", s["ate"], 1.0), ("de baixo", s["de"], -1.0)):
            out.append({"nome": f"{c['nome']} — face {nome}" + (f" ({k + 1})" if k else ""),
                        "origem": s["anel"][0] + n * d, "normal": n * sinal, "anel": s["anel"] + n * d,
                        "furos": [f + n * d for f in s["furos"]]})
        A = s["anel"]
        for i in range(len(A)):
            a, b = A[i], A[(i + 1) % len(A)]
            lado = np.cross(b - a, n)
            if np.linalg.norm(lado) < 1e-9:
                continue
            out.append({"nome": f"{c['nome']} — face lateral {i + 1}", "origem": a + n * s["de"],
                        "normal": lado / np.linalg.norm(lado),
                        "anel": np.array([a + n * s["de"], b + n * s["de"], b + n * s["ate"], a + n * s["ate"]])})
    return out


def secao(m, c: dict) -> str:
    """Seção de área da chapa (uma por espessura × material × tipo)."""
    from .modelador import definir_secao_area
    if c["tipo"] not in AR.COM_RIGIDEZ:                  # só carga / diafragma / corpo: sem espessura na análise
        nome = f"AREA-{c['tipo']}"
        if m.secoes_area.get(nome, {}).get("tipo") != c["tipo"]:
            definir_secao_area(m, nome, c["tipo"])
        return nome
    nome = f"CH{c['espessura']:g}-{c['material']}" + ("" if c["tipo"] == "casca" else f"-{c['tipo']}")
    s = m.secoes_area.get(nome)
    if s is None or s.get("tipo") != c["tipo"] or abs(float(s.get("espessura", 0)) - c["espessura"]) > 1e-9:
        definir_secao_area(m, nome, c["tipo"], c["material"], c["espessura"])
    return nome


def _no(m, p, tol=1.0) -> int:
    from .modelador import adicionar_no
    for j, q in m.juntas.items():
        if np.linalg.norm(np.asarray(q, float) - p) <= tol:
            return j
    return adicionar_no(m, *[float(x) for x in p])


def reconstruir(m, nome: str | None = None) -> dict:
    """Refaz as áreas das chapas (todas ou só a dada) a partir do esboço. Devolve {chapa: [áreas]}."""
    from .modelador import remover_area
    out = {}
    for c in lista(m.esboco):
        if nome is not None and c["nome"] != nome:
            continue
        velhas = sorted(k for k, a in m.areas.items() if a.get("chapa") == c["nome"])
        cargas = {pn: [x for x in getattr(pd, "areas", []) if x.area in velhas] for pn, pd in m.padroes.items()}
        for k in velhas:
            remover_area(m, k, chapa=False)
        p, rs = regioes_da(m, c)
        sec = secao(m, c)
        novas = []
        for r in rs:
            nos = [_no(m, p.para_3d(q)) for q in r["anel"]]
            nos = [j for i, j in enumerate(nos) if j != nos[i - 1]]
            if len(nos) < 3:
                continue
            k = 1 + max(m.areas, default=0)
            m.areas[k] = {"nos": nos, "secao": sec, "chapa": c["nome"], "malha": float(c.get("malha") or 0.0),
                          "furos": [[p.para_3d(q).tolist() for q in f] for f in r["furos"]]}
            AR.plano(AR.cantos(m, k))
            novas.append(k)
        cg = c.get("carga")
        if cg and cg.get("padrao"):                       # carga de área da definição: refeita aqui
            cargas.pop(cg["padrao"], None)
            if cg["padrao"] not in m.padroes:
                from .sap.modelo_sap import Padrao
                m.padroes[cg["padrao"]] = Padrao(cg["padrao"])
            from .edicao.areas import carga_area
            for k in novas:
                carga_area(m, cg["padrao"], k, cg["dir"], float(cg["q"]))
        for pn, lst in cargas.items():                   # cargas de área: vão para as áreas novas da chapa
            unicas = {(tuple(np.round(x.direcao, 9)), x.q): x for x in lst}.values()
            for x in unicas:
                for k in novas:
                    m.padroes[pn].areas.append(AR.CargaArea(k, x.direcao, x.q))
        out[c["nome"]] = novas
    return out


def remover(m, nome: str) -> None:
    from .modelador import remover_area
    for k in [k for k, a in m.areas.items() if a.get("chapa") == nome]:
        remover_area(m, k, chapa=False)
    m.esboco["chapas"] = [c for c in lista(m.esboco) if c["nome"] != nome]


def area_removida(m, a: dict) -> None:
    """Área de uma chapa removida pelo usuário: a região dela sai da seleção da chapa (c["regioes"]; [] = nenhuma,
    a chapa fica sem área), para o reconstruir (ao reabrir o .$2k, ao sair do esboço) não a recriar (22/dez).
    Região que ainda tem outra área da chapa (cortada em pedaços) continua escolhida."""
    from .chapa_recursos import _no_anel
    from .regioes_esboco import _interior
    c = next((x for x in lista(m.esboco) if x["nome"] == a.get("chapa")), None)
    p, todas = regioes_da(m, c, todas=True) if c is not None else (None, [])
    if p is None:
        return
    sel = padrao(todas) if c.get("regioes") is None else [k for k in c["regioes"] if k < len(todas)]

    def regiao(nos):
        q = np.array([p.para_2d(np.asarray(m.juntas[j], float)) for j in nos if j in m.juntas])
        if len(q) < 3:
            return None
        if float((q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum()) < 0:
            q = q[::-1]                                   # anti-horário (_interior anda para a esquerda do lado)
        x = _interior({"anel": q, "furos": []})
        return next((k for k in sel if _no_anel(x, todas[k])), None)
    k = regiao(a["nos"])
    if k is None or any(regiao(b["nos"]) == k for b in m.areas.values() if b.get("chapa") == c["nome"]):
        return
    c["regioes"] = [x for x in sel if x != k]


def malha_solido(m, c: dict | None = None, prismas: list | None = None) -> tuple[np.ndarray, list[int]]:
    """Sólido da chapa para a vista (pontos, faces no formato do pyvista): tampas de cima e de baixo (polígono com
    furos, em quadriláteros) e as paredes de cada lado do contorno e dos furos."""
    from .malha_poligono import malha_2d
    from .areas import plano as plano_area
    pts, faces = [], []
    for s in (prismas if prismas is not None else solido(m, c)):
        A, n = s["anel"], np.asarray(s["n"], float)
        o, e1, e2, _ = plano_area(A)
        B = np.array([e1, e2]).T
        tam = float(np.ptp((A - o) @ B, axis=0).max())
        XY, quads, _ = malha_2d((A - o) @ B, [(f - o) @ B for f in s["furos"]], tamanho=tam / 1.5)
        base = o + XY @ B.T
        for d in (s["de"], s["ate"]):
            k0 = len(pts)
            pts += list(base + n * d)
            for q in quads:
                faces += [4, *(k0 + i for i in q)]
        for anel in [A] + list(s["furos"]):
            for i in range(len(anel)):
                a, b = anel[i], anel[(i + 1) % len(anel)]
                k0 = len(pts)
                pts += [a + n * s["de"], b + n * s["de"], b + n * s["ate"], a + n * s["ate"]]
                faces += [4, k0, k0 + 1, k0 + 2, k0 + 3]
    return (np.array(pts) if pts else np.zeros((0, 3))), faces
