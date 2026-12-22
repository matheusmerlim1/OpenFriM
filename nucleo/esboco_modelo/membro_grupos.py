"""Grupos do Membro estrutural (como Weldments › Structural Member do SOLIDWORKS, 22/dez): um membro (um perfil) tem
vários grupos de linhas do esboço; cada grupo tem a sua configuração — ponto de inserção, rotação, espelhar o perfil
(eixo horizontal/vertical) e o tratamento de canto padrão (aplicar, tipo, folga G1 dentro do grupo e G2 com outros
grupos). Uma linha está em um grupo só do membro.

Guardado no esboço do modelo:
  linha: ln["membro"] = "Membro1", ln["grupo"] = "Grupo1" (sem os campos = linha fora de grupo: arquivos antigos e
         barras feitas fora do painel; ao editar, viram o Grupo1)
  e["membros"] = [{"nome", "secao", "grupos": [{"nome", "cardinal", "ang", "esp_h", "esp_v", "canto", "tratamento",
                  "folga1", "folga2"}]}]
.$2k: colunas Membro e Grupo na tabela das linhas do esboço + a tabela T_MEMBROS (uma linha por grupo).
Os cantos (escolha específica na bolinha ou o padrão do grupo) vão para e["cantos"] (nucleo.cantos) — o mesmo dado do
botão Canto; os do padrão do grupo ficam com "auto" (o próximo ✓ os acompanha; uma escolha específica tira o "auto")."""
from __future__ import annotations

import numpy as np

T_MEMBROS = "OPENSEES INTERFACE - MEMBRO GRUPOS"
TRATAMENTOS_GRUPO = ("esquadria", "topo1", "topo2")
ESP_V = {1: 3, 3: 1, 4: 6, 6: 4, 7: 9, 9: 7}            # espelho no eixo vertical: esquerda ↔ direita
ESP_H = {1: 7, 7: 1, 2: 8, 8: 2, 3: 9, 9: 3}            # espelho no eixo horizontal: baixo ↔ cima


def grupo_novo(nome: str, cardinal: int = 10, ang: float = 0.0, **kw) -> dict:
    g = {"nome": nome, "cardinal": int(cardinal), "ang": float(ang), "esp_h": False, "esp_v": False,
         "canto": False, "tratamento": "esquadria", "folga1": 0.0, "folga2": 0.0}
    g.update(kw)
    return g


def lista(e: dict) -> list[dict]:
    return e.setdefault("membros", [])


def do_membro(e: dict, nome: str) -> dict | None:
    return next((x for x in lista(e) if x["nome"] == nome), None)


def nome_livre(e: dict, base: str = "Membro") -> str:
    usados = {x["nome"] for x in lista(e)} | {ln.get("membro") for ln in e.get("linhas", [])}
    k = 1
    while f"{base}{k}" in usados:
        k += 1
    return f"{base}{k}"


def nome_grupo_livre(nomes) -> str:
    k = 1
    while f"Grupo{k}" in set(nomes):
        k += 1
    return f"Grupo{k}"


# ---- espelhar o perfil ----------------------------------------------------------------------------------------------
def _simetrica(s: dict, eixo: str, tol: float = 0.5) -> bool:
    """A seção é simétrica no eixo ("v": esquerda/direita, "h": cima/baixo) — pelos vértices do contorno."""
    from nucleo.perfil_3d import aneis
    try:
        P = np.vstack(aneis(s))
    except Exception:  # noqa: BLE001
        return True
    c = (P.max(axis=0) + P.min(axis=0)) / 2
    Q = P - c
    M = Q * (np.array([-1.0, 1.0]) if eixo == "v" else np.array([1.0, -1.0]))
    d = np.linalg.norm(M[:, None, :] - Q[None, :, :], axis=2).min(axis=1)
    return bool(d.max() <= tol)


def efetivo(s: dict | None, cardinal: int, ang: float, esp_h: bool = False, esp_v: bool = False) -> tuple[int, float]:
    """(ponto de inserção, rotação) que põem o perfil espelhado no lugar. Espelho num eixo de simetria só troca o
    ponto de inserção de lado; seção simétrica no OUTRO eixo (perfil U, T) = girar 180° e trocar o ponto no outro
    eixo — dá a mesma forma espelhada. Seção sem simetria (cantoneira de abas desiguais) só troca o ponto."""
    card, a = int(cardinal or 10), float(ang or 0.0)
    for liga, eixo, mesmo, outro in ((esp_v, "v", ESP_V, ESP_H), (esp_h, "h", ESP_H, ESP_V)):
        if not liga:
            continue
        outro_eixo = "h" if eixo == "v" else "v"
        if s and not _simetrica(s, eixo) and _simetrica(s, outro_eixo):
            card, a = outro.get(card, card), a + 180.0
        else:
            card = mesmo.get(card, card)
    return card, a % 360.0


# ---- encontros (bolinhas) -------------------------------------------------------------------------------------------
def chave_ponto(p) -> tuple:
    return tuple(float(x) for x in np.round(np.asarray(p, float), 3))


def encontros(ls: list[dict], indices, tol: float = 1.0) -> list[tuple[np.ndarray, list[int]]]:
    """[(ponto, [linhas])] — pontas comuns de 2 ou mais das linhas dadas (de um grupo ou de grupos diferentes), sem
    as emendas retas (duas linhas em linha reta), como as bolinhas do SOLIDWORKS."""
    pts: list[tuple[np.ndarray, list[int]]] = []
    for k in indices:
        for e in ("a", "b"):
            p = np.asarray(ls[k][e], float)
            alvo = next((x for x in pts if np.linalg.norm(x[0] - p) <= tol), None)
            if alvo is None:
                pts.append((p, [k]))
            elif k not in alvo[1]:
                alvo[1].append(k)
    out = []
    for p, ks in pts:
        if len(ks) < 2:
            continue
        if len(ks) == 2:
            d = [_dir(ls[k], p) for k in ks]
            if float(d[0] @ d[1]) < -1 + 1e-6:
                continue
        out.append((p, ks))
    return out


def _dir(ln, p) -> np.ndarray:
    """Direção do ponto p (uma ponta) para dentro da linha."""
    a, b = np.asarray(ln["a"], float), np.asarray(ln["b"], float)
    v = (b - a) if np.linalg.norm(a - p) <= np.linalg.norm(b - p) else (a - b)
    return v / max(float(np.linalg.norm(v)), 1e-12)


def ponta(ln, p) -> str:
    """"i" se p é o início (a) da linha, "j" se é o fim."""
    return "i" if np.linalg.norm(np.asarray(ln["a"], float) - p) <= np.linalg.norm(np.asarray(ln["b"], float) - p) \
        else "j"


def canto_padrao(grupos: list[dict], de_linha: dict, ks: list[int]) -> dict | None:
    """Tratamento padrão de um encontro: o do grupo (se "Aplicar tratamento de canto"); folga G1 se todas as linhas
    são do mesmo grupo, G2 se há outro grupo. None = sem tratamento."""
    gs = [de_linha.get(k) for k in ks]
    cfg = next((g for g in grupos if g["nome"] in gs and g.get("canto")), None)
    if cfg is None:
        return None
    folga = cfg["folga1"] if len(set(gs)) == 1 else cfg["folga2"]
    return {"tratamento": cfg["tratamento"], "folga": float(folga), "ligacao": "rigida", "ordem": list(ks),
            "juntar": False}


# ---- aplicar (✓ / Recarregar) ---------------------------------------------------------------------------------------
def aplicar(m, membro: str, perfil: str, grupos: list[dict], material: str | None = None,
            cantos: dict | None = None, tol: float = 1.0) -> dict:
    """Cria/atualiza o membro: cada grupo (g["linhas"] = índices) vira barras com o perfil e a configuração dele
    (ponto de inserção, rotação, espelho). cantos = {chave_ponto: valores do popup (ordem = linhas)} — a escolha
    específica de cada bolinha; os outros encontros recebem o padrão do grupo. Linhas que eram do membro e saíram de
    todos os grupos perdem o grupo (a barra fica, como antes). Devolve {"novas", "trocadas", "secao", "grupos"}."""
    from nucleo.esboco_modelo.linhas import esboco_do_modelo
    from nucleo.esboco_modelo.membros import membro_estrutural
    e = esboco_do_modelo(m)
    ls = e["linhas"]
    usados = [g for g in grupos if g.get("linhas")]
    if not usados:
        raise ValueError("nenhum grupo tem linhas — clique nas linhas do esboço")
    novas, trocadas, por_grupo, secao = [], [], {}, perfil
    for g in usados:
        sec_m = m.secoes.get(perfil) or {}
        r = membro_estrutural(m, list(g["linhas"]), perfil, tol=tol, material=material)
        secao = r["secao"]
        card, ang = efetivo(m.secoes.get(secao) or sec_m, g["cardinal"], g["ang"], g.get("esp_h"), g.get("esp_v"))
        from nucleo.esboco_modelo.membros import alinhar_barras
        fs = list(r["novas"]) + list(r["trocadas"])
        alinhar_barras(m, fs, card, ang)
        novas += [f for f in r["novas"] if f not in novas]
        trocadas += [f for f in r["trocadas"] if f not in trocadas and f not in novas]
        por_grupo[g["nome"]] = fs
    dentro = {k: g["nome"] for g in usados for k in g["linhas"]}
    for k, ln in enumerate(ls):
        if k in dentro:
            ln["membro"], ln["grupo"] = membro, dentro[k]
        elif ln.get("membro") == membro:
            ln.pop("membro", None)
            ln.pop("grupo", None)
    reg = do_membro(e, membro)
    if reg is None:
        reg = {"nome": membro}
        lista(e).append(reg)
    reg["secao"] = secao
    reg["grupos"] = [{k: v for k, v in g.items() if k != "linhas"} for g in grupos]
    gravar_cantos(m, e, usados, dentro, cantos or {}, tol)
    return {"novas": novas, "trocadas": [f for f in trocadas if f in m.barras], "secao": secao, "grupos": por_grupo}


def barra_da_linha_no(m, ln, no: int, tol: float = 1.0) -> int | None:
    from nucleo.cantos import barras_no
    from nucleo.esboco_modelo.membros import _no_segmento
    for f, _ in barras_no(m, no):
        b = m.barras[f]
        if _no_segmento(m.juntas[b["i"]], ln["a"], ln["b"], tol) and _no_segmento(m.juntas[b["j"]], ln["a"], ln["b"],
                                                                                   tol):
            return f
    return None


def no_em(m, p, tol: float = 1.0) -> int | None:
    p = np.asarray(p, float)
    return next((j for j, q in m.juntas.items() if np.linalg.norm(np.asarray(q, float) - p) <= tol), None)


def gravar_cantos(m, e, grupos, de_linha: dict, cantos: dict, tol: float = 1.0):
    """Encontros das linhas do membro → e["cantos"]: a escolha da bolinha (específica) ou o padrão do grupo (auto).
    Escolha feita antes pelo botão Canto (sem "auto") é respeitada."""
    from nucleo import cantos as K
    ls = e["linhas"]
    for p, ks in encontros(ls, list(de_linha), tol):
        no = no_em(m, p, tol)
        if no is None or not K.e_encontro(m, no):
            continue
        atual = K.do_no(e, no)
        v = cantos.get(chave_ponto(p))
        auto = v is None
        if auto:
            if atual is not None and not atual.get("auto"):
                continue                                     # escolha específica (bolinha ou botão Canto)
            v = canto_padrao(grupos, de_linha, ks)
            if v is None:
                if atual is not None:
                    K.remover(m, e, no)
                continue
        ordem = [barra_da_linha_no(m, ls[k], no, tol) for k in v.get("ordem", ks) if k < len(ls)]
        ordem = [f for f in ordem if f is not None]
        if v["tratamento"] == "nenhum" and v.get("ligacao", "rigida") == "rigida" and not v.get("folga"):
            K.remover(m, e, no)
            continue
        K.definir(m, e, no, v["tratamento"], float(v.get("folga", 0.0)), v.get("ligacao", "rigida"), ordem,
                  bool(v.get("juntar")), auto=auto)


def canto_do_modelo(m, e, p, ks, tol: float = 1.0) -> dict | None:
    """Canto já gravado no nó do ponto p (botão Canto ou ✓ anterior) com a ordem em LINHAS (ks) — para o popup."""
    from nucleo import cantos as K
    no = no_em(m, p, tol)
    c = K.do_no(e, no) if no is not None else None
    if c is None:
        return None
    ls = e["linhas"]
    por_barra = {barra_da_linha_no(m, ls[k], no, tol): k for k in ks}
    ordem = [por_barra[f] for f in c.get("ordem", []) if f in por_barra]
    ordem += [k for k in ks if k not in ordem]
    return {**{k: c[k] for k in ("tratamento", "folga", "ligacao", "juntar")}, "ordem": ordem, "auto": c.get("auto")}


# ---- árvore ---------------------------------------------------------------------------------------------------------
def linhas_do_membro(e: dict, nome: str) -> dict:
    """{grupo: [índices das linhas]} do membro."""
    out: dict = {}
    for k, ln in enumerate(e.get("linhas", [])):
        if ln.get("membro") == nome:
            out.setdefault(ln.get("grupo") or "Grupo1", []).append(k)
    return out


def arvore(m) -> list[dict]:
    """[{"nome", "secao", "grupos": [(nome, cfg, [barras])], "barras": set}] dos membros com grupos que têm barras."""
    from nucleo.esboco_modelo.linhas import esboco_do_modelo
    e = esboco_do_modelo(m)
    out = []
    if not lista(e):
        return out
    ids = np.array(list(m.barras), int)
    PI = np.array([m.juntas[b["i"]] for b in m.barras.values()], float).reshape(-1, 3)
    PJ = np.array([m.juntas[b["j"]] for b in m.barras.values()], float).reshape(-1, 3)

    def barras_da_linha(m_, ln):                       # em lote (modelo grande: a árvore não pode demorar)
        return ids[_sobre(PI, ln) & _sobre(PJ, ln)].tolist()
    for reg in lista(e):
        por = linhas_do_membro(e, reg["nome"])
        gs, todas = [], set()
        cfgs = {g["nome"]: g for g in reg.get("grupos", [])}
        for nome in [g["nome"] for g in reg.get("grupos", [])] + [n for n in por if n not in cfgs]:
            fs = sorted({f for k in por.get(nome, []) for f in barras_da_linha(m, e["linhas"][k])} - todas)
            if fs:
                gs.append((nome, cfgs.get(nome) or grupo_novo(nome), fs))
                todas |= set(fs)
        if gs:
            out.append({"nome": reg["nome"], "secao": reg.get("secao", ""), "grupos": gs, "barras": todas})
    return out


def _sobre(P, ln, tol: float = 1.0) -> np.ndarray:
    """Pontos P (n×3) sobre o segmento da linha (mesmo teste de membros._no_segmento, em lote)."""
    a, b = np.asarray(ln["a"], float), np.asarray(ln["b"], float)
    L = float(np.linalg.norm(b - a))
    if L < 1e-12 or not len(P):
        return np.zeros(len(P), bool)
    u = (b - a) / L
    W = P - a
    s = W @ u
    return (s >= -tol) & (s <= L + tol) & (np.linalg.norm(W - s[:, None] * u, axis=1) <= tol)


def membro_das_barras(m, barras) -> str | None:
    """Nome do membro com grupos de alguma destas barras (editar pela árvore)."""
    from nucleo.esboco_modelo.linhas import esboco_do_modelo
    from nucleo.esboco_modelo.membros import barras_da_linha
    alvo = set(barras)
    for ln in esboco_do_modelo(m)["linhas"]:
        if ln.get("membro") and alvo & set(barras_da_linha(m, ln)):
            return ln["membro"]
    return None


# ---- .$2k -----------------------------------------------------------------------------------------------------------
def tabela_s2k(e: dict) -> tuple[str, list[dict]]:
    sim = {True: "Sim", False: "Nao"}
    return T_MEMBROS, [dict(Membro=x["nome"], Secao=x.get("secao") or "-", Grupo=g["nome"], Cardinal=g["cardinal"],
                            Ang=g["ang"], EspH=sim[bool(g.get("esp_h"))], EspV=sim[bool(g.get("esp_v"))],
                            Canto=sim[bool(g.get("canto"))], Tratamento=g.get("tratamento", "esquadria"),
                            Folga1=g.get("folga1", 0.0), Folga2=g.get("folga2", 0.0))
                       for x in lista(e) for g in x.get("grupos", [])]


def ler_s2k(linhas: list[dict]) -> list[dict]:
    out: list[dict] = []
    for r in linhas:
        nome = str(r["Membro"])
        reg = next((x for x in out if x["nome"] == nome), None)
        if reg is None:
            reg = {"nome": nome, "secao": "" if str(r.get("Secao", "-")) == "-" else str(r["Secao"]), "grupos": []}
            out.append(reg)
        reg["grupos"].append(grupo_novo(str(r["Grupo"]), int(float(r.get("Cardinal", 10))), float(r.get("Ang", 0)),
                                        esp_h=str(r.get("EspH")) == "Sim", esp_v=str(r.get("EspV")) == "Sim",
                                        canto=str(r.get("Canto")) == "Sim",
                                        tratamento=str(r.get("Tratamento", "esquadria")),
                                        folga1=float(r.get("Folga1", 0) or 0), folga2=float(r.get("Folga2", 0) or 0)))
    return out


def colunas_linha(ln: dict) -> dict:
    """Colunas Membro/Grupo da linha no .$2k ("-" = fora de grupo)."""
    return {"Membro": ln.get("membro") or "-", "Grupo": ln.get("grupo") or "-"}
