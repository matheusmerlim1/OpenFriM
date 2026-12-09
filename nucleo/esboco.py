"""Esboço no estilo do SOLIDWORKS: planos (XY/XZ/YZ com cota, deslocado, por 3 pontos), linhas desenhadas no plano
(linha, retângulo) e "membro estrutural" (linhas escolhidas → barras com o perfil escolhido).

As linhas ficam no modelo (m.esboco) e são gravadas no .$2k em tabelas próprias (o SAP2000 ignora):
  OPENSEES INTERFACE - ESBOCO PLANOS   Nome Ox Oy Oz Ux Uy Uz Vx Vy Vz
  OPENSEES INTERFACE - ESBOCO LINHAS   Linha Plano X1 Y1 Z1 X2 Y2 Z2 Perfil
Unidades: mm."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

T_PLANOS = "OPENSEES INTERFACE - ESBOCO PLANOS"
T_LINHAS = "OPENSEES INTERFACE - ESBOCO LINHAS"
T_ARCOS = "OPENSEES INTERFACE - ESBOCO ARCOS"
T_PONTOS = "OPENSEES INTERFACE - ESBOCO PONTOS"
T_RELACOES = "OPENSEES INTERFACE - ESBOCO RELACOES"
T_COTAS = "OPENSEES INTERFACE - ESBOCO COTAS"


@dataclass
class Plano:
    nome: str
    origem: np.ndarray
    u: np.ndarray            # eixo horizontal do esboço (unitário)
    v: np.ndarray            # eixo vertical do esboço (unitário, ⟂ u)

    @property
    def normal(self) -> np.ndarray:
        return np.cross(self.u, self.v)

    def para_3d(self, uv) -> np.ndarray:
        return self.origem + self.u * uv[0] + self.v * uv[1]

    def para_2d(self, p) -> np.ndarray:
        d = np.asarray(p, float) - self.origem
        return np.array([d @ self.u, d @ self.v])

    def distancia(self, p) -> float:
        return float((np.asarray(p, float) - self.origem) @ self.normal)

    def raio(self, a, b):
        """Interseção da reta a→b (mundo) com o plano; None se paralela."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        den = (b - a) @ self.normal
        if abs(den) < 1e-12:
            return None
        return a + (b - a) * (((self.origem - a) @ self.normal) / den)


_X, _Y, _Z = np.eye(3)


def plano_base(base: str, cota: float = 0.0) -> Plano:
    """Planos como os do SOLIDWORKS com Z para cima: XY (planta, Z = cota), XZ (elevação, Y = cota),
    YZ (elevação lateral, X = cota)."""
    if base == "XY":
        return Plano(f"Plano XY (Z = {cota:g})", _Z * cota, _X.copy(), _Y.copy())
    if base == "XZ":
        return Plano(f"Plano XZ (Y = {cota:g})", _Y * cota, _X.copy(), _Z.copy())
    if base == "YZ":
        return Plano(f"Plano YZ (X = {cota:g})", _X * cota, _Y.copy(), _Z.copy())
    raise ValueError(base)


ESBOCO_3D = "Esboço 3D"
BASES_3D = ("XY", "XZ", "YZ", "livre")      # ordem do Tab no esboço 3D (como o SOLIDWORKS: XY → YZ → ZX)


def plano_3d(base: str, ponto=None) -> Plano:
    """Plano que o cursor segue no esboço 3D: o plano base passando pelo ponto (o último clicado). 'livre' usa XY
    só para o desenho da grade — o ponto tem de cair numa ponta/nó existente."""
    q = np.zeros(3) if ponto is None else np.asarray(ponto, float)
    b = "XY" if base == "livre" else base
    cota = {"XY": q[2], "XZ": q[1], "YZ": q[0]}[b]
    p = plano_base(b, float(cota))
    p.nome = ESBOCO_3D
    return p


def proxima_base_3d(base: str) -> str:
    return BASES_3D[(BASES_3D.index(base) + 1) % len(BASES_3D)] if base in BASES_3D else BASES_3D[0]


def plano_deslocado(p: Plano, d: float, nome: str | None = None) -> Plano:
    return Plano(nome or f"{p.nome} + {d:g}", p.origem + p.normal * d, p.u.copy(), p.v.copy())


def plano_3_pontos(a, b, c, nome: str = "Plano por 3 pontos") -> Plano:
    a, b, c = (np.asarray(x, float) for x in (a, b, c))
    u = b - a
    if np.linalg.norm(u) < 1e-9:
        raise ValueError("os dois primeiros pontos coincidem")
    u /= np.linalg.norm(u)
    n = np.cross(u, c - a)
    if np.linalg.norm(n) < 1e-9:
        raise ValueError("os 3 pontos estão alinhados")
    n /= np.linalg.norm(n)
    return Plano(nome, a, u, np.cross(n, u))


def retangulo(p: Plano, uv1, uv2) -> list[tuple[np.ndarray, np.ndarray]]:
    (u1, v1), (u2, v2) = uv1, uv2
    if abs(u2 - u1) < 1e-9 or abs(v2 - v1) < 1e-9:
        raise ValueError("retângulo sem área")
    cantos = [p.para_3d(c) for c in ((u1, v1), (u2, v1), (u2, v2), (u1, v2))]
    return [(cantos[k], cantos[(k + 1) % 4]) for k in range(4)]


def travar_hv(uv_ant, uv, graus: float = 5.0):
    """Relação horizontal/vertical automática (como o SOLIDWORKS): perto de 0°/90° no plano, alinha."""
    d = np.asarray(uv, float) - np.asarray(uv_ant, float)
    if np.linalg.norm(d) < 1e-9:
        return np.asarray(uv, float), ""
    ang = abs(np.degrees(np.arctan2(d[1], d[0]))) % 180
    if ang < graus or ang > 180 - graus:
        return np.array([uv[0], uv_ant[1]]), "H"
    if abs(ang - 90) < graus:
        return np.array([uv_ant[0], uv[1]]), "V"
    return np.asarray(uv, float), ""


def intersecao_2d(a1, b1, a2, b2, tol: float = 1e-6):
    """Ponto onde dois segmentos (no plano) se cruzam; None se paralelos ou se o cruzamento cai fora de algum."""
    a1, b1, a2, b2 = (np.asarray(x, float) for x in (a1, b1, a2, b2))
    d1, d2 = b1 - a1, b2 - a2
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-12:
        return None
    w = a2 - a1
    s = (w[0] * d2[1] - w[1] * d2[0]) / den
    t = (w[0] * d1[1] - w[1] * d1[0]) / den
    if -tol <= s <= 1 + tol and -tol <= t <= 1 + tol:
        return a1 + d1 * s
    return None


def ponto_digitado(uv_ant, du=None, dv=None, comprimento=None, angulo=None):
    """Próximo ponto por Δu/Δv ou por comprimento e ângulo (graus a partir do eixo u do plano)."""
    if comprimento is not None:
        a = np.radians(angulo or 0.0)
        return np.asarray(uv_ant, float) + comprimento * np.array([np.cos(a), np.sin(a)])
    return np.asarray(uv_ant, float) + np.array([du or 0.0, dv or 0.0])


# ---- esboço guardado no modelo -------------------------------------------------------------------------------
def esboco_vazio() -> dict:
    return {"planos": [], "linhas": [], "arcos": [], "pontos": [], "relacoes": [], "cotas": [], "prox_id": 1}


def esboco_do_modelo(m) -> dict:
    from .esboco_rel import garantir
    if not hasattr(m, "esboco") or m.esboco is None:
        m.esboco = esboco_vazio()
    return garantir(m.esboco)


def nova_linha(e: dict, a, b, plano: str = "", perfil: str = "", construcao: bool = False, centro: bool = False) -> dict:
    from .esboco_rel import novo_id
    ln = {"id": novo_id(e), "a": np.asarray(a, float).copy(), "b": np.asarray(b, float).copy(), "plano": plano,
          "perfil": perfil, "construcao": construcao, "centro": centro}
    e["linhas"].append(ln)
    return ln


def planos_do_modelo(m) -> list[Plano]:
    return [plano_base("XY"), plano_base("XZ"), plano_base("YZ")] + list(esboco_do_modelo(m)["planos"])


def plano_sugerido(m, tol: float = 1.0) -> Plano | None:
    """Plano base (XY/XZ/YZ numa cota) que contém mais linhas do esboço — é onde o esboço abre. Se não for um dos
    planos que já existem, entra na lista de planos do modelo."""
    votos: dict = {}
    for ln in esboco_do_modelo(m)["linhas"]:
        d = np.abs(ln["a"] - ln["b"])
        for eixo, base in ((2, "XY"), (1, "XZ"), (0, "YZ")):
            if d[eixo] < tol:
                chave = (base, round(float(ln["a"][eixo]), 0))
                votos[chave] = votos.get(chave, 0) + 1
    if not votos:
        return None
    base, cota = max(votos, key=lambda k: (votos[k], k[0] == "XY"))
    p = plano_base(base, cota)
    existente = next((q for q in planos_do_modelo(m) if np.allclose(q.origem, p.origem) and
                      np.allclose(q.normal, p.normal)), None)
    if existente is not None:
        return existente
    esboco_do_modelo(m)["planos"].append(p)
    return p


def adicionar_linha(m, a, b, plano: str = "", tol: float = 0.5, construcao: bool = False,
                    centro: bool = False) -> int | None:
    """Linha de esboço nova (sem perfil). Devolve o índice; None se for repetida ou de comprimento zero."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if np.linalg.norm(b - a) <= tol:
        return None
    ls = esboco_do_modelo(m)["linhas"]
    for ln in ls:
        if (np.linalg.norm(ln["a"] - a) <= tol and np.linalg.norm(ln["b"] - b) <= tol) or \
           (np.linalg.norm(ln["a"] - b) <= tol and np.linalg.norm(ln["b"] - a) <= tol):
            return None
    nova_linha(esboco_do_modelo(m), a, b, plano, construcao=construcao or centro, centro=centro)
    return len(ls) - 1


def _ligadas(ls, k, q, tol):
    return [i for i, o in enumerate(ls) if i != k and any(np.linalg.norm(o[e] - q) <= tol for e in ("a", "b"))]


def ponta_fixa(m, k: int, tol: float = 0.5) -> str:
    """Ponta que fica parada na cota: a que está ligada a outras linhas (ou a um nó); empate → a."""
    ls = esboco_do_modelo(m)["linhas"]
    ln = ls[k]
    nos = [np.asarray(p, float) for p in getattr(m, "juntas", {}).values()]

    def peso(q):
        return len(_ligadas(ls, k, q, tol)) + sum(np.linalg.norm(n - q) <= tol for n in nos)
    return "b" if peso(ln["b"]) > peso(ln["a"]) else "a"


def angulo_linha(plano: Plano, a, b) -> float:
    """Ângulo (graus, 0–360) da direção a→b no plano, a partir do eixo u, sentido u→v."""
    d = plano.para_2d(b) - plano.para_2d(a)
    return float(np.degrees(np.arctan2(d[1], d[0])) % 360.0)


def direcao_ref(m, plano: Plano, k: int, ref: int, fixa: str, tol: float = 0.5) -> np.ndarray:
    """Direção (2D, unitária) da linha de referência, saindo do ponto em comum com a linha k (se houver)."""
    ls = esboco_do_modelo(m)["linhas"]
    r = ls[ref]
    a2, b2 = plano.para_2d(r["a"]), plano.para_2d(r["b"])
    F = ls[k][fixa]
    if np.linalg.norm(r["b"] - F) <= tol:
        a2, b2 = b2, a2
    d = b2 - a2
    return d / np.linalg.norm(d)


def angulo_entre(m, plano: Plano, k: int, ref: int, tol: float = 0.5) -> float:
    """Ângulo (graus, 0–180) entre a linha k (saindo da ponta fixa) e a linha ref."""
    ls = esboco_do_modelo(m)["linhas"]
    fixa = ponta_fixa(m, k, tol)
    livre = "b" if fixa == "a" else "a"
    d = plano.para_2d(ls[k][livre]) - plano.para_2d(ls[k][fixa])
    d /= np.linalg.norm(d)
    r = direcao_ref(m, plano, k, ref, fixa, tol)
    return float(np.degrees(np.arccos(np.clip(d @ r, -1.0, 1.0))))


def cotar_linha(m, plano: Plano, k: int, comprimento: float | None = None, angulo: float | None = None,
                ref: int | None = None, tol: float = 0.5) -> np.ndarray:
    """Cota inteligente (como no SOLIDWORKS: desenha-se a linha à mão e depois se dá a medida): a linha k passa a ter
    o comprimento e/ou o ângulo dados. Ângulo em graus: sem `ref`, a partir do eixo u do plano (direção da ponta
    fixa para a livre); com `ref`, entre a linha k e a linha ref (0–180, girando para o lado em que ela já está).
    A ponta ligada a outras linhas fica parada; a outra anda, e as pontas de outras linhas sem perfil que estavam
    nela andam junto (relação 'coincidente'). Devolve a nova posição da ponta que andou. ValueError se a ponta que
    anda estiver presa a uma linha que já é membro (barra)."""
    ls = esboco_do_modelo(m)["linhas"]
    ln = ls[k]
    if ln["perfil"]:
        raise ValueError(f"a linha L{k + 1} já é membro ({ln['perfil']})")
    fixa = ponta_fixa(m, k, tol)
    livre = "b" if fixa == "a" else "a"
    F2, M2 = plano.para_2d(ln[fixa]), plano.para_2d(ln[livre])
    d = (M2 - F2) / np.linalg.norm(M2 - F2)
    L = float(np.linalg.norm(M2 - F2)) if comprimento is None else float(comprimento)
    if L <= tol:
        raise ValueError("comprimento tem de ser positivo")
    if angulo is not None:
        if ref is None:
            t = np.radians(angulo)
            d = np.array([np.cos(t), np.sin(t)])
        else:
            r = direcao_ref(m, plano, k, ref, fixa, tol)
            lado = 1.0 if (r[0] * d[1] - r[1] * d[0]) >= 0 else -1.0
            t = np.radians(angulo) * lado
            d = np.array([r[0] * np.cos(t) - r[1] * np.sin(t), r[0] * np.sin(t) + r[1] * np.cos(t)])
    antigo = ln[livre].copy()
    presas = [i for i in _ligadas(ls, k, antigo, tol) if ls[i]["perfil"]]
    if presas:
        raise ValueError(f"a ponta que anda está ligada ao membro L{presas[0] + 1}")
    # a cota fica gravada (cota de comando) e o resolvedor mantém as relações; a ponta fixa é a âncora
    from .esboco_rel import adicionar_cota, alvo_angulo
    base = (plano.origem, plano.u, plano.v)
    ref_k = f"L{ln['id']}"
    # só a ponta livre (e o que está preso nela) anda; todo o resto fica onde está nesta operação
    ancora = {tuple(np.asarray(q, float)): 1e8 for q in pontos_do_esboco(m) if np.linalg.norm(q - antigo) > tol}
    if comprimento is not None:
        adicionar_cota(m, "comprimento", [ref_k], L, ancoras=ancora)
    if angulo is not None:
        e = esboco_do_modelo(m)                  # o ângulo novo da linha substitui o anterior (com eixo ou com linha)
        e["cotas"] = [c for c in e["cotas"] if not (c["tipo"] in ("angulo", "angulo_eixo") and c["refs"][0] == ref_k)]
        if ref is None:
            ang_ab = float(np.degrees(np.arctan2(d[1], d[0])))
            if fixa == "b":
                ang_ab += 180.0
            ang_ab = (ang_ab + 180.0) % 360.0 - 180.0
            adicionar_cota(m, "angulo_eixo", [ref_k], float(angulo), base=base, ancoras=ancora, alvo=ang_ab)
        else:
            ref_r = f"L{ls[ref]['id']}"
            alvo = _alvo_entre(plano, ln, ls[ref], fixa, livre, F2 + L * d)
            adicionar_cota(m, "angulo", [ref_k, ref_r], float(angulo), base=base, ancoras=ancora, alvo=alvo)
    return ln[livre].copy()


def _alvo_entre(plano, ln, lr, fixa, livre, livre_novo2) -> float:
    """Ângulo com sinal (graus) entre as direções a→b da linha e da referência, na posição desejada."""
    a2 = plano.para_2d(ln["a"]) if fixa == "a" else livre_novo2
    b2 = livre_novo2 if fixa == "a" else plano.para_2d(ln["b"])
    d1 = b2 - a2
    d2 = plano.para_2d(lr["b"]) - plano.para_2d(lr["a"])
    return float(np.degrees(np.arctan2(d1[0] * d2[1] - d1[1] * d2[0], d1 @ d2)))


def pontos_do_esboco(m) -> list[np.ndarray]:
    e = esboco_do_modelo(m)
    return [p for ln in e["linhas"] for p in (ln["a"], ln["b"])] +            [np.asarray(o[x], float) for o in e["arcos"] for x in ("c", "a", "b")] + [o["p"] for o in e["pontos"]]


def _no_segmento(p, a, b, tol):
    L = np.linalg.norm(b - a)
    u = (b - a) / L
    s = (p - a) @ u
    return -tol <= s <= L + tol and np.linalg.norm(np.cross(p - a, u)) <= tol


def barras_das_linhas(m, indices: list[int], tol: float = 1.0) -> list[int]:
    """Barras do modelo que ficam sobre as linhas do esboço dadas (para editar o membro estrutural)."""
    ls = esboco_do_modelo(m)["linhas"]
    out = []
    for f, b in m.barras.items():
        if any(_no_segmento(m.juntas[b["i"]], ls[k]["a"], ls[k]["b"], tol) and
               _no_segmento(m.juntas[b["j"]], ls[k]["a"], ls[k]["b"], tol) for k in indices):
            out.append(f)
    return out


def membro_estrutural(m, indices: list[int], perfil: str, tol: float = 1.0, cardinal: int | None = None,
                      ang: float | None = None) -> dict:
    """Linhas do esboço → barras com o perfil (ligando nas pontas/meios como a importação IGES). Linha que já era
    membro troca o perfil das barras dela. cardinal (ponto de inserção do SAP2000, 1–11) e ang (rotação do perfil em
    torno do eixo, graus) valem para as barras novas e as trocadas — como "Localizar perfil" e "Ângulo de rotação"
    do SOLIDWORKS. Devolve {"novas": [...], "trocadas": [...]}."""
    from .modelador import catalogo, importar_linhas, secao_catalogo
    if perfil not in m.secoes:
        if perfil not in catalogo():
            raise ValueError(f"perfil '{perfil}' não existe no modelo nem no catálogo")
        m.secoes[perfil] = secao_catalogo(perfil, "A36" if "A36" in m.materiais else next(iter(m.materiais)))
    ls = esboco_do_modelo(m)["linhas"]
    novas_l, trocadas = [], []
    for k in indices:
        if ls[k].get("construcao"):
            raise ValueError(f"L{k + 1} é linha de construção — não vira membro (desmarque Construção)")
    for k in indices:
        ln = ls[k]
        if ln["perfil"]:
            for f, b in m.barras.items():
                if _no_segmento(m.juntas[b["i"]], ln["a"], ln["b"], tol) and \
                   _no_segmento(m.juntas[b["j"]], ln["a"], ln["b"], tol):
                    b["secao"] = perfil
                    trocadas.append(f)
        else:
            novas_l.append(k)
        ln["perfil"] = perfil
    novas = importar_linhas(m, [(ls[k]["a"], ls[k]["b"]) for k in novas_l], perfil, tol=tol) if novas_l else []
    alinhar_barras(m, list(novas) + trocadas, cardinal, ang)
    return {"novas": novas, "trocadas": trocadas}


def alinhar_barras(m, barras, cardinal: int | None = None, ang: float | None = None):
    """Ponto de inserção e rotação do perfil nas barras (None = não muda)."""
    from .modelador import INSERCAO
    if cardinal is not None and cardinal not in INSERCAO.values():
        raise ValueError(f"ponto de inserção inválido: {cardinal}")
    for f in barras:
        if cardinal is not None:
            m.barras[f]["cardinal"] = int(cardinal)
        if ang is not None:
            m.barras[f]["ang"] = float(ang) % 360.0


def registrar_importadas(m, linhas, grupos: list[dict], membros: set[int], perfil: str, tol: float,
                         origem: str = "IGES") -> int:
    """Linhas importadas (IGES do SOLIDWORKS) também ficam no esboço, para poder trocar o perfil, transformar em
    membro ou apagar depois. As que viraram barra levam o perfil; as demais linhas de ESBOÇO entram sem perfil
    (as "fora de esboço" — arestas de sólidos — só se foram escolhidas). Pontas a menos de tol de um nó vão para o
    nó (a importação as ligou ali). Devolve quantas linhas entraram."""
    nos = np.array(list(m.juntas.values())) if m.juntas else np.zeros((0, 3))

    def gruda(p):
        p = np.asarray(p, float)
        if len(nos):
            d = np.linalg.norm(nos - p, axis=1)
            k = int(np.argmin(d))
            if d[k] <= tol:
                return nos[k].copy()
        return p

    de_grupo = {}
    for g in grupos:
        solta = g["nome"].startswith("Linhas fora de esboço")
        for i in g["linhas"]:
            if not solta or i in membros:
                de_grupo.setdefault(i, f"{origem}: {g['nome'].split(' — ')[0]}")
    if not grupos:
        de_grupo = {i: origem for i in range(len(linhas))}
    n = 0
    ls = esboco_do_modelo(m)["linhas"]
    for i, plano in sorted(de_grupo.items()):
        a, b = gruda(linhas[i][0]), gruda(linhas[i][1])
        k = adicionar_linha(m, a, b, plano)
        if k is None:                                     # já estava no esboço: só atualiza o perfil
            k = next((j for j, ln in enumerate(ls) if {tuple(np.round(ln["a"], 3)), tuple(np.round(ln["b"], 3))} ==
                      {tuple(np.round(a, 3)), tuple(np.round(b, 3))}), None)
        else:
            n += 1
        if k is not None and i in membros:
            ls[k]["perfil"] = perfil
    return n


def ligar_ponto(m, p, tol: float = 0.5) -> int:
    """Ligação: a ponta de uma linha nova que cai no meio de outra linha de esboço divide essa linha ali (as duas
    passam a ter um ponto em comum, como a relação 'coincidente' do SOLIDWORKS; virando membro, as barras já saem
    ligadas). Linha que já é membro não é dividida aqui — a barra dela é partida quando a nova vira membro."""
    from .esboco_rel import ao_dividir_linha
    p = np.asarray(p, float)
    e = esboco_do_modelo(m)
    ls = e["linhas"]
    n = 0
    for k in range(len(ls)):
        ln = ls[k]
        if ln["perfil"] or np.linalg.norm(ln["a"] - p) <= tol or np.linalg.norm(ln["b"] - p) <= tol:
            continue
        if _no_segmento(p, ln["a"], ln["b"], tol):
            nv = nova_linha(e, p, ln["b"], ln["plano"], construcao=ln.get("construcao", False),
                            centro=ln.get("centro", False))
            ln["b"] = p.copy()
            ao_dividir_linha(e, ln["id"], nv["id"])
            n += 1
    return n


def mover_ponto(m, antigo, novo, tol: float = 0.5) -> dict:
    """Arrasta um ponto do esboço: as pontas de todas as linhas ligadas nele vão junto; se houver um nó do modelo
    ali, o nó também se move (as barras acompanham). Devolve {"pontas": n, "no": id do nó ou None}."""
    antigo, novo = np.asarray(antigo, float), np.asarray(novo, float)
    n = 0
    for ln in esboco_do_modelo(m)["linhas"]:
        for e in ("a", "b"):
            if np.linalg.norm(ln[e] - antigo) <= tol:
                ln[e] = novo.copy()
                n += 1
    no = next((j for j, q in m.juntas.items() if np.linalg.norm(q - antigo) <= tol), None)
    if no is not None:
        m.juntas[no] = novo.copy()
    return {"pontas": n, "no": no}


def barras_da_linha(m, ln, tol: float = 1.0) -> list[int]:
    return [f for f, b in m.barras.items()
            if _no_segmento(m.juntas[b["i"]], ln["a"], ln["b"], tol) and _no_segmento(m.juntas[b["j"]], ln["a"], ln["b"], tol)]


def linhas_das_barras(m, tol: float = 1.0) -> int:
    """Toda barra do modelo (aberta do SAP2000, criada na aba Barras, importada) passa a ter uma linha de esboço
    com o perfil dela — assim dá para selecionar, trocar o perfil ou apagar pelo esboço. Devolve quantas entraram."""
    ls = esboco_do_modelo(m)["linhas"]
    com = [ln for ln in ls if ln["perfil"]]
    n = 0
    for f, b in m.barras.items():
        a, c = m.juntas[b["i"]], m.juntas[b["j"]]
        if np.linalg.norm(c - a) <= tol:
            continue
        if any(_no_segmento(a, ln["a"], ln["b"], tol) and _no_segmento(c, ln["a"], ln["b"], tol) for ln in com):
            continue
        sem = next((ln for ln in ls if not ln["perfil"] and _no_segmento(a, ln["a"], ln["b"], tol)
                    and _no_segmento(c, ln["a"], ln["b"], tol)), None)
        if sem is not None and np.linalg.norm(sem["b"] - sem["a"]) - np.linalg.norm(c - a) <= tol:
            sem["perfil"] = b["secao"]                 # a linha sem perfil era exatamente esta barra
            com.append(sem)
            continue
        com.append(nova_linha(esboco_do_modelo(m), a, c, "Modelo", b["secao"]))
        n += 1
    return n


def remover_linhas(m, indices, apagar_barras: bool = False, tol: float = 1.0) -> dict:
    """Apaga linhas do esboço; com apagar_barras, também as barras que estão sobre as linhas que eram membro (e os
    nós que ficarem soltos, sem apoio nem carga). Devolve {"linhas": n, "barras": [...]}."""
    from .modelador import remover_barra, remover_no
    ls = esboco_do_modelo(m)["linhas"]
    fora = set(indices)
    barras = []
    if apagar_barras:
        for k in sorted(fora):
            if ls[k]["perfil"]:
                barras += [f for f in barras_da_linha(m, ls[k], tol) if f not in barras]
        nos = {m.barras[f][e] for f in barras for e in ("i", "j")}
        for f in barras:
            remover_barra(m, f)
        usados = {b[e] for b in m.barras.values() for e in ("i", "j")}
        carregados = {j for p in m.padroes.values() for j, _ in p.nos}
        for j in nos - usados:
            if j not in m.restricoes and j not in carregados:
                remover_no(m, j)
    from .esboco_rel import limpar_referencias
    m.esboco["linhas"] = [ln for k, ln in enumerate(ls) if k not in fora]
    limpar_referencias(m.esboco)
    return {"linhas": len(fora), "barras": barras}


# ---- .$2k ----------------------------------------------------------------------------------------------------
def _vec(txt) -> list:
    return [float(x) for x in str(txt).split(",")] if str(txt) not in ("", "-") else []


def tabelas_s2k(m) -> list[tuple[str, list[dict]]]:
    e = esboco_do_modelo(m)
    pl = [dict(Nome=p.nome, Ox=p.origem[0], Oy=p.origem[1], Oz=p.origem[2], Ux=p.u[0], Uy=p.u[1], Uz=p.u[2],
               Vx=p.v[0], Vy=p.v[1], Vz=p.v[2]) for p in e["planos"]]
    li = [dict(Linha=k + 1, Plano=ln["plano"] or "-", X1=ln["a"][0], Y1=ln["a"][1], Z1=ln["a"][2], X2=ln["b"][0],
               Y2=ln["b"][1], Z2=ln["b"][2], Perfil=ln["perfil"] or "-", Id=ln["id"],
               Construcao="Centro" if ln.get("centro") else ("Sim" if ln.get("construcao") else "Nao"))
          for k, ln in enumerate(e["linhas"])]
    ar = [dict(Id=o["id"], Plano=o["plano"] or "-", Cx=o["c"][0], Cy=o["c"][1], Cz=o["c"][2], Ax=o["a"][0],
               Ay=o["a"][1], Az=o["a"][2], Bx=o["b"][0], By=o["b"][1], Bz=o["b"][2], Nx=o["n"][0], Ny=o["n"][1],
               Nz=o["n"][2], Circulo="Sim" if o.get("circulo") else "Nao",
               Construcao="Sim" if o.get("construcao") else "Nao", Perfil=o.get("perfil") or "-") for o in e["arcos"]]
    po = [dict(Id=o["id"], Plano=o["plano"] or "-", X=o["p"][0], Y=o["p"][1], Z=o["p"][2]) for o in e["pontos"]]

    def base(x):
        return "-" if x.get("base") is None else ",".join(f"{v:.9g}" for q in x["base"] for v in q)
    re_ = [dict(Tipo=r["tipo"], Refs=";".join(r["refs"]), Base=base(r), Modo=r.get("modo", "-")) for r in e["relacoes"]]
    co = [dict(Tipo=c["tipo"], Refs=";".join(c["refs"]), Valor=c["valor"], Base=base(c), Alvo=c.get("alvo", 0.0),
               Pos="-" if c.get("pos") is None else ",".join(f"{v:.9g}" for v in c["pos"]))
          for c in e["cotas"]]
    return [(T_PLANOS, pl), (T_LINHAS, li), (T_ARCOS, ar), (T_PONTOS, po), (T_RELACOES, re_), (T_COTAS, co)]


def ler_s2k(T: dict) -> dict:
    from .esboco_rel import garantir
    e = esboco_vazio()
    for r in T.get(T_PLANOS, []):
        e["planos"].append(Plano(str(r["Nome"]), np.array([r["Ox"], r["Oy"], r["Oz"]], float),
                                 np.array([r["Ux"], r["Uy"], r["Uz"]], float),
                                 np.array([r["Vx"], r["Vy"], r["Vz"]], float)))
    for r in T.get(T_LINHAS, []):
        ln = {"a": np.array([r["X1"], r["Y1"], r["Z1"]], float), "b": np.array([r["X2"], r["Y2"], r["Z2"]], float),
              "plano": "" if str(r.get("Plano", "-")) == "-" else str(r["Plano"]),
              "perfil": "" if str(r.get("Perfil", "-")) == "-" else str(r["Perfil"]),
              "construcao": str(r.get("Construcao", "Nao")) in ("Sim", "Centro"),
              "centro": str(r.get("Construcao", "Nao")) == "Centro"}
        if "Id" in r:
            ln["id"] = int(r["Id"])
        e["linhas"].append(ln)
    for r in T.get(T_ARCOS, []):
        e["arcos"].append({"id": int(r["Id"]), "plano": "" if str(r.get("Plano", "-")) == "-" else str(r["Plano"]),
                           "c": np.array([r["Cx"], r["Cy"], r["Cz"]], float),
                           "a": np.array([r["Ax"], r["Ay"], r["Az"]], float),
                           "b": np.array([r["Bx"], r["By"], r["Bz"]], float),
                           "n": np.array([r["Nx"], r["Ny"], r["Nz"]], float),
                           "circulo": str(r.get("Circulo")) == "Sim", "construcao": str(r.get("Construcao")) == "Sim",
                           "perfil": "" if str(r.get("Perfil", "-")) == "-" else str(r["Perfil"])})
    for r in T.get(T_PONTOS, []):
        e["pontos"].append({"id": int(r["Id"]), "plano": "" if str(r.get("Plano", "-")) == "-" else str(r["Plano"]),
                            "p": np.array([r["X"], r["Y"], r["Z"]], float)})

    def base(txt):
        v = _vec(txt)
        return [np.array(v[0:3]), np.array(v[3:6]), np.array(v[6:9])] if len(v) == 9 else None
    for r in T.get(T_RELACOES, []):
        x = {"tipo": str(r["Tipo"]), "refs": str(r["Refs"]).split(";"), "base": base(r.get("Base", "-"))}
        if str(r.get("Modo", "-")) != "-":
            x["modo"] = str(r["Modo"])
        e["relacoes"].append(x)
    for r in T.get(T_COTAS, []):
        x = {"tipo": str(r["Tipo"]), "refs": str(r["Refs"]).split(";"), "valor": float(r["Valor"]),
             "base": base(r.get("Base", "-"))}
        if x["tipo"] in ("angulo", "angulo_eixo"):
            x["alvo"] = float(r.get("Alvo", x["valor"]))
        pv_ = _vec(r.get("Pos", "-"))
        if len(pv_) == 3:
            x["pos"] = np.array(pv_, float)
        e["cotas"].append(x)
    return garantir(e)
