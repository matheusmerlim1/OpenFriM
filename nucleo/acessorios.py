"""Acessórios de soldagem dos perfis, como nos Weldments do SOLIDWORKS: Tampa de extremidade (End cap), Reforço
(Gusset) e Cordão de solda (Weld bead). Guardados no esboço do modelo (e["acessorios"]).

- Tampa: chapa no fim da barra com o contorno de fora do perfil; espessura, para fora ou para dentro, recuo. Na análise
  entra o peso dela no nó da ponta.
- Reforço: chapa no canto entre duas barras que chegam ao mesmo nó, no plano delas; pernas d1 e d2 medidas da face
  do outro perfil, forma triangular/poligonal/curva, chanfro do canto, posição na seção (nucleo.reforco). Na
  análise é uma área de casca (triângulo nó–barra–barra) que se liga às duas barras.
- Cordão de solda: no encontro do nó, em volta da ponta da 2ª barra (contorno de fora do perfil); perna (garganta =
  0,707 × perna). Lista de soldas com comprimento e massa; na análise entra o peso no nó."""
from __future__ import annotations

import numpy as np

TIPOS = {"tampa": "Tampa de extremidade", "reforco": "Reforço", "solda": "Cordão de solda"}


def lista(e: dict) -> list[dict]:
    return e.setdefault("acessorios", [])


def _novo_nome(e, tipo):
    base = {"tampa": "Tampa", "reforco": "Reforço", "solda": "Solda"}[tipo]
    n = 1 + max((int(a["nome"][len(base):]) for a in lista(e) if a["tipo"] == tipo and a["nome"][len(base):].isdigit()),
                default=0)
    usados = {a["nome"] for a in lista(e)}           # um Reforço renomeado "Tampa3" (nucleo.renomear) não é trocado
    while f"{base}{n}" in usados:
        n += 1
    return f"{base}{n}"


def _anel_externo(m, f):
    """Contorno de fora do perfil na ponta i (3D) e o vetor do eixo (perfil_3d.solido)."""
    from .perfil_3d import solido
    rs, vet = solido(m, f)

    def area(r):
        c = r - r.mean(axis=0)
        return float(np.linalg.norm(np.cross(c, np.roll(c, -1, axis=0)).sum(axis=0))) / 2
    return max(rs, key=area), np.asarray(vet, float)


def _ponta(m, f, no):
    b = m.barras[f]
    if no not in (b["i"], b["j"]):
        raise ValueError(f"a barra {f} não chega ao nó {no}")
    return "i" if b["i"] == no else "j"


# ---- definir ---------------------------------------------------------------------------------------------------
def tampa(m, e, barra: int, ponta: str, espessura: float, direcao: str = "fora", recuo: float = 0.0,
          nome: str | None = None) -> dict:
    if barra not in m.barras or ponta not in ("i", "j") or espessura <= 0 or direcao not in ("fora", "dentro"):
        raise ValueError("tampa: barra, ponta, espessura ou direção inválida")
    return _gravar(e, {"tipo": "tampa", "nome": nome or _novo_nome(e, "tampa"), "barras": [barra], "ponta": ponta,
                       "espessura": float(espessura), "direcao": direcao, "recuo": float(recuo)}, m)


def reforco(m, e, no: int | None, barras: list[int], d1: float, d2: float, espessura: float, material: str = "",
            nome: str | None = None, **forma) -> dict:
    """Reforço (Gusset) no canto das duas barras. no=None: o nó onde elas se encontram. forma = forma, d3, d4, raio,
    chanfro, posicao, lado (nucleo.reforco). Com o nome de um que já existe, edita ele (mesmo ponto da linha do
    tempo)."""
    from . import reforco as RF
    if len(barras) != 2 or d1 <= 0 or d2 <= 0 or espessura <= 0:
        raise ValueError("reforço: duas barras, catetos e espessura maiores que zero")
    if no is None:
        no = RF.no_comum(m, *barras)
    for f in barras:
        _ponta(m, f, no)
    q = RF.parametros(forma)
    if q["forma"] not in RF.FORMAS or q["posicao"] not in RF.POSICOES or q["lado"] not in RF.LADOS:
        raise ValueError("reforço: forma, posição ou lado inválido")
    a = {"tipo": "reforco", "nome": nome or _novo_nome(e, "reforco"), "no": no, "barras": list(barras),
         "d1": float(d1), "d2": float(d2), "espessura": float(espessura),
         "material": material or m.secoes[m.barras[barras[0]]["secao"]]["Material"],
         **{k: (float(v) if isinstance(RF.PADRAO[k], float) else v) for k, v in q.items()}}
    RF.geometria(m, a)                                 # forma impossível: erro antes de gravar
    a = _gravar(e, a, m)
    reconstruir(m)
    return a


def solda(m, e, no: int, barras: list[int], perna: float, nome: str | None = None) -> dict:
    if len(barras) != 2 or perna <= 0:
        raise ValueError("solda: duas barras e perna maior que zero")
    for f in barras:
        _ponta(m, f, no)
    return _gravar(e, {"tipo": "solda", "nome": nome or _novo_nome(e, "solda"), "no": no, "barras": list(barras),
                       "perna": float(perna)}, m)


def _gravar(e, a, m=None):
    """Grava o acessório (o que já existe é trocado e fica no mesmo ponto da linha do tempo)."""
    lst = lista(e)
    for k, x in enumerate(lst):
        if x["nome"] == a["nome"]:
            if x.get("t"):
                a["t"] = x["t"]
            lst[k] = a
            return a
    if m is not None:
        from nucleo.linha_tempo import agora
        a["t"] = agora(m)
    lst.append(a)
    return a


def remover(m, e, nome: str):
    e["acessorios"] = [a for a in lista(e) if a["nome"] != nome]
    reconstruir(m)


# ---- geometria -------------------------------------------------------------------------------------------------
def triangulo_reforco(m, a: dict) -> tuple[np.ndarray, np.ndarray]:
    """(triângulo da análise: nó, ponto na barra 1, ponto na barra 2; contorno da 1ª chapa do desenho, encostado
    nas faces, no plano do meio da chapa) — nucleo.reforco.geometria tem tudo."""
    from .reforco import geometria
    g = geometria(m, a)
    anel, v = g["chapas"][0]
    return g["analise"], anel + v / 2


def contorno_solda(m, a: dict) -> np.ndarray:
    """Contorno do cordão: o de fora do perfil da 2ª barra na ponta do nó — já cortada pelo tratamento de canto
    (topo, meia-esquadria), onde a peça de fato encosta na outra."""
    from .cantos import cortar, planos_de_corte
    f = a["barras"][1]
    anel, vet = _anel_externo(m, f)
    lado = _ponta(m, f, a["no"])
    corte = planos_de_corte(m, getattr(m, "esboco", None) or {}).get((f, lado))
    ai, aj = cortar([anel], vet, corte if lado == "i" else None, corte if lado == "j" else None)
    return ai[0] if lado == "i" else aj[0]


def comprimento_solda(m, a: dict) -> float:
    C = contorno_solda(m, a)
    return float(np.linalg.norm(np.roll(C, -1, axis=0) - C, axis=1).sum())


def _area_anel(P) -> float:
    c = P - P.mean(axis=0)
    return float(np.linalg.norm(np.cross(c, np.roll(c, -1, axis=0)).sum(axis=0))) / 2


def prisma_tampa(m, a: dict) -> tuple[np.ndarray, np.ndarray]:
    """(anel da face de baixo, vetor da espessura) da tampa."""
    f = a["barras"][0]
    anel, vet = _anel_externo(m, f)
    u = vet / np.linalg.norm(vet)
    fora = -u if a["ponta"] == "i" else u            # para fora da barra, naquela ponta
    base = anel if a["ponta"] == "i" else anel + vet
    if a["direcao"] == "fora":
        return base + fora * a["recuo"], fora * a["espessura"]
    return base - fora * (a["recuo"] + a["espessura"]), fora * a["espessura"]


# ---- análise ---------------------------------------------------------------------------------------------------
def pesos(m) -> list[tuple[int, float]]:
    """(nó, peso em N) das tampas e soldas — o peso próprio da análise soma isto (reforço já é área de casca)."""
    e = getattr(m, "esboco", None) or {}
    out = []
    for a in e.get("acessorios", []):
        try:
            if a["tipo"] == "tampa":
                f = a["barras"][0]
                gama = m.materiais[m.secoes[m.barras[f]["secao"]]["Material"]]["gama"]
                anel, _ = _anel_externo(m, f)
                out.append((m.barras[f][a["ponta"]], gama * _area_anel(anel) * a["espessura"]))
            elif a["tipo"] == "solda":
                gama = m.materiais[m.secoes[m.barras[a["barras"][0]]["secao"]]["Material"]]["gama"]
                out.append((a["no"], gama * a["perna"] ** 2 / 2 * comprimento_solda(m, a)))
        except (KeyError, ValueError, ZeroDivisionError, IndexError):
            continue
    return out


def _gama(m, a) -> float:
    """Peso específico (N/mm³) do material da 1ª barra."""
    return float(m.materiais[m.secoes[m.barras[a["barras"][0]]["secao"]]["Material"]]["gama"])


def lista_soldas(m) -> list[dict]:
    """Lista de soldas (como a Weld Table do SOLIDWORKS): nome, nó, barras, perna, garganta, comprimento, massa (kg)."""
    e = getattr(m, "esboco", None) or {}
    out = []
    for a in e.get("acessorios", []):
        if a["tipo"] != "solda":
            continue
        try:
            L = comprimento_solda(m, a)
        except (KeyError, ValueError, IndexError):
            continue
        out.append({"nome": a["nome"], "no": a["no"], "barras": a["barras"], "perna": a["perna"],
                    "garganta": round(0.707 * a["perna"], 2), "comprimento": L,
                    "massa": _gama(m, a) / 9.80665e-3 * a["perna"] ** 2 / 2 * L})
    return out


def reconstruir(m) -> list[int]:
    """Refaz as áreas de casca dos reforços (marcadas "reforco"). Devolve as áreas novas."""
    from . import chapas as CH
    from .modelador import remover_area
    for k in [k for k, x in m.areas.items() if x.get("reforco")]:
        remover_area(m, k)
    novas = []
    for a in (getattr(m, "esboco", None) or {}).get("acessorios", []):
        if a["tipo"] != "reforco":
            continue
        try:
            tri, _ = triangulo_reforco(m, a)
        except (KeyError, ValueError, IndexError):
            continue
        esp = a["espessura"] * (2 if a.get("posicao") == "ambos" else 1)        # duas chapas: casca equivalente
        sec = CH.secao(m, {"espessura": esp, "material": a["material"], "tipo": "casca"})
        nos = [a["no"]] + [CH._no(m, p) for p in tri[1:]]
        k = 1 + max(m.areas, default=0)
        m.areas[k] = {"nos": nos, "secao": sec, "reforco": a["nome"]}
        novas.append(k)
    return novas


# ---- gravar/ler -----------------------------------------------------------------------------------------------
def linhas_s2k(e: dict) -> list[dict]:
    return [dict(Tipo=a["tipo"], Nome=a["nome"], Barras=";".join(str(f) for f in a["barras"]), No=a.get("no", 0),
                 Ponta=a.get("ponta", "-"), Espessura=a.get("espessura", 0.0), Direcao=a.get("direcao", "-"),
                 Recuo=a.get("recuo", 0.0), D1=a.get("d1", 0.0), D2=a.get("d2", 0.0), Perna=a.get("perna", 0.0),
                 Material=a.get("material", "-"), Forma=_forma(a)) for a in lista(e)]


def _forma(a) -> str:
    from .reforco import texto_forma
    return texto_forma(a) if a["tipo"] == "reforco" else "-"


def ler_s2k(linhas: list[dict]) -> list[dict]:
    out = []
    for r in linhas:
        t = str(r["Tipo"])
        a = {"tipo": t, "nome": str(r["Nome"]), "barras": [int(float(x)) for x in str(r["Barras"]).split(";") if x]}
        if t == "tampa":
            a.update(ponta=str(r["Ponta"]), espessura=float(r["Espessura"]), direcao=str(r["Direcao"]),
                     recuo=float(r.get("Recuo", 0) or 0))
        elif t == "reforco":
            from .reforco import ler_forma
            a.update(no=int(float(r["No"])), d1=float(r["D1"]), d2=float(r["D2"]), espessura=float(r["Espessura"]),
                     material=str(r["Material"]), **ler_forma(r.get("Forma")))
        else:
            a.update(no=int(float(r["No"])), perna=float(r["Perna"]))
        out.append(a)
    return out
