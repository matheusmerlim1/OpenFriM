"""Membro estrutural: linhas ↔ barras, alinhar, importar, mover e remover linhas; tabelas .$2k."""
from __future__ import annotations
import numpy as np
from nucleo.esboco_modelo.regenerar import texto_refs
from nucleo.esboco_modelo.planos import T_ACESSORIOS, T_ARCOS, T_CANTOS, T_CHAPAS, T_COTAS, T_ESBOCOS, T_LINHAS, T_PLANOS, T_PONTOS, T_RELACOES
from nucleo.esboco_modelo.linhas import adicionar_linha, esboco_do_modelo, nova_linha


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
                      ang: float | None = None, material: str | None = None) -> dict:
    """Linhas do esboço → barras com o perfil (ligando nas pontas/meios como a importação IGES). Linha que já era
    membro troca o perfil das barras dela. cardinal (ponto de inserção do SAP2000, 1–11) e ang (rotação do perfil em
    torno do eixo, graus) valem para as barras novas e as trocadas — como "Localizar perfil" e "Ângulo de rotação"
    do SOLIDWORKS. material: aço do perfil (None = o da seção existente ou A36). Devolve {"novas", "trocadas",
    "secao"}."""
    from nucleo.modelador import secao_para
    perfil = secao_para(m, perfil, material)                   # seção = perfil + material (cria se preciso)
    ls = esboco_do_modelo(m)["linhas"]
    for k in indices:
        if ls[k].get("construcao"):
            raise ValueError(f"L{k + 1} é linha de construção — não vira membro (desmarque Construção)")
    novas, trocadas = aplicar_perfil_trechos(m, [(ls[k]["a"], ls[k]["b"]) for k in indices], perfil, tol)
    for k in indices:
        ls[k]["perfil"] = perfil
    alinhar_barras(m, list(novas) + trocadas, cardinal, ang)
    return {"novas": novas, "trocadas": trocadas, "secao": perfil}


def barras_no_trecho(m, a, b, tol: float = 1.0) -> list[int]:
    """Barras com as duas pontas sobre o segmento a–b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    return [f for f, br in m.barras.items()
            if _no_segmento(m.juntas[br["i"]], a, b, tol) and _no_segmento(m.juntas[br["j"]], a, b, tol)]


def aplicar_perfil_trechos(m, trechos, perfil: str, tol: float = 1.0) -> tuple[list[int], list[int]]:
    """Membro estrutural num conjunto de trechos (linhas ou segmentos de arco) → (novas, trocadas).

    Um trecho nunca fica com dois perfis (pedido de 10/dez): as barras que já estão sobre ele trocam de perfil (o
    anterior é substituído), só a parte sem barra ganha barra nova, e barras repetidas (mesmos dois nós) que sobrarem
    de partições são removidas."""
    from nucleo.modelador import importar_linhas, remover_barra
    trechos = [(np.asarray(a, float), np.asarray(b, float)) for a, b in trechos]
    trocadas, faltam = [], []
    for a, b in trechos:
        fs = barras_no_trecho(m, a, b, tol)
        coberto = sum(float(np.linalg.norm(m.juntas[m.barras[f]["j"]] - m.juntas[m.barras[f]["i"]])) for f in fs)
        if coberto < float(np.linalg.norm(b - a)) - tol:
            faltam.append((a, b))
        for f in fs:
            if f not in trocadas:
                m.barras[f]["secao"] = perfil
                trocadas.append(f)
    novas = importar_linhas(m, faltam, perfil, tol=tol) if faltam else []
    for a, b in trechos:                                       # pedaços de barras antigas partidas pelas novas
        for f in barras_no_trecho(m, a, b, tol):
            if m.barras[f]["secao"] != perfil:
                m.barras[f]["secao"] = perfil
                trocadas.append(f)
    vistos: dict = {}
    for f in sorted(m.barras):                                 # mesmo par de nós: fica a barra mais antiga
        par = frozenset((m.barras[f]["i"], m.barras[f]["j"]))
        if par in vistos:
            remover_barra(m, f)
        else:
            vistos[par] = f
    novas = [f for f in novas if f in m.barras]
    trocadas = [f for f in dict.fromkeys(trocadas) if f in m.barras and f not in novas]
    return novas, trocadas


def alinhar_barras(m, barras, cardinal: int | None = None, ang: float | None = None):
    """Ponto de inserção e rotação do perfil nas barras (None = não muda); a rotação soma o giro próprio da barra
    (b["giro"], nucleo.giro_barra) — editar o membro não desfaz o giro barra a barra."""
    from nucleo.modelador import INSERCAO
    if cardinal is not None and cardinal not in INSERCAO.values():
        raise ValueError(f"ponto de inserção inválido: {cardinal}")
    for f in barras:
        if cardinal is not None:
            m.barras[f]["cardinal"] = int(cardinal)
        if ang is not None:
            m.barras[f]["ang"] = (float(ang) + float(m.barras[f].get("giro", 0.0) or 0.0)) % 360.0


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
    from nucleo.esboco_rel import ao_dividir_linha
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
    com o perfil dela — assim dá para selecionar, trocar o perfil ou apagar pelo esboço. Devolve quantas entraram.
    Candidatas pela grade espacial (nucleo/esboco_modelo/grade.py, 17/dez); o teste exato é o mesmo de antes."""
    from nucleo.esboco_modelo.grade import GradeSegmentos, barras_curtas, limites_celulas, tamanho_celula
    e = esboco_do_modelo(m)
    ls = e["linhas"]
    nb = len(m.barras)                                 # contas em lote (numpy): modelo grande abre rápido (16/dez)
    if not nb:
        return 0
    A = np.zeros((len(ls) + nb, 3))
    B = np.zeros((len(ls) + nb, 3))
    nc = 0
    J = np.array([m.juntas[b[k]] for b in m.barras.values() for k in ("i", "j")], float).reshape(-1, 2, 3)
    r = np.sqrt(2.0) * tol * 1.001 + 1e-9               # ponto "na linha": a ≤ tol do eixo e ≤ tol além da ponta
    grade = GradeSegmentos(tamanho_celula(J[:, 0], J[:, 1], tol), r)

    def poe(ln, lohi=None):
        nonlocal nc
        A[nc], B[nc] = ln["a"], ln["b"]
        grade.por(nc, A[nc], B[nc], lohi)
        nc += 1
    for ln in ls:
        if ln["perfil"]:
            poe(ln)
    sem = [ln for ln in ls if not ln["perfil"]]
    SA = np.array([ln["a"] for ln in sem], float).reshape(-1, 3)
    SB = np.array([ln["b"] for ln in sem], float).reshape(-1, 3)
    grade_sem = GradeSegmentos(grade.h, r)
    for k in range(len(sem)):
        grade_sem.por(k, SA[k], SB[k])
    livre = np.ones(len(sem), bool)
    n = 0
    ja = _cobertas_lote(J, grade, A, B, nc, tol)       # já cobertas pelas linhas com perfil de antes (rodada 2)
    curta = barras_curtas(J, tol)
    LO, HI = limites_celulas(J[:, 0], J[:, 1], grade.h, grade.r)     # células das linhas novas (= pontas da barra)
    for kb, ((f, b), (a, c), cob, cu) in enumerate(zip(m.barras.items(), J, ja.tolist(), curta.tolist())):
        if cu or cob:
            continue
        cand = grade.candidatos(a)
        if cand:
            ci = np.asarray(cand)
            if _cobre(a, c, A[ci], B[ci], tol).any():
                continue
        ks = []
        cand = grade_sem.candidatos(a)
        if cand:
            ci = np.asarray(cand)
            ks = ci[livre[ci] & _cobre(a, c, SA[ci], SB[ci], tol)]
        if len(ks) and np.linalg.norm(SB[ks[0]] - SA[ks[0]]) - np.linalg.norm(c - a) <= tol:
            sem[ks[0]]["perfil"] = b["secao"]          # a linha sem perfil era exatamente esta barra
            livre[ks[0]] = False
            poe(sem[ks[0]])
            continue
        ln = {"id": e["prox_id"], "a": np.asarray(m.juntas[b["i"]], float).copy(),
              "b": np.asarray(m.juntas[b["j"]], float).copy(),
              "plano": "Modelo", "perfil": b["secao"], "construcao": False, "centro": False}
        e["prox_id"] += 1                              # id direto: nova_linha chamaria garantir() a cada linha (O(n²))
        ls.append(ln)
        poe(ln, (LO[kb], HI[kb]))
        n += 1
    return n



def _cobertas_lote(J, grade, A, B, nc0: int, tol) -> np.ndarray:
    """Barras (J[k] = pontas) cobertas por alguma das nc0 primeiras linhas da grade — o mesmo teste de _cobre, em
    lote sobre todos os pares (barra, candidata). Linha nova só acrescenta cobertura: barra coberta aqui seria
    pulada no laço; as outras seguem o laço como antes. 17 000 chamadas de _cobre → uma (rodada 2 de tempo)."""
    ib, il = grade.candidatos_lote(J[:, 0], nc0)
    out = np.zeros(len(J), bool)
    if len(ib):
        a, c, Ak, Bk = J[ib, 0], J[ib, 1], A[il], B[il]
        lo = np.minimum(Ak, Bk) - tol
        hi = np.maximum(Ak, Bk) + tol
        k = np.flatnonzero(np.all((a >= lo) & (a <= hi) & (c >= lo) & (c <= hi), axis=1))
        ok = _nos_segmentos(a[k], Ak[k], Bk[k], tol) & _nos_segmentos(c[k], Ak[k], Bk[k], tol)
        out[ib[k[ok]]] = True
    return out


def _cobre(a, c, A, B, tol) -> np.ndarray:
    """Segmentos A[k]–B[k] que contêm os dois pontos a e c. Antes, filtro pela caixa envolvente (barato), para o
    teste exato só rodar nos poucos candidatos — andaime de milhares de tubos abre em fração de segundo."""
    lo = np.minimum(A, B) - tol
    hi = np.maximum(A, B) + tol
    k = np.flatnonzero(np.all((a >= lo) & (a <= hi) & (c >= lo) & (c <= hi), axis=1))
    out = np.zeros(len(A), bool)
    if len(k):
        out[k] = _nos_segmentos(a, A[k], B[k], tol) & _nos_segmentos(c, A[k], B[k], tol)
    return out


def _nos_segmentos(p, A, B, tol) -> np.ndarray:
    """_no_segmento de um ponto contra vários segmentos A[k]–B[k] de uma vez (segmento nulo → False)."""
    V = B - A
    L = np.linalg.norm(V, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        U = V / L[:, None]
        W = p - A
        s = np.einsum("ij,ij->i", W, U)
        # produto vetorial à mão: as mesmas contas do np.cross (bit a bit), sem o custo dele por chamada (17/dez)
        C = np.empty_like(W)
        C[:, 0] = W[:, 1] * U[:, 2] - W[:, 2] * U[:, 1]
        C[:, 1] = W[:, 2] * U[:, 0] - W[:, 0] * U[:, 2]
        C[:, 2] = W[:, 0] * U[:, 1] - W[:, 1] * U[:, 0]
        d = np.linalg.norm(C, axis=1)
        return (s >= -tol) & (s <= L + tol) & (d <= tol)


def remover_linhas(m, indices, apagar_barras: bool = False, tol: float = 1.0) -> dict:
    """Apaga linhas do esboço; com apagar_barras, também as barras que estão sobre as linhas que eram membro (e os
    nós que ficarem soltos, sem apoio nem carga). Devolve {"linhas": n, "barras": [...]}."""
    from nucleo.modelador import remover_barra, remover_no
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
    from nucleo.esboco_rel import limpar_referencias
    m.esboco["linhas"] = [ln for k, ln in enumerate(ls) if k not in fora]
    limpar_referencias(m.esboco)
    return {"linhas": len(fora), "barras": barras}


# ---- .$2k ----------------------------------------------------------------------------------------------------
def _vec(txt) -> list:
    return [float(x) for x in str(txt).split(",")] if str(txt) not in ("", "-") else []


def _acessorios(e) -> list[dict]:
    from nucleo.acessorios import linhas_s2k
    return linhas_s2k(e)


def _pts(lst) -> str:
    """[[x, y, z, d], ...] → "x,y,z,d;..." (furos e chanfros da chapa)."""
    return ";".join(",".join(f"{float(v):.6g}" for v in q) for q in lst or []) or "-"


def tabelas_s2k(m) -> list[tuple[str, list[dict]]]:
    e = esboco_do_modelo(m)
    pl = [dict(Nome=p.nome, Ox=p.origem[0], Oy=p.origem[1], Oz=p.origem[2], Ux=p.u[0], Uy=p.u[1], Uz=p.u[2],
               Vx=p.v[0], Vy=p.v[1], Vz=p.v[2], Refs=texto_refs(p)) for p in e["planos"]]
    li = [dict(Linha=k + 1, Plano=ln["plano"] or "-", X1=ln["a"][0], Y1=ln["a"][1], Z1=ln["a"][2], X2=ln["b"][0],
               Y2=ln["b"][1], Z2=ln["b"][2], Perfil=ln["perfil"] or "-", Id=ln["id"], Esboco=ln.get("esboco") or "-",
               Construcao="Centro" if ln.get("centro") else ("Sim" if ln.get("construcao") else "Nao"),
               **_ref_perfil(ln))
          for k, ln in enumerate(e["linhas"])]
    ar = [dict(Id=o["id"], Plano=o["plano"] or "-", Cx=o["c"][0], Cy=o["c"][1], Cz=o["c"][2], Ax=o["a"][0],
               Ay=o["a"][1], Az=o["a"][2], Bx=o["b"][0], By=o["b"][1], Bz=o["b"][2], Nx=o["n"][0], Ny=o["n"][1],
               Nz=o["n"][2], Circulo="Sim" if o.get("circulo") else "Nao",
               Construcao="Sim" if o.get("construcao") else "Nao", Perfil=o.get("perfil") or "-",
               Esboco=o.get("esboco") or "-") for o in e["arcos"]]
    po = [dict(Id=o["id"], Plano=o["plano"] or "-", X=o["p"][0], Y=o["p"][1], Z=o["p"][2], Esboco=o.get("esboco") or "-")
          for o in e["pontos"]]
    es = [dict(Nome=s["nome"], Plano=s["plano"]) for s in e.get("esbocos", [])]

    def base(x):
        return "-" if x.get("base") is None else ",".join(f"{v:.9g}" for q in x["base"] for v in q)
    re_ = [dict(Tipo=r["tipo"], Refs=";".join(r["refs"]), Base=base(r), Modo=r.get("modo", "-")) for r in e["relacoes"]]
    co = [dict(Tipo=c["tipo"], Refs=";".join(c["refs"]), Valor=c["valor"], Base=base(c), Alvo=c.get("alvo", 0.0),
               Pos="-" if c.get("pos") is None else ",".join(f"{v:.9g}" for v in c["pos"]))
          for c in e["cotas"]]
    return [(T_PLANOS, pl), (T_LINHAS, li), (T_ARCOS, ar), (T_PONTOS, po), (T_RELACOES, re_), (T_COTAS, co),
            (T_ESBOCOS, es), (T_CHAPAS, [dict(Nome=c["nome"], Esboco=c.get("esboco") or "-", Espessura=c["espessura"],
                                              Direcao=c["direcao"], Inverter="Sim" if c.get("inverter") else "Nao",
                                              Material=c["material"], Tipo=c["tipo"], Malha=c.get("malha", 0.0),
                                              Ligacao=c.get("ligacao", "soldada"),
                                              Cortes=";".join(c.get("cortes") or []) or "-",
                                              Furos=_pts(c.get("furos_assist")), Chanfros=_pts(c.get("chanfros")),
                                              FurosEsboco=_furos_esboco(c), **_barras_carga(c),
                                              Regioes="-" if c.get("regioes") is None else
                                              ";".join(str(k) for k in c["regioes"]) or "nenhuma")
                                         for c in e.get("chapas", [])]),
            (T_CANTOS, [dict(No=c["no"], Tratamento=c["tratamento"], Folga=c["folga"], Ligacao=c["ligacao"],
                             Ordem=";".join(str(f) for f in c["ordem"]), Juntar="Sim" if c.get("juntar") else "Nao")
                        for c in e.get("cantos", [])]),
            (T_ACESSORIOS, _acessorios(e)), _trelicas(e)]


def _barras_carga(c) -> dict:
    """Chapa / Área de barras: Barras "1;2;3" e Carga "padrão|direção|q" (ou "-")."""
    cg = c.get("carga")
    return {"Barras": ";".join(str(f) for f in c.get("barras") or []) or "-",
            "Carga": f"{cg['padrao']}|{cg['dir']}|{cg['q']!r}" if cg else "-"}


def _furos_esboco(c) -> str:
    from nucleo.furos_esboco import texto
    return texto(c)


def _ref_perfil(ln) -> dict:
    """Aresta de perfil (RefPerfil "barra:k:n") e linha convertida (RefLinha = id da origem), ou "-"."""
    from nucleo.arestas_perfil import texto
    return {"RefPerfil": texto(ln["ref_perfil"]) if ln.get("ref_perfil") else "-",
            "RefLinha": ln["ref_linha"]["id"] if ln.get("ref_linha") else "-"}


def _trelicas(e) -> tuple[str, list[dict]]:
    from nucleo.trelica3d import TABELA, linhas_s2k
    return TABELA, linhas_s2k(e)
