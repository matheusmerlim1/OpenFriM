"""Validação do modelo antes da análise."""
from __future__ import annotations
from nucleo.conversor_sap import ModeloSAP
from nucleo.edicao.links_cargas import nos_com_link
from nucleo.sap.nos_meio_lote import comprimentos


def validar(m: ModeloSAP) -> list[str]:
    """Erros que impedem a análise (lista vazia = pode rodar)."""
    err = []
    if not m.barras and not any((m.secoes_area.get(a["secao"]) or {}).get("tipo") in ("membrana", "placa", "casca")
                                for a in m.areas.values()):
        err.append("modelo sem barras")
    if not m.restricoes:
        err.append("nenhum apoio definido")
    J = m.juntas                       # comprimentos numa conta só = np.linalg.norm bit a bit (rodada 7 de tempo:
    com_nos = [b["i"] in J and b["j"] in J for b in m.barras.values()]          # 17 mil norm a cada edição)
    ok = [b for b, c in zip(m.barras.values(), com_nos) if c]
    nulo = iter((comprimentos([J[b["i"]] for b in ok], [J[b["j"]] for b in ok]) < 1e-6).tolist() if ok else [])
    for (f, b), c in zip(m.barras.items(), com_nos):
        if b.get("secao") not in m.secoes:
            err.append(f"barra {f}: seção '{b.get('secao')}' não definida")
        if not c:
            err.append(f"barra {f}: nó inexistente")
        elif next(nulo):
            err.append(f"barra {f}: comprimento nulo")
    for nm, s in m.secoes.items():
        if s.get("Material") not in m.materiais:
            err.append(f"seção {nm}: material '{s.get('Material')}' não definido")
    em_uso = {m.secoes[b["secao"]].get("Material") for b in m.barras.values() if b.get("secao") in m.secoes}
    for nm in sorted(em_uso & set(m.materiais)):      # materiais não usados (concreto, cabo…) não importam
        mt = m.materiais[nm]
        if "Fy" not in mt and not (mt.get("tipo") == "Concrete" or "fck" in mt):   # concreto: sem Fy (22/dez)
            err.append(f"material {nm}: sem Fy")
    usados = set(m.barras)
    ligados = {b[k] for b in m.barras.values() for k in ("i", "j")} | nos_com_link(m)
    ligados |= {j for a in m.areas.values() for j in a["nos"]
                if (m.secoes_area.get(a["secao"]) or {}).get("tipo") in ("membrana", "placa", "casca")}
    for j in m.restricoes:
        if j not in ligados:
            err.append(f"apoio no nó {j}, que não tem barra")
    for k, lk in m.links.items():
        if lk["i"] not in m.juntas or lk["j"] not in m.juntas:
            err.append(f"link {m.nome_link(k)}: nó inexistente")
        if lk.get("prop") not in m.props_link:
            err.append(f"link {m.nome_link(k)}: propriedade '{lk.get('prop')}' não definida")
    for p in m.padroes.values():
        for j, _ in p.nos:
            if j not in m.juntas:
                err.append(f"padrão {p.nome}: carga no nó inexistente {j}")
        for c in list(p.barras) + list(p.pontos) + list(getattr(p, "momentos", [])):
            if c.barra not in usados:
                err.append(f"padrão {p.nome}: carga na barra inexistente {c.barra}")
        for c in getattr(p, "areas", []):
            if c.area not in m.areas:
                err.append(f"padrão {p.nome}: carga na área inexistente {c.area}")
    from nucleo import areas as AR
    for nm, s in m.secoes_area.items():
        try:
            AR.validar_secao(nm, s, m.materiais)
        except ValueError as e:
            err.append(str(e))
    for k, a in m.areas.items():
        if a.get("secao") not in m.secoes_area:
            err.append(f"área {k}: seção de área '{a.get('secao')}' não definida")
        if any(j not in m.juntas for j in a["nos"]):
            err.append(f"área {k}: nó inexistente")
    for c, d in m.combos.items():
        for caso, _ in d["casos"]:
            if caso not in m.padroes and caso not in m.combos and caso not in m.casos:
                err.append(f"combinação {c}: caso '{caso}' não existe")
    if not m.padroes:
        err.append("nenhum padrão de carga")
    return err
