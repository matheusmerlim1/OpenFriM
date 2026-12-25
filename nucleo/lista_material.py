"""Lista de material do modelo, como a lista de corte de soldagem (Cut list / Weldment cut list) do SOLIDWORKS.

Itens (dicionários, unidades internas: mm, kg, m²), agrupando peças iguais como os itens da lista de corte do SW:
- perfis: mesma seção, material e comprimento de corte (tolerância TOL = 1 mm) — quantidade, comprimento, massa e
  área de pintura (perímetro externo da seção × comprimento; tubo redondo = π·D);
- chapas (áreas de casca com rigidez: membrana, placa, casca — os reforços também) e tampas de extremidade: mesma
  espessura, material e área da face;
- cordões de solda (perna e comprimento), lingas, chumbadores, abraçadeiras e sapatas, por quantidade.

Comprimento de corte = de nó a nó (o eixo da barra, o mesmo do peso próprio da análise). Trechos alinhados da mesma
seção, ligados num nó onde só os dois chegam com essa seção, viram uma peça só (juntar=True), como a linha única do
esboço que a análise divide nos cruzamentos. A massa é γ·V/g, a mesma conta do peso próprio (nucleo.sap.
mastan_cargas): a soma da lista = peso próprio / g (sem o modificador de peso WMod da seção).

Textos em português; a tabela para a tela/Excel (com o idioma e o separador decimal) está em
nucleo/lista_material_tabela.py."""
from __future__ import annotations

import math

import numpy as np

G = 9.80665                            # m/s²: kg = N / g
TOL = 1.0                              # mm: comprimentos de corte iguais a menos disto são o mesmo item
TOL_AREA = 100.0                       # mm²: chapas com a mesma área a menos disto (0,0001 m²) são o mesmo item
REDONDOS = ("Pipe", "Circle")
NOMES_FORMA = {"Pipe": "Tubo", "Box/Tube": "Tubo retangular", "Channel": "Perfil U", "Angle": "Cantoneira",
               "Double Angle": "Dupla cantoneira", "Circle": "Barra redonda", "Rectangular": "Barra chata",
               "Tee": "Perfil T"}
ORDEM_TIPO = {"perfil": 0, "chapa": 1, "solda": 2, "acessorio": 3}


# ---- material e seção ------------------------------------------------------------------------------------------
def nome_material(m, mat: str) -> str:
    """Nome com a norma: "A36" → "ASTM A36" (biblioteca própria), "origem" da biblioteca do SW, senão o do modelo."""
    d = (m.materiais or {}).get(mat) or {}
    if d.get("origem"):
        return str(d["origem"]).split("›")[-1].strip()
    from nucleo.materiais import PROPRIOS
    for p in PROPRIOS:
        if p.extra.get("sap") == mat:
            return p.nome
    return str(mat or "")


def gama(m, mat: str) -> float:
    """Peso específico (N/mm³) — o mesmo do peso próprio da análise."""
    return float(((m.materiais or {}).get(mat) or {}).get("gama", 0.0) or 0.0)


def _perimetro(P) -> float:
    P = np.asarray(P, float)
    return float(np.linalg.norm(np.roll(P, -1, axis=0) - P, axis=1).sum())


def perimetro_externo(s: dict) -> float:
    """Perímetro de pintura (mm): soma dos contornos externos (furos de tubo/caixão não entram); redondo = π·D."""
    sh = str(s.get("Shape", ""))
    if sh in REDONDOS:
        D = float(s.get("t3", 0) or 0) or float(s.get("t2", 0) or 0)
        if D > 0:
            return math.pi * D
    from nucleo.perfil_3d import aneis
    from nucleo.perfil_composto import sinais
    rs = aneis(s)
    return sum(_perimetro(r) for r, k in zip(rs, sinais(rs)) if k > 0)


def _vertical(d) -> str:
    """"Pilar" (vertical), "Viga" (horizontal) ou "Diagonal"."""
    u = np.asarray(d, float) / (np.linalg.norm(d) or 1.0)
    if abs(u[2]) > 0.999:
        return "Pilar"
    if abs(u[2]) < 0.017:
        return "Viga"
    return "Diagonal"


def nome_peca(s: dict, direcao, papel: str | None = None, cabo: bool = False) -> str:
    """Nome legível da peça (português): papel do andaime, Cabo, Tubo, Perfil U… ou Viga/Pilar/Diagonal (perfil I)."""
    if papel:
        from nucleo.diagnostico_papeis import nome
        return nome(papel)[0].capitalize()
    if cabo:
        return "Cabo"
    return NOMES_FORMA.get(str(s.get("Shape", ""))) or _vertical(direcao)


# ---- peças (barras juntadas) -----------------------------------------------------------------------------------
def _comprimento(m, f) -> float:
    b = m.barras[f]
    return float(np.linalg.norm(np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)))


def _direcao(m, f) -> np.ndarray:
    b = m.barras[f]
    d = np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)
    return d / (np.linalg.norm(d) or 1.0)


def barras_de_perfil(m) -> list:
    """Barras que são perfil (com seção no modelo; lingas e cintas são itens próprios)."""
    return [f for f, b in sorted(m.barras.items())
            if b.get("secao") in m.secoes and not b.get("linga") and not b.get("cinta")]


def pecas(m, juntar: bool = True) -> list[list[int]]:
    """Grupos de barras que formam uma peça: trechos alinhados da mesma seção e ângulo, num nó onde só os dois
    chegam com essa seção (juntar=False: cada barra é uma peça)."""
    fs = barras_de_perfil(m)
    pai = {f: f for f in fs}

    def raiz(f):
        while pai[f] != f:
            pai[f] = pai[pai[f]]
            f = pai[f]
        return f
    if juntar:
        por_no: dict = {}
        for f in fs:
            b = m.barras[f]
            for n in (b["i"], b["j"]):
                por_no.setdefault((n, b["secao"]), []).append(f)
        for (_, _), par in por_no.items():
            if len(par) != 2 or par[0] == par[1]:
                continue
            a, c = par
            if (abs(float(_direcao(m, a) @ _direcao(m, c))) > 0.99999
                    and float(m.barras[a].get("ang", 0) or 0) == float(m.barras[c].get("ang", 0) or 0)
                    and bool(m.barras[a].get("cabo")) == bool(m.barras[c].get("cabo"))):
                pai[raiz(a)] = raiz(c)
    grupos: dict = {}
    for f in fs:
        grupos.setdefault(raiz(f), []).append(f)
    return list(grupos.values())


def _papeis(m) -> dict:
    """{barra: papel} dos tubos das features de andaime/contraventamento (vazio sem elas: tubo solto é "Tubo")."""
    try:
        from nucleo.esboco import esboco_do_modelo
        from nucleo import trelica3d as T3
        if not T3.lista(esboco_do_modelo(m)):
            return {}
        from nucleo.memoria_andaime import papeis
        return papeis(m)
    except (KeyError, ValueError, IndexError, AttributeError, TypeError):
        return {}


def _agrupar(lst: list[dict], chave, valor, tol: float) -> list[dict]:
    """Junta os itens da mesma chave cujo valor difere menos de tol do 1º do grupo (somando a quantidade)."""
    out = []
    lst = sorted(lst, key=lambda it: (chave(it), valor(it)))
    for it in lst:
        u = out[-1] if out else None
        if u is not None and chave(u) == chave(it) and abs(valor(it) - valor(u)) <= tol:
            u["qtd"] += it["qtd"]
            u["barras"] += it.get("barras", [])
        else:
            out.append(dict(it, barras=list(it.get("barras", []))))
    return out


def itens_perfis(m, juntar: bool = True) -> list[dict]:
    pap = _papeis(m)
    soltos = []
    for g in pecas(m, juntar):
        b = m.barras[g[0]]
        s = m.secoes[b["secao"]]
        mat = str(s.get("Material", ""))
        L = sum(_comprimento(m, f) for f in g)
        A = float(s.get("Area", 0.0) or 0.0)
        soltos.append({"tipo": "perfil", "secao": b["secao"], "perfil": str(s.get("Perfil") or b["secao"]),
                       "forma": str(s.get("Shape", "")), "t3": float(s.get("t3", 0) or 0),
                       "tw": float(s.get("tw", 0) or 0), "material": nome_material(m, mat),
                       "nome": nome_peca(s, _direcao(m, g[0]), pap.get(g[0]), bool(b.get("cabo"))),
                       "qtd": 1, "L": L, "massa": gama(m, mat) * A * L / G, "area": perimetro_externo(s) * L / 1e6,
                       "barras": list(g)})
    return _agrupar(soltos, lambda it: (it["secao"], it["nome"]), lambda it: it["L"], TOL)


def _chapa(nome, esp, mat_modelo, m, area_mm2, extra=None) -> dict:
    return {"tipo": "chapa", "nome": nome, "esp": float(esp), "material": nome_material(m, mat_modelo),
            "qtd": 1, "L": None, "area_face": area_mm2, "massa": gama(m, mat_modelo) * area_mm2 * esp / G,
            "area": area_mm2 / 1e6, **(extra or {})}


def itens_chapas(m) -> list[dict]:
    """Áreas de casca com rigidez (chapas e reforços) e tampas de extremidade."""
    from nucleo import areas as AR
    soltos = []
    for k, a in sorted((getattr(m, "areas", None) or {}).items()):
        s = (getattr(m, "secoes_area", None) or {}).get(a.get("secao")) or {}
        if s.get("tipo") not in AR.COM_RIGIDEZ or float(s.get("espessura", 0) or 0) <= 0:
            continue
        nome = "Reforço" if a.get("reforco") else "Chapa"
        soltos.append(_chapa(nome, s["espessura"], s.get("Material", ""), m, AR.area_poligono(AR.cantos(m, k))))
    from nucleo import acessorios as AC
    for a in AC.lista(getattr(m, "esboco", None) or {}):
        if a.get("tipo") != "tampa":
            continue
        try:
            f = a["barras"][0]
            anel, _ = AC._anel_externo(m, f)
            soltos.append(_chapa("Tampa de extremidade", a["espessura"], m.secoes[m.barras[f]["secao"]]["Material"],
                                 m, AC._area_anel(anel)))
        except (KeyError, ValueError, IndexError, ZeroDivisionError):
            continue
    return _agrupar(soltos, lambda it: (it["nome"], it["esp"], it["material"]), lambda it: it["area_face"], TOL_AREA)


def itens_soldas(m) -> list[dict]:
    from nucleo import acessorios as AC
    soltos = []
    for s in AC.lista_soldas(m):
        f = s["barras"][0]
        mat = m.secoes[m.barras[f]["secao"]]["Material"]
        soltos.append({"tipo": "solda", "nome": "Cordão de solda", "perna": float(s["perna"]),
                       "material": nome_material(m, mat), "qtd": 1, "L": float(s["comprimento"]),
                       "massa": float(s["massa"]), "area": None})
    return _agrupar(soltos, lambda it: (it["perna"], it["material"]), lambda it: it["L"], TOL)


def _acessorio(nome, espec, qtd, L=None, massa=None) -> dict:
    return {"tipo": "acessorio", "nome": nome, "espec": espec, "qtd": qtd, "L": L, "massa": massa, "area": None}


def itens_acessorios(m) -> list[dict]:
    """Lingas, chumbadores, abraçadeiras e sapatas (o que o modelo tiver), por quantidade."""
    out = []
    lingas = [f for f, b in sorted(m.barras.items()) if b.get("linga")]
    if lingas:
        from nucleo import lingas as LG
        sol = []
        for f in lingas:
            d = LG.normalizar(m.barras[f]["linga"])
            sol.append(dict(_acessorio("Linga", (LG.TIPOS[d["tipo"]]["nome"], d["d"]), 1, _comprimento(m, f),
                                       LG.peso_kg(m, f)), chave=(d["tipo"], d["d"])))
        out += _agrupar(sol, lambda it: it["chave"], lambda it: it["L"], TOL)
    chs: dict = {}
    if getattr(m, "chumbadores", None):
        from nucleo import chumbadores as CH
        for j, ch in sorted(m.chumbadores.items()):
            try:
                txt = CH._texto(ch).split(" × ", 1)[-1]
                chs[txt] = chs.get(txt, 0) + CH.n_chumbadores(ch)
            except (KeyError, ValueError, TypeError):
                continue
    out += [_acessorio("Chumbador", txt, n) for txt, n in chs.items()]
    if any(str(s.get("Shape")) == "Pipe" for s in m.secoes.values()):
        try:
            from nucleo import abracadeiras as AB
            n: dict = {}
            for ab in AB.abracadeiras(m):
                n[ab["tipo"]] = n.get(ab["tipo"], 0) + 1
            out += [_acessorio("Abraçadeira", AB.TIPOS.get(k, k), q) for k, q in sorted(n.items())]
        except (KeyError, ValueError, IndexError, AttributeError, TypeError):
            pass
    sps: dict = {}
    for j, s in sorted((getattr(m, "sapatas", None) or {}).items()):
        k = (float(s.get("A", 0)), float(s.get("B", 0)), float(s.get("h", 0)), float(s.get("fck", 0)))
        sps[k] = sps.get(k, 0) + 1
    out += [_acessorio("Sapata de concreto", k, q) for k, q in sps.items()]
    return out


# ---- lista completa --------------------------------------------------------------------------------------------
def _vezes(v, q):
    return None if v is None else v * q


def lista(m, juntar: bool = True) -> dict:
    """{"itens": [...], "totais": {...}, "por_perfil": [...]}: itens numerados (1, 2, …) na ordem perfis → chapas →
    soldas → acessórios; em cada item os valores unitários e os totais (× quantidade)."""
    its = itens_perfis(m, juntar) + itens_chapas(m) + itens_soldas(m) + itens_acessorios(m)
    for k, it in enumerate(its, 1):
        it["item"] = k
        it["comprimento_total"] = _vezes(it["L"], it["qtd"])
        it["massa_total"] = _vezes(it["massa"], it["qtd"])
        it["area_total"] = _vezes(it["area"], it["qtd"])
    por: dict = {}
    for it in its:
        if it["tipo"] != "perfil":
            continue
        p = por.setdefault((it["perfil"], it["material"]), {"perfil": it["perfil"], "material": it["material"],
                                                            "qtd": 0, "L": 0.0, "massa": 0.0, "area": 0.0})
        p["qtd"] += it["qtd"]
        p["L"] += it["comprimento_total"]
        p["massa"] += it["massa_total"]
        p["area"] += it["area_total"]
    tot = {"massa": sum(it["massa_total"] or 0.0 for it in its), "area": sum(it["area_total"] or 0.0 for it in its),
           "qtd_perfis": sum(it["qtd"] for it in its if it["tipo"] == "perfil"),
           "comprimento_perfis": sum(it["comprimento_total"] for it in its if it["tipo"] == "perfil")}
    return {"itens": its, "totais": tot, "por_perfil": sorted(por.values(), key=lambda p: (p["perfil"], p["material"]))}
