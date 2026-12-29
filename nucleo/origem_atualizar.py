"""Atualizar a análise com o documento de origem relido (SOLIDWORKS, IGES ou SAP2000) — pedidos de 15 e 16/dez:
"se houver alteração ... perguntar se deseja alterar o modelo; se sim, já considerar os perfis igual e já atribuir os
mesmos fatores, material e carregamento".

atualizar(velho, novo) leva para o modelo refeito do documento (`novo`) o que o usuário tinha no modelo (`velho`):

- barras IGUAIS (as duas pontas no mesmo lugar, em qualquer ordem): ficam com TUDO o que a barra tinha no modelo —
  perfil (seção), rótulas, ponto de inserção (cardinal), ângulo do perfil, deslocamento de nó (jt_off), modificadores
  de propriedade (mod), divisão nos nós (malha_nos), cabo, excentricidade da abraçadeira (exc_j) e qualquer outro
  campo guardado na barra; a barra é virada para o sentido que tinha (cargas, rótulas e ângulo valem igual). A
  definição da seção (com o material dela e os modificadores da seção) e o material vêm do modelo;
- barras novas ficam com o perfil do documento; barras que sumiram vão para os avisos;
- perfis_do_arquivo=True (botão "Usar perfis do arquivo", 16/dez): as barras iguais ficam com o perfil (seção) do
  documento — a definição da seção vem do documento, com o material que a barra tinha no modelo; fatores, cargas e o
  resto continuam do modelo;
- apoios, atrito, links, cargas (nós, barras, pontuais, recalques, deformações), padrões, casos, combinações, fonte
  de massa, grupos, fadiga, preferências, verificação e cores — casando nós e barras pela posição.

Casamento por KD-tree (scipy) e dicionário de pares de nós: andaime de ~11 mil barras atualiza em segundos (antes,
busca O(n²) em Python)."""
from __future__ import annotations

import copy

import numpy as np

FIXOS = ("i", "j", "t")                       # campos da barra que não vêm do modelo velho (nós e carimbo de tempo)


def _copia(v):
    return copy.deepcopy(v) if isinstance(v, (dict, list, np.ndarray)) else v


class Casamento:
    """Nós e barras do modelo velho → do modelo novo, pela posição (tolerância `tol` mm)."""

    def __init__(self, velho, novo, tol: float):
        self.no: dict[int, int] = {}
        ids_n = list(novo.juntas)
        ids_v = list(velho.juntas)
        if ids_n and ids_v:
            from scipy.spatial import cKDTree
            P = np.array([novo.juntas[k] for k in ids_n], float).reshape(-1, 3)
            Q = np.array([velho.juntas[k] for k in ids_v], float).reshape(-1, 3)
            d, k = cKDTree(P).query(Q, distance_upper_bound=tol)
            self.no = {v: ids_n[int(kk)] for v, dd, kk in zip(ids_v, d, k) if dd <= tol}
        par: dict[tuple[int, int], int] = {}
        for g, b in novo.barras.items():
            par.setdefault((b["i"], b["j"]), g)
        self.barra: dict[int, tuple[int, bool]] = {}           # f velho → (g novo, invertida)
        usadas = set()
        for f, b in velho.barras.items():
            i, j = self.no.get(b["i"]), self.no.get(b["j"])
            if i is None or j is None:
                continue
            for chave, inv in (((i, j), False), ((j, i), True)):
                g = par.get(chave)
                if g is not None and g not in usadas:
                    usadas.add(g)
                    self.barra[f] = (g, inv)
                    break


def _inverter(m, g: int):
    """Vira a barra g (I↔J) levando rótulas, deslocamentos de nó e as cargas dela no próprio modelo."""
    b = m.barras[g]
    L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
    b["i"], b["j"] = b["j"], b["i"]
    b["rel_i"], b["rel_j"] = b.get("rel_j", ()), b.get("rel_i", ())
    if b.get("mola"):                              # molas das liberações: I ↔ J
        b["mola"] = {k[:-1] + {"I": "J", "J": "I"}[k[-1]]: v for k, v in b["mola"].items()}
    if b.get("jt_off"):
        b["jt_off"]["i"], b["jt_off"]["j"] = b["jt_off"]["j"], b["jt_off"]["i"]
    for p in m.padroes.values():
        for c in p.barras:
            if c.barra == g:
                c.trechos = [(L - bb, L - a, qb, qa) for a, bb, qa, qb in c.trechos]
        for c in p.pontos + getattr(p, "momentos", []):
            if c.barra == g:
                c.dist = L - c.dist


LOCAIS = ("curvaturas", "distorcoes", "curvaturas_var")    # cargas em eixos locais 2/3 (e 1) da barra


def _eixos_locais(novo, gs) -> dict:
    """Eixos (como o SAP2000 os vê) das barras gs que têm deformação imposta em eixo local nos padrões do documento."""
    com = {c[0] for p in novo.padroes.values() for n in LOCAIS for c in getattr(p, n, [])} & set(gs)
    return {g: novo.eixos_sap(g) for g in com}


def _reorientar(novo, ax0: dict, inv: set):
    """erros-48: gradiente, distorção e torção impostos dos padrões do documento acompanham a barra virada (I↔J) ou
    girada (ângulo do modelo): a curvatura média (a2·e2 + a3·e3) é a mesma em eixos globais; a distorção
    (γ12·e2 + γ13·e3), a torção (κ1·e1) e a variação a(j) − a(i) trocam de sinal com I↔J. Antes só as distâncias
    das cargas viravam e γ12, a3 etc. ficavam com o sinal do documento (outra deformação)."""
    if not ax0:
        return
    ax1 = {g: novo.eixos_sap(g) for g in ax0}

    def proj(g, v):
        return float(v @ ax1[g][1]), float(v @ ax1[g][2])

    def vet(g, a2, a3, s=1.0):
        return s * (a2 * ax0[g][1] + a3 * ax0[g][2])

    for p in novo.padroes.values():
        if getattr(p, "curvaturas", None):
            p.curvaturas = [(f, *proj(f, vet(f, a2, a3))) if f in ax0 else (f, a2, a3) for f, a2, a3 in p.curvaturas]
        if getattr(p, "curvaturas_var", None):
            p.curvaturas_var = [(f, *proj(f, vet(f, a2, a3, -1.0 if f in inv else 1.0))) if f in ax0 else (f, a2, a3)
                                for f, a2, a3 in p.curvaturas_var]
        if getattr(p, "distorcoes", None):
            novas = []
            for f, g2, g3, k1 in p.distorcoes:
                if f in ax0:
                    s = -1.0 if f in inv else 1.0
                    g2, g3 = proj(f, vet(f, g2, g3, s))
                    k1 = float(s * k1 * ax0[f][0] @ ax1[f][0])
                novas.append((f, g2, g3, k1))
            p.distorcoes = novas


def _ponto_em_barra(novo, pt, tol: float):
    """(barra, distância a partir de I) do modelo novo que passa pelo ponto; None se nenhuma (contas em lote)."""
    if not novo.barras:
        return None
    gs = list(novo.barras)
    A = np.array([novo.juntas[novo.barras[g]["i"]] for g in gs], float)
    Z = np.array([novo.juntas[novo.barras[g]["j"]] for g in gs], float)
    V = Z - A
    L = np.linalg.norm(V, axis=1)
    ok = L > 1e-9
    s = np.where(ok, np.einsum("ij,ij->i", pt - A, V) / np.where(ok, L, 1.0), np.inf)
    perto = A + V / np.where(ok, L, 1.0)[:, None] * s[:, None]
    dist = np.linalg.norm(perto - pt, axis=1)
    k = np.flatnonzero(ok & (s >= -tol) & (s <= L + tol) & (dist <= tol))
    if not len(k):
        return None
    k = int(k[0])
    return gs[k], float(min(max(s[k], 0.0), L[k]))


def _material_do_modelo(velho, novo, mat_por_secao: dict):
    """perfis_do_arquivo: a seção do documento fica com o material que as barras dela tinham no modelo (o mais
    usado, se divergirem); a definição do material vem do modelo."""
    from collections import Counter
    for s, mats in mat_por_secao.items():
        mat = Counter(x for x in mats if x).most_common(1)
        if not mat or s not in novo.secoes:
            continue
        mat = mat[0][0]
        if mat in velho.materiais:
            novo.materiais[mat] = copy.deepcopy(velho.materiais[mat])
        if mat in novo.materiais:
            novo.secoes[s]["Material"] = mat


def _barras(velho, novo, cas: Casamento, perfis_do_arquivo: bool = False) -> int:
    """Barras iguais recebem os campos do modelo velho (o perfil do documento, se perfis_do_arquivo); devolve
    quantas tinham outro perfil no documento."""
    outro = 0
    usadas = set()
    mat_por_secao: dict[str, list] = {}
    for f, (g, _inv) in cas.barra.items():
        vb, nb = velho.barras[f], novo.barras[g]
        if nb.get("secao") != vb.get("secao"):
            outro += 1
        d = {k: _copia(v) for k, v in vb.items() if k not in FIXOS}
        d.update(i=nb["i"], j=nb["j"])
        if "t" in nb:
            d["t"] = nb["t"]
        if perfis_do_arquivo and nb.get("secao") in novo.secoes:
            d["secao"] = nb["secao"]
            mat_por_secao.setdefault(nb["secao"], []).append(velho.secoes.get(vb.get("secao"), {}).get("Material"))
        else:
            usadas.add(vb.get("secao"))
        novo.barras[g] = d
    _material_do_modelo(velho, novo, mat_por_secao)
    for s in usadas:
        if s in velho.secoes:
            novo.secoes[s] = copy.deepcopy(velho.secoes[s])
            mat = velho.secoes[s].get("Material")
            if mat in velho.materiais:
                novo.materiais[mat] = copy.deepcopy(velho.materiais[mat])
    return outro


def _perfil_no_esboco(novo, trocadas: list[int], tol: float):
    """Linhas do esboço com perfil que cobrem uma barra cujo perfil mudou passam a ter o perfil da barra."""
    ls = [ln for ln in (getattr(novo, "esboco", None) or {}).get("linhas", []) if ln.get("perfil")]
    if not ls or not trocadas:
        return
    from nucleo.esboco_modelo.linhas_barras import _cobre
    A = np.array([ln["a"] for ln in ls], float)
    B = np.array([ln["b"] for ln in ls], float)
    for g in trocadas:
        b = novo.barras[g]
        for k in np.flatnonzero(_cobre(novo.juntas[b["i"]], novo.juntas[b["j"]], A, B, tol)):
            ls[int(k)]["perfil"] = b["secao"]


def _cargas(velho, novo, cas: Casamento, tol: float, av: list[str]) -> int:
    """Padrões do modelo velho (substituem os de mesmo nome do documento). Devolve quantas cargas não foram levadas."""
    perdidas = 0
    for nome, p in velho.padroes.items():
        q = copy.copy(p)
        q.nos, q.barras, q.pontos, q.recalques, q.deformacoes, q.areas = [], [], [], [], [], []
        q.momentos = []
        q.curvaturas = [(cas.barra[f][0], a2, a3) for f, a2, a3 in getattr(p, "curvaturas", []) if f in cas.barra]
        q.distorcoes = [(cas.barra[c[0]][0], *c[1:]) for c in getattr(p, "distorcoes", []) if c[0] in cas.barra]
        q.curvaturas_var = [(cas.barra[c[0]][0], *c[1:]) for c in getattr(p, "curvaturas_var", []) if c[0] in cas.barra]
        for j, F in p.nos:
            if j in cas.no:
                q.nos.append((cas.no[j], F.copy()))
            else:
                perdidas += 1
                av.append(f"{nome}: carga no nó {j} não levada (o nó não existe mais)")
        for j, U in getattr(p, "recalques", []):
            if j in cas.no:
                q.recalques.append((cas.no[j], U.copy()))
            else:
                perdidas += 1
                av.append(f"{nome}: recalque no nó {j} não levado (o nó não existe mais)")
        for f, e in getattr(p, "deformacoes", []):
            if f in cas.barra:
                q.deformacoes.append((cas.barra[f][0], e))
            else:
                perdidas += 1
                av.append(f"{nome}: deformação imposta na barra {f} não levada (a barra mudou)")
        for c in p.barras:
            if c.barra in cas.barra:                   # barra igual, já virada para o sentido do modelo velho
                c2 = copy.deepcopy(c)
                c2.barra = cas.barra[c.barra][0]
                q.barras.append(c2)
            else:
                perdidas += 1
                av.append(f"{nome}: carga na barra {c.barra} não levada (a barra mudou)")
        for c, lst in [(c, q.pontos) for c in p.pontos] + [(c, q.momentos) for c in getattr(p, "momentos", [])]:
            if c.barra in cas.barra:
                alvo = (cas.barra[c.barra][0], c.dist)
            else:
                b = velho.barras[c.barra]
                pi, pj = velho.juntas[b["i"]], velho.juntas[b["j"]]
                alvo = _ponto_em_barra(novo, pi + (pj - pi) / np.linalg.norm(pj - pi) * c.dist, tol)
            if alvo is None:
                perdidas += 1
                av.append(f"{nome}: carga pontual na barra {c.barra} não levada")
            else:
                c2 = copy.deepcopy(c)
                c2.barra, c2.dist = alvo
                lst.append(c2)
        if getattr(p, "areas", None):
            perdidas += len(p.areas)
            av.append(f"{nome}: {len(p.areas)} carga(s) de área não levada(s) — refaça nas áreas do modelo novo")
        novo.padroes[nome] = q
    return perdidas


def _por_barra(velho, novo, cas: Casamento):
    """Grupos, fadiga, atrito e links: o que o modelo guarda fora da barra, por nº de barra ou de nó."""
    for gr, fs in velho.grupos.items():
        novo.grupos[gr] = sorted(set(novo.grupos.get(gr, [])) | {cas.barra[f][0] for f in fs if f in cas.barra})
    if getattr(velho, "fadiga", None):
        fad = copy.deepcopy(velho.fadiga)
        if isinstance(fad.get("barras"), dict):
            fad["barras"] = {cas.barra[f][0]: c for f, c in fad["barras"].items() if f in cas.barra}
        novo.fadiga = fad
    for j, mu in (getattr(velho, "atrito", None) or {}).items():
        if j in cas.no:
            novo.atrito[cas.no[j]] = mu
    for j, ch in (getattr(velho, "chumbadores", None) or {}).items():
        if j in cas.no and cas.no[j] in novo.restricoes:
            novo.chumbadores[cas.no[j]] = copy.deepcopy(ch)
    for j, sp in (getattr(velho, "sapatas", None) or {}).items():       # sapatas (22/dez)
        if j in cas.no and cas.no[j] in novo.restricoes:
            novo.sapatas[cas.no[j]] = copy.deepcopy(sp)
    pares = {frozenset((lk["i"], lk["j"])) for lk in novo.links.values()}
    for lk in (getattr(velho, "links", None) or {}).values():
        i, j = cas.no.get(lk["i"]), cas.no.get(lk["j"])
        if i is None or j is None or frozenset((i, j)) in pares:
            continue
        k = max(novo.links, default=0) + 1
        novo.links[k] = {**copy.deepcopy(lk), "i": i, "j": j}
        pares.add(frozenset((i, j)))
        if lk.get("prop") in velho.props_link and lk["prop"] not in novo.props_link:
            novo.props_link[lk["prop"]] = copy.deepcopy(velho.props_link[lk["prop"]])


def atualizar(velho, novo, tol: float = 5.0, resumo: dict | None = None, perfis_do_arquivo: bool = False) -> list[str]:
    """Leva para `novo` (refeito do documento) o que o usuário pôs em `velho`. Devolve os avisos; `resumo` (dict),
    se dado, recebe: iguais, perfil_do_modelo (barras em que o documento trazia outro perfil), novas, removidas,
    cargas_nao_levadas. perfis_do_arquivo=True: as barras iguais ficam com o perfil do documento (o resumo traz
    perfil_do_arquivo=True e perfil_do_modelo conta as barras que mudaram de perfil)."""
    av: list[str] = []
    cas = Casamento(velho, novo, tol)
    ax0 = _eixos_locais(novo, [g for g, _ in cas.barra.values()])
    for _f, (g, inv) in cas.barra.items():
        if inv:
            _inverter(novo, g)
    antes = {g: novo.barras[g].get("secao") for g, _ in cas.barra.values()}
    outro = _barras(velho, novo, cas, perfis_do_arquivo)
    _reorientar(novo, ax0, {g for g, inv in cas.barra.values() if inv})
    _perfil_no_esboco(novo, [g for g, s in antes.items() if novo.barras[g].get("secao") != s], tol)
    for n, r in velho.restricoes.items():
        if n in cas.no:
            novo.restricoes[cas.no[n]] = r
        else:
            av.append(f"apoio do nó {n} {np.round(velho.juntas[n]).tolist()}: o nó não existe mais")
    perdidas = _cargas(velho, novo, cas, tol, av)
    _por_barra(velho, novo, cas)
    novo.combos = {**novo.combos, **copy.deepcopy(velho.combos)}
    novo.casos = {**novo.casos, **copy.deepcopy(velho.casos)}
    if getattr(velho, "massa", None):
        novo.massa = copy.deepcopy(velho.massa)
    for nome in ("preferencias_aco", "verificacao", "cores", "titulos_vista", "detalhamento"):
        if getattr(velho, nome, None):
            setattr(novo, nome, copy.deepcopy(getattr(velho, nome)))
    novo.materiais.update({k: copy.deepcopy(v) for k, v in velho.materiais.items() if k not in novo.materiais})
    sumiram = [f for f in velho.barras if f not in cas.barra]
    if sumiram:
        lista = ", ".join(velho.nome_barra(f) for f in sumiram[:20]) + ("…" if len(sumiram) > 20 else "")
        av.append(f"{len(sumiram)} barra(s) do modelo não existem mais no documento: {lista}")
    if getattr(velho, "areas", None):
        av.append(f"{len(velho.areas)} área(s) (chapas/cascas) do modelo não foram levadas — confira")
    if (velho.esboco or {}).get("trelicas"):
        av.append("features (andaime/torre/treliça) desenhadas no modelo não foram refeitas — confira")
    if resumo is not None:
        resumo.update(iguais=len(cas.barra), perfil_do_modelo=outro, novas=len(novo.barras) - len(cas.barra),
                      removidas=len(sumiram), cargas_nao_levadas=perdidas)
        if perfis_do_arquivo:
            resumo["perfil_do_arquivo"] = True
    return av


def texto_resumo(r: dict) -> str:
    """Resumo da atualização para o usuário (linhas curtas: a caixa de mensagem não corta)."""
    if r.get("perfil_do_arquivo"):
        linhas = [f"• {r.get('iguais', 0)} barra(s) iguais: perfil do arquivo; material, fatores e cargas do modelo"]
        if r.get("perfil_do_modelo"):
            linhas.append(f"   (em {r['perfil_do_modelo']} delas o perfil mudou para o do arquivo)")
    else:
        linhas = [f"• {r.get('iguais', 0)} barra(s) iguais: perfil, material, fatores e cargas do modelo mantidos"]
    if r.get("perfil_do_modelo") and not r.get("perfil_do_arquivo"):
        linhas.append(f"   (em {r['perfil_do_modelo']} delas o documento traz outro perfil; ficou o do modelo)")
    linhas.append(f"• {r.get('novas', 0)} barra(s) nova(s): perfil do documento")
    linhas.append(f"• {r.get('removidas', 0)} barra(s) removida(s) (não existem mais no documento)")
    linhas.append(f"• {r.get('cargas_nao_levadas', 0)} carga(s) não levada(s)")
    return "\n".join(linhas)
