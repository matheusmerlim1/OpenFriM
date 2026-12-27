"""Tabelas de carga do SAP2000 que a leitura do .$2k não usava (erros-33): antes ficavam de fora SEM aviso.

- FRAME LOADS - GRAVITY (FrameObj.SetLoadGravity): o peso próprio da barra × MultiplierX/Y/Z no padrão — vira carga
  distribuída uniforme γ·A·WMod·|m| na direção do vetor dos multiplicadores (eixos globais);
- AREA LOADS - GRAVITY (AreaObj.SetLoadGravity): o mesmo nas áreas com rigidez (γ·t na casca); área sem seção
  (None) não tem peso;
- AREA LOADS - TEMPERATURE e AREA STIFFNESS MODIFIERS: a casca do programa não tem carga térmica nem modificadores
  (aviso);
- qualquer outra tabela "… LOADS - …" com linhas e que o programa não lê: aviso com o nome.
Campos como o SAP2000 26 grava (lidos pela OAPI no bateria_sap_erros33)."""
from __future__ import annotations

import numpy as np

from nucleo import areas as AR

LIDAS = {"JOINT LOADS - FORCE", "JOINT LOADS - GROUND DISPLACEMENT", "FRAME LOADS - DISTRIBUTED", "FRAME LOADS - POINT",
         "FRAME LOADS - STRAIN", "FRAME LOADS - TEMPERATURE", "AREA LOADS - UNIFORM", "AREA LOADS - UNIFORM TO FRAME",
         "FRAME LOADS - GRAVITY", "AREA LOADS - GRAVITY"}
MODS_AREA = ("f11", "f22", "f12", "m11", "m22", "m12", "v13", "v23", "MassMod", "WeightMod")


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
        m.padroes[r["LoadPat"]].areas.append(AR.CargaArea(k, v / np.linalg.norm(v), q))
    if T.get("AREA LOADS - TEMPERATURE"):
        aviso(f"{len(T['AREA LOADS - TEMPERATURE'])} carga(s) de temperatura em área ignorada(s) (a casca do programa "
              "não tem carga térmica)")
    if any(abs(float(r.get(c, 1.0) or 1.0) - 1.0) > 1e-12 for r in T.get("AREA STIFFNESS MODIFIERS", []) or []
           for c in MODS_AREA):
        aviso("modificadores de rigidez/massa/peso de área ignorados (1,0 na análise)")
    fora = sorted(t for t, v in T.items() if " LOADS - " in t and v and t not in LIDAS
                  and t != "AREA LOADS - TEMPERATURE")
    if fora:
        aviso(f"tabela(s) de carga do SAP2000 não lida(s): {', '.join(fora)}")
