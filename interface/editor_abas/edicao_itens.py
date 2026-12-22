"""Campos e regras do item editado no painel da esquerda (interface/editor_abas/edicao.py): nó(s), barra(s), seção,
material, padrão de carga e combinação; as áreas ficam em edicao_areas.py. Cada item é uma chave:
("nos", [ids]), ("barras", [ids]), ("secao", nome), ("material", nome), ("padrao", nome), ("combo", nome),
("secao_area", nome), ("area", id), ("carga_area", padrão, índice). Só os campos que mudaram são gravados (vários
nós/barras: o que mudou vale para todos; coordenadas e nós I/J só com um item)."""
from __future__ import annotations

import numpy as np

from nucleo import modelador as M
from interface.editor_abas import edicao_areas as EA
from interface.editor_abas.constantes import ROTULAS
from interface.editor_abas.util import escrever_fatores, fmt, ler_fatores

AJUDA = {
    "Nós": "Duplo clique num nó da tabela à direita (ou vários selecionados) para editar coordenadas e apoio. "
           "Embaixo: novo nó e remover.",
    "Barras": "Duplo clique numa barra (ou várias selecionadas) para editar nós, seção, rótulas e inserção. Embaixo: "
              "nova barra por coordenadas, dividir, remover e liberações/molas.",
    "Seções": "Duplo clique numa seção para trocar o material. Embaixo: incluir do catálogo ou paramétrica, remover.",
    "Materiais": "Duplo clique num material para editar E, ν, γ, Fy e Fu. Embaixo: incluir.",
    "Cargas": "Duplo clique num padrão para editar o peso próprio e o tipo; numa carga nodal ou distribuída abre o "
              "painel de cargas com ela. Embaixo: padrões, cargas por clique, colar do Excel e remover.",
    "Áreas": "Duplo clique numa seção de área, numa área ou numa carga de área para editá-la. Embaixo: incluir, "
             "criar nos painéis fechados, malha e remover.",
    "Combinações": "Duplo clique numa combinação para editar os fatores e se entra na verificação. Embaixo: incluir "
                   "e remover.",
    "Norma": "Norma de verificação, método e parâmetros (valem na hora). ✓ fecha; ✗ volta como estava ao abrir.",
}
NADA = "Nenhum item escolhido — duplo clique numa linha da tabela à direita (ou selecione e clique em Editar…)."
_MAT = (("E", "E", 1.0, " MPa", 1), ("nu", "ν", 1.0, "", 4), ("gama", "γ", 1e-6, " kN/m³", 3),
        ("Fy", "Fy", 1.0, " MPa", 1), ("Fu", "Fu", 1.0, " MPa", 1))


def existe(m, item):
    """O item ainda existe no modelo? (nós/barras: só os que existem; nada → None)."""
    if not item or m is None:
        return None
    t = item[0]
    if t in ("nos", "barras"):
        d = m.juntas if t == "nos" else m.barras
        ids = [k for k in item[1] if k in d]
        return (t, ids) if ids else None
    ok = {"secao": lambda: item[1] in m.secoes, "material": lambda: item[1] in m.materiais,
          "padrao": lambda: item[1] in m.padroes, "combo": lambda: item[1] in m.combos}.get(t)
    if ok is not None:
        return item if ok() else None
    return EA.existe(m, item)


def _ids(nome, ids) -> str:
    lista = ", ".join(str(k) for k in ids[:12]) + ("…" if len(ids) > 12 else "")
    return f"{len(ids)} {nome}: {lista}"


def _nome_apoio(r) -> str:
    r = tuple(bool(x) for x in r)
    nome = next((k for k, v in M.APOIOS.items() if tuple(v) == r), None)
    return nome or "Restrito: " + " ".join(g for g, x in zip(("U1", "U2", "U3", "R1", "R2", "R3"), r) if x)


def _rotula(b, ponta: str) -> str:
    rel = tuple(b["rel_i" if ponta == "I" else "rel_j"])
    return next((k for k, v in ROTULAS.items() if tuple(x + ponta for x in v) == rel), "—")


def _insercao(b) -> str:
    c = b.get("cardinal", 10)
    return next((k for k, v in M.INSERCAO.items() if v == c), str(c))


def montar(ed, aba: str, item) -> tuple[str, str, list, str]:
    """(título, ajuda, campos do PainelFerramenta, texto do item)."""
    m = ed.m
    if item is None:
        return aba, AJUDA[aba], [], NADA
    t = item[0]
    titulo = f"{aba} — editar"
    if t == "nos":
        ids = item[1]
        p = m.juntas[ids[0]]
        nome = _nome_apoio(m.restricoes.get(ids[0], (False,) * 6))
        ops = {k: k for k in M.APOIOS}
        ops.setdefault(nome, nome)
        campos = [(c, c.upper(), "num", float(p[k]), (-1e9, 1e9, " mm", 1)) for k, c in enumerate("xyz")]
        campos.append(("apoio", "Apoio", "opcao", nome, ops))
        sel = (f"Nó {ids[0]} — ({fmt(p[0], 1)}; {fmt(p[1], 1)}; {fmt(p[2], 1)}) mm" if len(ids) == 1 else
               _ids("nós", ids) + " (coordenadas: um nó por vez; o apoio vale para todos)")
        return titulo, AJUDA[aba], campos, sel
    if t == "barras":
        fs = item[1]
        b = m.barras[fs[0]]
        L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
        ins = _insercao(b)
        campos = [("i", "Nó I", "num", b["i"], (1, 1e9, "", 0)), ("j", "Nó J", "num", b["j"], (1, 1e9, "", 0)),
                  ("secao", "Seção", "perfil", b["secao"], list(m.secoes)),
                  ("rel_i", "Rótula início", "opcao", _rotula(b, "I"), {k: k for k in ROTULAS}),
                  ("rel_j", "Rótula fim", "opcao", _rotula(b, "J"), {k: k for k in ROTULAS}),
                  ("cardinal", "Inserção", "opcao", ins, {**{k: k for k in M.INSERCAO}, ins: ins})]
        sel = (f"Barra {fs[0]} — nós {b['i']} → {b['j']}, L = {fmt(L, 0)} mm" if len(fs) == 1 else
               _ids("barras", fs) + " (nós I/J: uma barra por vez; o resto vale para todas)")
        return titulo, AJUDA[aba], campos, sel
    if t == "secao":
        s = m.secoes[item[1]]
        n = sum(1 for b in m.barras.values() if b["secao"] == item[1])
        mats = {k: k for k in m.materiais}
        mats.setdefault(s.get("Material", ""), s.get("Material", ""))
        sel = f"Seção {item[1]} ({s.get('Shape', '')}, A = {fmt(s.get('Area', 0), 0)} mm²) — em {n} barra(s)"
        return titulo, AJUDA[aba], [("material", "Material", "opcao", s.get("Material", ""), mats)], sel
    if t == "material":
        d = m.materiais[item[1]]
        campos = [(c, rot, "num", float(d.get(c, 0.0)) / f, (0.0, 1e7, suf, dec)) for c, rot, f, suf, dec in _MAT]
        return titulo, AJUDA[aba], campos, f"Material {item[1]}"
    if t == "padrao":
        from nucleo.normas.combinacoes import TIPOS_SAP
        p = m.padroes[item[1]]
        tipo = M.tipo_padrao(p)
        campos = [("pp", "Peso próprio ×", "num", p.peso_proprio, (-100.0, 100.0, "", 3)),
                  ("tipo", "Tipo (Design Type)", "opcao", tipo, {**{k: k for k in TIPOS_SAP}, tipo: tipo})]
        nd = sum(len(c.trechos) for c in p.barras)
        sel = f"Padrão {item[1]} — {len(p.nos)} carga(s) nodal(is), {nd} distribuída(s)"
        return titulo, AJUDA[aba], campos, sel
    if t == "combo":
        d = m.combos[item[1]]
        campos = [("aco", "Verificar aço", "marcar", "Strength" if d.get("aco") == "Strength" else "", "Strength"),
                  ("fatores", "Fatores", "texto", escrever_fatores(d["casos"]), "ex.: 1,2 DEAD + 1,6 LIVE")]
        return titulo, AJUDA[aba], campos, f"Combinação {item[1]}"
    campos, sel = EA.montar(m, item)
    return titulo, AJUDA[aba], campos, sel


def ajustar(ed, item, p) -> None:
    """Campos que só valem para um item (coordenadas, nós I/J) ficam desligados com vários."""
    if item and item[0] in ("nos", "barras") and len(item[1]) > 1:
        for k in ("x", "y", "z", "i", "j"):
            if k in p.campos:
                p.campos[k].setEnabled(False)
    if item and item[0] == "barras" and "secao" in p.campos:
        p.campos["secao"].setToolTip("Seção do modelo ou nome de um perfil do catálogo (ex. W200X15)")
    EA.ajustar(item, p)


def _secao_valida(m, nome: str) -> str:
    """Nome da seção (do modelo ou do catálogo, sem diferenciar maiúsculas); ValueError se não existe."""
    if nome in m.secoes:
        return nome
    cat = {k.upper(): k for k in M.catalogo()}
    if nome.upper() not in cat:
        raise ValueError(f"perfil '{nome}' não existe no modelo nem no catálogo")
    return cat[nome.upper()]


def validar(ed, item, v: dict, mud: set) -> None:
    """ValueError antes de mexer no modelo (o painel fica aberto com o que foi digitado)."""
    m, t = ed.m, item[0]
    if t == "barras":
        if mud & {"i", "j"}:
            i, j = int(v["i"]), int(v["j"])
            for n in (i, j):
                if n not in m.juntas:
                    raise ValueError(f"nó {n} não existe")
            if i == j:
                raise ValueError("nó I e nó J iguais")
        if "secao" in mud:
            _secao_valida(m, v["secao"])
    elif t == "nos" and "apoio" in mud and v["apoio"] not in M.APOIOS:
        raise ValueError(f"apoio '{v['apoio']}': escolha um da lista (restrição própria: painel Fixação)")
    elif t == "combo" and "fatores" in mud:
        for c, _ in ler_fatores(v["fatores"]):
            if c not in m.padroes and c not in m.combos:
                raise ValueError(f"combinação {item[1]}: '{c}' não é padrão de carga nem combinação")
            if c == item[1]:
                raise ValueError(f"a combinação {item[1]} não pode conter ela mesma")
    elif t not in ("secao", "material", "padrao"):
        EA.validar(m, item, v, mud)


def aplicar(ed, item, v: dict, mud: set) -> None:
    """Grava no modelo os campos que mudaram (já validados)."""
    m, t = ed.m, item[0]
    if t == "nos":
        if len(item[1]) == 1 and mud & {"x", "y", "z"}:
            m.juntas[item[1][0]][:] = [float(v["x"]), float(v["y"]), float(v["z"])]
        if "apoio" in mud:
            for j in item[1]:
                M.definir_apoio(m, j, M.APOIOS[v["apoio"]])
    elif t == "barras":
        fs = item[1]
        if len(fs) == 1 and mud & {"i", "j"}:
            m.barras[fs[0]]["i"], m.barras[fs[0]]["j"] = int(v["i"]), int(v["j"])
        if "secao" in mud:
            sec = _secao_valida(m, v["secao"])
            if sec not in m.secoes:
                m.secoes[sec] = M.secao_catalogo(sec, "A36" if "A36" in m.materiais else next(iter(m.materiais)))
            for f in fs:
                m.barras[f]["secao"] = sec
        for campo in ("rel_i", "rel_j", "cardinal"):
            if campo in mud:
                for f in fs:
                    ed._definir_campo_barra(f, campo, v[campo])
    elif t == "secao":
        m.secoes[item[1]]["Material"] = v["material"]
    elif t == "material":
        d = m.materiais[item[1]]
        for c, _, f, _, _ in _MAT:
            if c in mud:
                d[c] = float(v[c]) * f
    elif t == "padrao":
        p = m.padroes[item[1]]
        if "pp" in mud:
            p.peso_proprio = float(v["pp"])
        if "tipo" in mud:
            p.tipo = v["tipo"]
    elif t == "combo":
        d = m.combos[item[1]]
        if "fatores" in mud:
            d["casos"] = ler_fatores(v["fatores"])
        if "aco" in mud:
            d["aco"] = "Strength" if v["aco"] else None
    else:
        EA.aplicar(m, item, v, mud)
