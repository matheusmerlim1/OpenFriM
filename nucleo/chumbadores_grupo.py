"""Apoios que dividem o mesmo ressalto (24/dez, pedido "ressalto único para o pilar treliçado, 1 chumbador por
montante: verificar também como grupo — cones sobrepostos"). Unidades: N, mm.

Campo "grupo" do chumbador (texto; "" = sozinho): os apoios com o mesmo grupo e ligação "ressalto" ficam no mesmo
ressalto (bx × by × hp sobre a laje, os dados de concreto e de chumbador do primeiro apoio do grupo); a posição de
cada chumbador no ressalto é a do seu apoio (posições em volta da barra + ex, ey). Além da verificação de cada apoio,
o grupo é verificado pelo ACI 318-19 Cap. 17 como um só, em cada combinação que todos os apoios têm:
- forças de cada apoio como na verificação dele (nucleo/chumbadores_aci.forcas), somadas no grupo;
- cone do grupo (17.6.2): ANc dos chumbadores tracionados no ressalto comum, ψec,N pela excentricidade das trações,
  hef' de peça estreita pelas bordas do grupo; ruptura lateral de cada chumbador;
- borda ao corte (17.7.2, todo o corte do grupo para cada face, fila perto e fila longe) e pryout (17.7.3) com a
  soma dos cortes;
- aço e arrancamento por chumbador, iguais aos de cada apoio.
A razão de cada apoio do grupo é a maior entre a dele e a do grupo (resultado em r["grupo"]; r["por_grupo"] quando o
grupo governa). Arquivo sem grupo: tudo como antes."""
from __future__ import annotations

import numpy as np

from nucleo import chumbadores_aci as A
from nucleo import chumbadores_geom as G


def grupos(chs: dict) -> dict:
    """{nome do grupo: [juntas]} dos grupos com 2 ou mais apoios em ressalto (ordem das juntas)."""
    out: dict = {}
    for j, ch in sorted(chs.items()):
        g = str(ch.get("grupo") or "").strip()
        if g and G.ressalto(ch):
            out.setdefault(g, []).append(j)
    return {g: js for g, js in out.items() if len(js) > 1}


def posicoes_grupo(chs: list[dict]) -> np.ndarray:
    """(n, 2) posições (mm) de todos os chumbadores do grupo em relação ao centro do ressalto comum."""
    return np.vstack([G.posicoes(c) + G.excentricidade(c) for c in chs])


def ch_grupo(chs: list[dict]) -> dict:
    """Chumbador "do grupo": o do 1º apoio com as posições de todos (pontos) e o ressalto centrado (ex = ey = 0)."""
    P = posicoes_grupo(chs)
    return {**chs[0], "pontos": P.tolist(), "n": len(P), "ex": 0.0, "ey": 0.0, "n_auto": False}


def forcas_grupo(chs: list[dict], Rs: list) -> dict:
    """Forças do grupo: as de cada apoio (reação × fator, Rs na ordem de chs), juntas nas posições do ressalto."""
    fs = [A.forcas(c, R) for c, R in zip(chs, Rs)]
    P = posicoes_grupo(chs)
    T = np.concatenate([f["T"] for f in fs])
    V = np.concatenate([f["V"] for f in fs])
    return {"P": P, "T": T, "V": V, "Nua": float(T.sum()), "Vua": float(V.sum()), "sem_braco": []}


def verificar(chs: list[dict], cargas: list[list]) -> dict:
    """Envoltória do grupo: cargas[i] = [(combo, R, fator)] do apoio i; só as combinações de todos os apoios."""
    por = [{c: (R, fat) for c, R, fat in cg} for cg in cargas]
    comuns = [c for c, _, _ in cargas[0] if all(c in p for p in por)]
    gch = ch_grupo(chs)
    pior = None
    for combo in comuns:
        Rs = [[p[combo][1] * x for x in p[combo][0]] for p in por]
        f = forcas_grupo(chs, Rs)
        r = A.razoes(gch, f)
        k, v = max(((k, v) for k, v in r.items() if v is not None), key=lambda kv: kv[1], default=("cone", 0.0))
        if pior is None or v > pior["razao"]:
            pior = {"combo": combo, "Nua": f["Nua"], "Vua": f["Vua"], "razoes": r, "governa": k, "razao": v,
                    "Rs": Rs}
    return pior or {"combo": "–", "Nua": 0.0, "Vua": 0.0, "razoes": {}, "governa": None, "razao": 0.0, "Rs": []}


def aplicar(out: list[dict], chs: dict) -> None:
    """Verifica os grupos e junta o resultado aos apoios de out (no lugar): r["grupo"] e a razão adotada = a maior
    entre a do apoio e a do grupo (a do apoio sozinho fica em razao_apoio, governa_apoio e combo_apoio). Só genérico
    (ACI 318-19); produto de catálogo fica só com a do apoio."""
    por_junta = {r["junta"]: r for r in out}
    for nome, js in grupos(chs).items():
        rs = [por_junta.get(j) for j in js]
        if any(r is None or r["ch"].get("produto") or r.get("cargas") is None for r in rs):
            continue
        chs_g = [r["ch"] for r in rs]
        g = verificar(chs_g, [r["cargas"] for r in rs])
        g.update(nome=nome, juntas=[r["nome"] for r in rs], ch=ch_grupo(chs_g))
        for r in rs:
            r["grupo"] = g
            r["razao_apoio"], r["governa_apoio"], r["combo_apoio"] = r["razao"], r["governa"], r["combo"]
            if g["razao"] > r["razao"]:
                r.update(razao=g["razao"], governa=g["governa"], por_grupo=True)


def governante(r: dict) -> dict:
    """O que governa o apoio r de resultados() — a verificação dele ou a do grupo: {combo, fator, Nua, Vua (N, do
    apoio na combinação), razoes, razao, governa, grupo (nome ou None)}. É o que vai na linha do quadro."""
    if not r.get("por_grupo"):
        return {"combo": r["combo"], "fator": r["fator"], "Nua": r["Nua"], "Vua": r["Vua"], "razoes": r["razoes"],
                "razao": r["razao"], "governa": r["governa"], "grupo": None}
    g = r["grupo"]
    i = g["juntas"].index(r["nome"])
    f = A.forcas(r["ch"], g["Rs"][i])
    fat = next((fa for c, _, fa in r.get("cargas") or [] if c == g["combo"]), r["fator"])
    return {"combo": g["combo"], "fator": fat, "Nua": f["Nua"], "Vua": f["Vua"], "razoes": g["razoes"],
            "razao": g["razao"], "governa": g["governa"], "grupo": g["nome"]}
