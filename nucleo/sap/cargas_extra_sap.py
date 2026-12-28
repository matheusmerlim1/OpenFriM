"""Tabelas de carga do SAP2000 que a leitura do .$2k não usava (erros-33): antes ficavam de fora SEM aviso.

- FRAME LOADS - GRAVITY (FrameObj.SetLoadGravity): o peso próprio da barra × MultiplierX/Y/Z no padrão — vira carga
  distribuída uniforme γ·A·WMod·|m| na direção do vetor dos multiplicadores (eixos globais);
- AREA LOADS - GRAVITY (AreaObj.SetLoadGravity): o mesmo nas áreas com rigidez (γ·t na casca); área sem seção
  (None) não tem peso; × WeightMod da área (erros-36, medido: bateria_sap_erros36 "grav_mod");
- AREA LOADS - TEMPERATURE: variação uniforme lida em nucleo/sap/temperatura_area (erros-35);
- AREA STIFFNESS MODIFIERS e AREA LOCAL AXES: lidos em nucleo/sap/modificadores_area (erros-35/36);
- qualquer outra tabela "… LOADS - …" com linhas e que o programa não lê: aviso com o nome.
Campos como o SAP2000 26 grava (lidos pela OAPI no bateria_sap_erros33)."""
from __future__ import annotations

import numpy as np

from nucleo import areas as AR

LIDAS = {"JOINT LOADS - FORCE", "JOINT LOADS - GROUND DISPLACEMENT", "FRAME LOADS - DISTRIBUTED", "FRAME LOADS - POINT",
         "FRAME LOADS - STRAIN", "FRAME LOADS - TEMPERATURE", "AREA LOADS - UNIFORM", "AREA LOADS - UNIFORM TO FRAME",
         "FRAME LOADS - GRAVITY", "AREA LOADS - GRAVITY", "AREA LOADS - TEMPERATURE",
         "AREA LOADS - SURFACE PRESSURE"}               # erros-39: nucleo/sap/pressao_area (lida depois)


def _nome(v) -> str:
    try:
        f = float(v)
        return str(int(f)) if f.is_integer() else str(v)
    except (TypeError, ValueError):
        return str(v)


def _vetor(r: dict, aviso):
    if str(r.get("CoordSys", "GLOBAL")).upper() != "GLOBAL":
        aviso("carga de gravidade em sistema de coordenadas próprio ignorada (só GLOBAL)")
        return None
    v = np.array([float(r.get(f"Multiplier{e}", 0.0) or 0.0) for e in "XYZ"])
    return v if np.linalg.norm(v) > 0 else None


def ler(m, T: dict, rf, aviso) -> None:
    from nucleo.sap.modelo_sap import CargaBarra
    for r in T.get("FRAME LOADS - GRAVITY", []) or []:
        try:
            f = rf(r["Frame"])
        except (KeyError, ValueError, TypeError):
            continue
        v = _vetor(r, aviso)
        if f not in m.barras or r.get("LoadPat") not in m.padroes or v is None:
            continue
        b = m.barras[f]
        s = m.secoes[b["secao"]]
        wm = float(s.get("WMod", 1.0) or 1.0) * float(b.get("mod", {}).get("WMod", 1.0))
        q = float(m.materiais[s["Material"]]["gama"]) * float(s["Area"]) * wm * float(np.linalg.norm(v))
        L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
        if q:
            m.padroes[r["LoadPat"]].barras.append(CargaBarra(f, v / np.linalg.norm(v), [(0.0, L, q, q)]))
    from nucleo.sap.modificadores_area import ler as _mods_area, peso as _wmod     # erros-35: membrana como o SAP
    _mods_area(m, T, aviso)                     # antes da gravidade: o WeightMod a multiplica (erros-36)
    nomes = {m.rotulos.get("areas", {}).get(k, str(k)): k for k in m.areas}
    for r in T.get("AREA LOADS - GRAVITY", []) or []:
        k = nomes.get(_nome(r.get("Area")))
        v = _vetor(r, aviso)
        if k is None or r.get("LoadPat") not in m.padroes or v is None:
            continue
        s = m.secoes_area.get(m.areas[k]["secao"]) or {}
        if s.get("tipo") not in AR.COM_RIGIDEZ:
            continue
        q = float(m.materiais[s["Material"]]["gama"]) * float(s["espessura"]) * float(np.linalg.norm(v))
        q *= _wmod(m.areas[k])
        m.padroes[r["LoadPat"]].areas.append(AR.CargaArea(k, v / np.linalg.norm(v), q))
    from nucleo.sap.temperatura_area import ler as _temp_areas      # erros-35: α·ΔT como o SAP2000
    _temp_areas(m, T, aviso)
    fora = sorted(t for t, v in T.items() if " LOADS - " in t and v and t not in LIDAS)
    if fora:
        aviso(f"tabela(s) de carga do SAP2000 não lida(s): {', '.join(fora)}")
