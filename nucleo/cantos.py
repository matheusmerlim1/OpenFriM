"""Encontro de perfis (como o Tratamento de canto dos Weldments do SOLIDWORKS): no nó onde barras se encontram, o
acabamento dos perfis 3D — nenhum, meia-esquadria, topo 1 (a 1ª barra passa) ou topo 2 (a 2ª passa), com folga — e a
ligação na análise: rígida ou rotulada (libera M2 e M3 nas pontas das barras que chegam, menos a 1ª, que continua).

Guardado no esboço do modelo (e["cantos"]: [{"no": junta, "tratamento", "folga", "ligacao", "ordem": [barras],
"juntar": unir os corpos da meia-esquadria}]). Na vista, cada encontro ganha uma bolinha (encontros); a ordem das barras
é a "ordem de corte" (Trim Order) do SOLIDWORKS."""
from __future__ import annotations

import numpy as np

TRATAMENTOS = {"nenhum": "Nenhum (perfis até o nó)", "esquadria": "Meia-esquadria", "topo1": "Topo 1 — a 1ª passa",
               "topo2": "Topo 2 — a 2ª passa"}
LIGACOES = {"rigida": "Rígida (soldada)", "rotulada": "Rotulada (libera M2 e M3)"}
BOTOES_SW = {"esquadria": "Meia-esquadria (End Miter)", "topo1": "Topo 1 — a 1ª passa (End Butt 1)",
             "topo2": "Topo 2 — a 2ª passa (End Butt 2)"}
REL_ROTULA = {"i": ("M2I", "M3I"), "j": ("M2J", "M3J")}


def lista(e: dict) -> list[dict]:
    return e.setdefault("cantos", [])


def barras_no(m, no: int) -> list[tuple[int, str]]:
    """(barra, ponta "i"/"j") das barras que terminam no nó, na ordem dos números das barras."""
    return [(f, "i" if b["i"] == no else "j") for f, b in sorted(m.barras.items()) if no in (b["i"], b["j"])]


def e_encontro(m, no: int) -> bool:
    """Nó onde 2 ou mais barras terminam (dá para tratar o canto)."""
    return len(barras_no(m, no)) >= 2


def colinear(m, no: int, tol: float = 1e-6) -> bool:
    """Duas barras em linha reta no nó: é só uma emenda, não um canto (o SOLIDWORKS não põe bolinha)."""
    pts = barras_no(m, no)
    if len(pts) != 2:
        return False
    P = np.asarray(m.juntas[no], float)
    d = []
    for f, _ in pts:
        b = m.barras[f]
        q = np.asarray(m.juntas[b["j"] if b["i"] == no else b["i"]], float) - P
        d.append(q / max(np.linalg.norm(q), 1e-12))
    return float(d[0] @ d[1]) < -1 + tol


def encontros(m) -> list[int]:
    """Nós onde fica uma bolinha de canto: 2 ou mais barras terminam ali e não é emenda reta."""
    return [j for j in sorted(m.juntas) if e_encontro(m, j) and not colinear(m, j)]


def texto(m, c: dict) -> str:
    """Texto curto do canto (árvore e mensagens): nó, acabamento, folga, ligação."""
    rot = m.rotulos.get("juntas", {}).get(c["no"], c["no"]) if hasattr(m, "rotulos") else c["no"]
    t = f"Nó {rot}: {TRATAMENTOS.get(c['tratamento'], c['tratamento'])}"
    if c.get("folga"):
        t += f", folga {float(c['folga']):g} mm"
    if c.get("juntar") and c["tratamento"] == "esquadria":
        t += ", corpos unidos"
    return t + (", rotulada" if c.get("ligacao") == "rotulada" else "")


def do_no(e: dict, no: int) -> dict | None:
    return next((c for c in lista(e) if c["no"] == no), None)


def padrao(m, no: int) -> dict:
    return {"no": no, "tratamento": "nenhum", "folga": 0.0, "ligacao": "rigida", "ordem": [f for f, _ in barras_no(m, no)],
            "juntar": False}


def definir(m, e: dict, no: int, tratamento: str, folga: float = 0.0, ligacao: str = "rigida",
            ordem: list[int] | None = None, juntar: bool = False) -> dict:
    """Grava o canto do nó e aplica a ligação nas liberações das barras (rel_i/rel_j, como o SAP2000)."""
    if tratamento not in TRATAMENTOS or ligacao not in LIGACOES:
        raise ValueError("tratamento ou ligação inválido")
    if not e_encontro(m, no):
        raise ValueError(f"no nó {no} não se encontram duas barras")
    if folga < 0:
        raise ValueError("a folga não pode ser negativa")
    pontas = [f for f, _ in barras_no(m, no)]
    ordem = [f for f in (ordem or []) if f in pontas] + [f for f in pontas if f not in (ordem or [])]
    c = do_no(e, no)
    if c is None:
        c = {"no": no}
        lista(e).append(c)
    c.update(tratamento=tratamento, folga=float(folga), ligacao=ligacao, ordem=ordem,
             juntar=bool(juntar) and tratamento == "esquadria")
    aplicar_ligacao(m, c)
    return c


def remover(m, e: dict, no: int):
    c = do_no(e, no)
    if c is not None:
        aplicar_ligacao(m, {**c, "ligacao": "rigida"})
        lista(e).remove(c)


def aplicar_ligacao(m, c: dict):
    """Rotulada: M2 e M3 liberados na ponta de cada barra que chega ao nó, menos a 1ª da ordem (ela fica contínua
    e segura o giro do nó — senão o nó fica solto). Rígida: tira essas liberações."""
    no = c["no"]
    pontas = dict(barras_no(m, no))
    ordem = [f for f in c.get("ordem", []) if f in pontas] or list(pontas)
    for k, f in enumerate(ordem):
        lado = pontas[f]
        chave = f"rel_{lado}"
        rel = [x for x in m.barras[f].get(chave, ()) if x not in REL_ROTULA[lado]]
        if c["ligacao"] == "rotulada" and k > 0:
            rel += list(REL_ROTULA[lado])
        m.barras[f][chave] = tuple(rel)


def limpar(m, e: dict):
    """Tira cantos de nós que não existem mais ou onde já não se encontram duas barras."""
    e["cantos"] = [c for c in lista(e) if c["no"] in m.juntas and e_encontro(m, c["no"])]


# ---- acabamento dos perfis 3D -----------------------------------------------------------------------------------
def _alcance(aneis, eixo_ponto, d) -> float:
    """Quanto o perfil (anéis 3D) vai do eixo na direção d (unitária, ⟂ ao eixo)."""
    return max(float(((np.asarray(r, float) - eixo_ponto) @ d).max()) for r in aneis)


def planos_de_corte(m, e: dict, solidos: dict | None = None) -> dict:
    """{(barra, ponta): (origem, normal)} — plano onde o perfil termina naquela ponta (normal para fora da barra).
    solidos = {barra: (anéis na ponta i, vetor do eixo)} (perfil_3d.solido; os que faltam são calculados).
    Só cantos de 2 barras."""
    from .perfil_3d import solido
    solidos = {} if solidos is None else solidos
    out = {}
    for c in lista(e):
        if c["tratamento"] == "nenhum" or c["no"] not in m.juntas:
            continue
        pontas = dict(barras_no(m, c["no"]))
        ordem = [f for f in c.get("ordem", []) if f in pontas]
        if len(ordem) != 2 or len(pontas) != 2:
            continue
        try:
            for f in ordem:
                if f not in solidos:
                    solidos[f] = solido(m, f)
        except (KeyError, ZeroDivisionError, ValueError, FloatingPointError):
            continue
        P = np.asarray(m.juntas[c["no"]], float)
        dirs = {}
        for f in ordem:
            u = np.asarray(solidos[f][1], float) / np.linalg.norm(solidos[f][1])
            dirs[f] = u if pontas[f] == "i" else -u                 # do nó para dentro da barra
        a, b = ordem
        g = float(c.get("folga", 0.0))
        if c["tratamento"] == "esquadria":
            n = dirs[a] - dirs[b]
            if np.linalg.norm(n) < 1e-9:
                continue
            n /= np.linalg.norm(n)                                  # plano bissetor (contém a + b e a × b)
            out[(a, pontas[a])] = (P + n * g / 2, -n)               # folga medida ⟂ ao corte
            out[(b, pontas[b])] = (P - n * g / 2, n)
            continue
        passa, para = (a, b) if c["tratamento"] == "topo1" else (b, a)
        da, db = dirs[passa], dirs[para]
        perp_p = db - (db @ da) * da                                # direção da que para, ⟂ à que passa
        perp_q = da - (da @ db) * db
        if np.linalg.norm(perp_p) < 1e-9:
            continue
        perp_p, perp_q = perp_p / np.linalg.norm(perp_p), perp_q / np.linalg.norm(perp_q)
        cobre = _alcance(solidos[para][0], P, -perp_q)              # a que passa vai até a face de fora da outra
        recua = _alcance(solidos[passa][0], P, perp_p)              # a que para encosta na face da que passa
        out[(passa, pontas[passa])] = (P - da * cobre, -da)
        out[(para, pontas[para])] = (P + db * (recua + g), -db)
    return out


def cortar(aneis, vet, plano_i=None, plano_j=None):
    """(anéis na ponta i, anéis na ponta j) do perfil cortado pelos planos (origem, normal) — cada ponto anda pela
    reta paralela ao eixo até o plano (meia-esquadria fica inclinada, topo fica reto e mais curto ou mais longo)."""
    vet = np.asarray(vet, float)
    u = vet / np.linalg.norm(vet)

    def ate(r, base, pl):
        if pl is None:
            return base
        o, n = np.asarray(pl[0], float), np.asarray(pl[1], float)
        den = float(u @ n)
        if abs(den) < 1e-9:
            return base
        s = ((o - r) @ n) / den
        return r + s[:, None] * u
    ai = [ate(np.asarray(r, float), np.asarray(r, float), plano_i) for r in aneis]
    aj = [ate(np.asarray(r, float), np.asarray(r, float) + vet, plano_j) for r in aneis]
    return ai, aj
