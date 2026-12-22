"""Itens da aba Áreas no painel de edição da esquerda (interface/editor_abas/edicao.py): seção de área (tipo,
material, espessura, distribuição), área (nós do contorno, seção) e carga de área (q). Mesmas regras de antes,
quando eram células da tabela (22/dez: a tabela da direita ficou só de consulta)."""
from __future__ import annotations

import numpy as np

from nucleo import areas as AR
from nucleo import modelador as M
from interface.areas_ui import DISTRIB, lista_ids
from interface.editor_abas.util import fmt


def existe(m, item):
    t = item[0]
    if t == "secao_area":
        return item if item[1] in m.secoes_area else None
    if t == "area":
        return item if item[1] in m.areas else None
    if t == "carga_area":
        p = m.padroes.get(item[1])
        return item if p is not None and 0 <= item[2] < len(getattr(p, "areas", [])) else None
    return None


def montar(m, item) -> tuple[list, str]:
    t = item[0]
    if t == "secao_area":
        s = m.secoes_area[item[1]]
        mats = {"": "—", **{k: k for k in m.materiais}}
        mats.setdefault(s.get("Material") or "", s.get("Material") or "—")
        dist = {v: k for k, v in DISTRIB.items()}
        campos = [("tipo", "Tipo", "opcao", s["tipo"], dict(AR.TIPOS)),
                  ("material", "Material", "opcao", s.get("Material") or "", mats),
                  ("espessura", "Espessura", "num", float(s.get("espessura", 0.0) or 0.0), (0.0, 5000.0, " mm", 1)),
                  ("distribuicao", "Distribuição da carga", "opcao", s.get("distribuicao", "Two way"), dist)]
        n = sum(1 for a in m.areas.values() if a["secao"] == item[1])
        return campos, f"Seção de área {item[1]} — em {n} área(s)"
    if t == "area":
        a = m.areas[item[1]]
        secs = {k: k for k in m.secoes_area}
        secs.setdefault(a["secao"], a["secao"])
        campos = [("nos", "Nós (contorno)", "texto", ", ".join(str(j) for j in a["nos"]), "3 ou 4 nós, ex. 1, 2, 6, 5"),
                  ("secao", "Seção", "opcao", a["secao"], secs)]
        area = AR.area_poligono(AR.cantos(m, item[1])) / 1e6
        return campos, f"Área {item[1]} — {fmt(area, 3)} m²"
    c = m.padroes[item[1]].areas[item[2]]
    d = next((k for k, v in AR.DIRECOES.items() if np.allclose(v, c.direcao)), "direção própria")
    campos = [("q", "q", "num", c.q * 1e3, (-1e4, 1e4, " kN/m²", 3))]
    return campos, f"Carga de área — padrão {item[1]}, área {c.area}, {d}"


def ajustar(item, p) -> None:
    if item and item[0] == "secao_area" and "espessura" in p.campos:
        p.campos["espessura"].setToolTip("Só vale para membrana, placa e casca (elemento com rigidez)")


def _secao_nova(m, item, v: dict) -> dict:
    s = dict(m.secoes_area[item[1]])
    s["tipo"] = v["tipo"]
    s["Material"] = v["material"]
    s["espessura"] = float(v["espessura"])
    s["distribuicao"] = v["distribuicao"]
    if s["tipo"] in AR.COM_RIGIDEZ:                      # como a troca de tipo na tabela: material e espessura
        s["Material"] = s["Material"] or M.material_padrao(m)
        s["espessura"] = s["espessura"] or 10.0
    return s


def validar(m, item, v: dict, mud: set) -> None:
    t = item[0]
    if t == "secao_area":
        AR.validar_secao(item[1], _secao_nova(m, item, v), m.materiais)
    elif t == "area" and "nos" in mud:
        nos = lista_ids(v["nos"], [])
        if len(nos) not in (3, 4) or any(j not in m.juntas for j in nos):
            raise ValueError("área precisa de 3 ou 4 nós existentes")
        AR.plano(np.array([m.juntas[j] for j in nos]))


def aplicar(m, item, v: dict, mud: set) -> None:
    t = item[0]
    if t == "secao_area":
        m.secoes_area[item[1]] = _secao_nova(m, item, v)
    elif t == "area":
        if "nos" in mud:
            m.areas[item[1]]["nos"] = lista_ids(v["nos"], [])
        if "secao" in mud:
            m.areas[item[1]]["secao"] = v["secao"]
    elif t == "carga_area":
        m.padroes[item[1]].areas[item[2]].q = float(v["q"]) * 1e-3
