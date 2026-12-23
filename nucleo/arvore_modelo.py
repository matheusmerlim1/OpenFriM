"""Conteúdo da árvore do modelo (FeatureManager do SOLIDWORKS) sem Qt: planos e as linhas de esboço de cada um,
membros estruturais agrupados por perfil + alinhamento, materiais. A interface (interface/estudo.py) só desenha."""
from __future__ import annotations

import numpy as np

from .esboco import ESBOCO_3D, Plano, esboco_do_modelo, planos_do_modelo
from .modelador import NOME_INSERCAO

TOL = 1.0


def no_plano(plano: Plano, *pts, tol: float = TOL) -> bool:
    return all(abs(plano.distancia(np.asarray(q, float))) < tol for q in pts)


def _do_plano(m, plano: Plano, o: dict, *pts) -> bool:
    """Entidade SEM esboço (vinda das barras / IGES / SOLIDWORKS) que fica no plano: pelo nome do plano dela ou, sem
    nome conhecido, pela geometria. As de um esboço aparecem no item do esboço (``esbocos``)."""
    nome = o.get("plano", "")
    if nome == ESBOCO_3D or o.get("esboco"):          # entidade de um esboço: fica no item do esboço
        return False
    if nome and nome in {p.nome for p in planos_do_modelo(m)}:
        return nome == plano.nome
    return no_plano(plano, *pts)


def entidades_do_plano(m, plano: Plano) -> dict:
    """Índices das linhas, arcos e pontos do esboço que ficam no plano."""
    e = esboco_do_modelo(m)
    return {"linhas": [k for k, ln in enumerate(e["linhas"]) if _do_plano(m, plano, ln, ln["a"], ln["b"])],
            "arcos": [k for k, o in enumerate(e["arcos"]) if _do_plano(m, plano, o, o["c"], o["a"])],
            "pontos": [k for k, o in enumerate(e["pontos"]) if _do_plano(m, plano, o, o["p"])]}


def esbocos(m) -> list[tuple[str, str, dict]]:
    """[(nome do esboço, plano, entidades)] na ordem de criação, como os Esboço1, Esboço2… do FeatureManager."""
    from .esboco_modelo import esbocos as ES
    e = esboco_do_modelo(m)
    return [(s["nome"], s["plano"], ES.entidades(e, s["nome"])) for s in ES.lista(e)]


def linhas_3d(m) -> list[int]:
    return [k for k, ln in enumerate(esboco_do_modelo(m)["linhas"]) if ln.get("plano") == ESBOCO_3D]


def resumo(ents: dict) -> str:
    partes = [f"{len(ents['linhas'])} linha(s)"]
    if ents.get("arcos"):
        partes.append(f"{len(ents['arcos'])} arco(s)")
    if ents.get("pontos"):
        partes.append(f"{len(ents['pontos'])} ponto(s)")
    return ", ".join(partes)


def texto_linha(ln: dict) -> str:
    L = float(np.linalg.norm(ln["b"] - ln["a"]))
    tipo = ("linha de centro" if ln.get("centro") else "construção" if ln.get("construcao")
            else ln.get("perfil") or "sem perfil")
    return f"L{ln['id']}  {L:.0f} mm — {tipo}"


def planos_com_esboco(m) -> list[tuple[Plano, dict]]:
    """Todos os planos (os 3 principais sempre, como Top/Front/Right do SOLIDWORKS) com o que há neles."""
    return [(p, entidades_do_plano(m, p)) for p in planos_do_modelo(m)]


def grupos_membros(m) -> dict:
    """{(perfil, ponto de inserção, ângulo): [barras]} — um 'Membro estrutural' por perfil e alinhamento. A chave é
    lembrada pelos campos crus de que depende (rodada 8 de tempo: a árvore a cada edição; valores iguais como chave de
    dict — 10/10.0, 0.0/−0.0/0 — dão a mesma chave_membro)."""
    out: dict = {}
    memo: dict = {}
    B = m.barras
    for f in sorted(B):
        b = B[f]
        cru = (b.get("secao", ""), b.get("cardinal", 10), b.get("ang", 0.0), b.get("giro", 0.0))
        try:
            ch = memo[cru]
        except KeyError:
            ch = chave_membro(m, f)
            if ch[2] == ch[2]:                             # ângulo NaN: cada barra no seu grupo, como antes
                memo[cru] = ch
        except TypeError:                                  # campo que não vai em dict: a conta direta
            ch = chave_membro(m, f)
        out.setdefault(ch, []).append(f)
    return out


def chave_membro(m, f: int) -> tuple:
    """Chave do Membro estrutural (grupo da árvore) da barra f — ângulo do membro, sem o giro próprio da barra."""
    b = m.barras[f]
    ang = float(b.get("ang", 0.0) or 0.0) - float(b.get("giro", 0.0) or 0.0)
    return (b.get("secao", ""), int(b.get("cardinal", 10) or 10), round(ang % 360.0, 3))


def excluir_membro(m, chave) -> dict:
    """Excluir perfil (pedido de 16/dez): tira as barras do Membro estrutural (e os nós que ficarem soltos, sem apoio
    nem carga); as linhas do esboço ficam, sem perfil — como excluir o Membro estrutural no SOLIDWORKS, que mantém o
    esboço. Devolve {"barras": [...], "linhas": n}."""
    return excluir_barras(m, list(grupos_membros(m).get(tuple(chave), [])))


def excluir_barras(m, barras) -> dict:
    """Tira só estas barras (clique num perfil + Del, pedido de 16/dez) e os nós que ficarem soltos. Uma linha do
    esboço perde o perfil só se TODAS as barras dela saem (as outras barras da mesma linha continuam)."""
    from .esboco_modelo.membros import _no_segmento
    from .modelador import remover_barra, remover_no
    barras = [f for f in barras if f in m.barras]
    if not barras:
        return {"barras": [], "linhas": 0}
    sai = set(barras)
    n = 0
    for ln in esboco_do_modelo(m)["linhas"]:
        if not ln.get("perfil"):
            continue
        nela = [f for f, b in m.barras.items() if _no_segmento(m.juntas[b["i"]], ln["a"], ln["b"], TOL)
                and _no_segmento(m.juntas[b["j"]], ln["a"], ln["b"], TOL)]
        if nela and set(nela) <= sai:
            ln["perfil"] = ""
            n += 1
    nos = {m.barras[f][e] for f in barras for e in ("i", "j")}
    for f in barras:
        remover_barra(m, f)
    usados = {b[e] for b in m.barras.values() for e in ("i", "j")}
    carregados = {j for p in m.padroes.values() for j, _ in p.nos}
    for j in nos - usados:
        if j not in m.restricoes and j not in carregados:
            remover_no(m, j)
    return {"barras": barras, "linhas": n}


def texto_membro(m, chave, barras) -> str:
    s, card, ang = chave
    mat = m.secoes.get(s, {}).get("Material", "")
    from nucleo.sap.nos_meio_lote import comprimentos_barras
    L = sum(comprimentos_barras(m, barras))                   # = a soma das np.linalg.norm, em lote (rodada 7)
    txt = f"{s}" + (f" ({mat})" if mat else "") + f" — {len(barras)} barra(s), {L / 1000:.2f} m"
    txt += f" · {NOME_INSERCAO.get(card, f'ponto {card}')}"
    if ang:
        txt += f" · {ang:g}°"
    return txt


def retangulo_plano(m, plano: Plano, folga: float = 0.15, minimo: float = 1000.0) -> np.ndarray:
    """4 cantos 3D do retângulo que representa o plano na vista (como os planos Top/Front/Right do SOLIDWORKS):
    centrado na origem do plano, cobrindo o modelo e o esboço projetados nele, com folga."""
    from .esboco import pontos_do_esboco
    P = [plano.para_2d(q) for q in list(m.juntas.values()) + pontos_do_esboco(m)]
    P = np.array(P + [np.zeros(2)])
    meia = max(float(np.abs(P).max()) * (1 + folga), minimo)
    return np.array([plano.para_3d(c) for c in ((-meia, -meia), (meia, -meia), (meia, meia), (-meia, meia))])


def plano_no_raio(m, r0, r1, planos=None) -> str | None:
    """Nome do plano (retângulo da vista) que o raio do cursor acerta primeiro; None se não acertar nenhum."""
    r0, r1 = np.asarray(r0, float), np.asarray(r1, float)
    d = r1 - r0
    melhor = None
    for p in (planos if planos is not None else planos_do_modelo(m)):
        den = float(d @ p.normal)
        if abs(den) < 1e-12:
            continue
        t = float((p.origem - r0) @ p.normal) / den
        if t < 0:
            continue
        q2 = p.para_2d(r0 + t * d)
        cs = np.array([p.para_2d(c) for c in retangulo_plano(m, p)])
        lo, hi = cs.min(axis=0), cs.max(axis=0)
        if np.all(q2 >= lo - 1e-6) and np.all(q2 <= hi + 1e-6) and (melhor is None or t < melhor[0]):
            melhor = (t, p.nome)
    return melhor[1] if melhor else None


def prefixo_definicao(ents: dict, st: dict | None) -> str:
    """Como o FeatureManager do SOLIDWORKS: "(-) " esboço subdefinido, "(+) " superdefinido, "" totalmente definido."""
    if st is None or not any(ents.get(k) for k in ("linhas", "arcos", "pontos")):
        return ""
    estados = [st[k].get(i, "sub") for k in ("linhas", "arcos", "pontos") for i in ents.get(k, [])]
    if "conf" in estados:
        return "(+) "
    return "(-) " if "sub" in estados else ""


def estado_seguro(m) -> dict | None:
    """Estado de definição do esboço, sem derrubar quem chama (árvore)."""
    from .esboco_rel import estado_guardado
    e = esboco_do_modelo(m)
    if not (e["linhas"] or e.get("arcos") or e.get("pontos")):
        return None
    try:
        return estado_guardado(m)
    except Exception:  # noqa: BLE001
        return None
