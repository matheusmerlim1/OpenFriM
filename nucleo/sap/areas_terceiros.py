"""Áreas de casca/placa/membrana de um .$2k do SAP2000 que NÃO foi gravado por este programa (erros-33).

Antes, sem as tabelas próprias (OPENSEES INTERFACE - …), toda área com seção Shell/Plate/Membrane entrava só como
peso repartido às barras das bordas, com aviso: a rigidez da chapa sumia e a carga uniforme dela ia para as barras
(ou para os nós dos cantos, sem barra). Uma placa de 8 × 8 áreas apoiada nas bordas dava flecha 0 contra 2,217 mm do
SAP2000 — e o próprio .$2k "limpo" que o programa grava para o SAP2000 caía nesse caminho ao ser aberto de novo.

Agora essas áreas viram objetos de área do programa, como as gravadas por ele: seção casca (Shell-Thin/Shell-Thick),
placa (Plate-Thin/Plate-Thick) ou membrana (Membrane), com o material e a espessura da seção; a AREA LOADS - UNIFORM
delas vai à malha da casca (CargaArea) e o peso próprio γ·t entra pela análise. O Uniform to Frame numa área de casca
vai às barras das bordas, como no SAP2000 (medido: laje 6 × 4 m two way, exato). Malha: a AREA AUTO MESH
ASSIGNMENTS (sem linha = o SAP2000 analisa a área como UM elemento; aqui também). O programa só tem a casca espessa
(Mindlin MITC4): Shell-Thin/Plate-Thin ficam com o nome do SAP2000 no .$2k gravado depois (sap_tipo), a análise é a
espessa (ver test_erro_casca_sap). Fora (aviso, caminho antigo): Shell-Layered, seções Plane/Asolid, material
inexistente; modificadores de rigidez/massa/peso da seção são avisados."""
from __future__ import annotations

import numpy as np

from nucleo import areas as AR
from nucleo.sap.constantes import DIRECOES, GRAVIDADE

TIPO = {"Shell-Thin": "casca", "Shell-Thick": "casca", "Plate-Thin": "placa", "Plate-Thick": "placa",
        "Membrane": "membrana"}
MODS = ("F11Mod", "F22Mod", "F12Mod", "M11Mod", "M22Mod", "M12Mod", "V13Mod", "V23Mod", "MMod", "WMod")


def _secoes(m, T: dict, fL: float, aviso) -> dict:
    out = {}
    for r in T.get("AREA SECTION PROPERTIES", []):
        nome, tipo_sap = str(r.get("Section", "")), str(r.get("Type", ""))
        if nome == "None" or str(r.get("AreaType", "Shell")) != "Shell":
            continue
        mat = str(r.get("Material", ""))
        t = float(r.get("Thickness", 0.0) or 0.0) * fL
        tb = float(r.get("BendThick", r.get("Thickness", 0.0)) or 0.0) * fL
        if tipo_sap not in TIPO or mat not in m.materiais or not (t > 0 or tb > 0):
            aviso(f"seção de área {nome} ({tipo_sap or '?'}) fora do que o programa analisa: entra só como peso")
            continue
        tipo = TIPO[tipo_sap]
        if tipo == "casca" and t > 0 and tb > 0 and abs(t - tb) > 1e-9 * max(t, tb):
            aviso(f"seção de área {nome}: espessura de membrana ≠ de flexão — usada a de membrana")
        esp = tb if tipo == "placa" and tb > 0 else (t or tb)
        if any(abs(float(r.get(k, 1.0) or 1.0) - 1.0) > 1e-12 for k in MODS):
            aviso(f"seção de área {nome}: modificadores de rigidez/massa/peso ignorados (1,0 na análise)")
        out[nome] = dict(AR.secao_area_padrao(tipo, mat, esp), sap_tipo=tipo_sap)
    return out


def _tamanho(r: dict | None, P: np.ndarray, fL: float, aviso) -> float | None:
    """Tamanho do elemento (mm) pela AREA AUTO MESH ASSIGNMENTS como o SAP2000 26 a grava (lido pela OAPI no
    bateria_sap_erros33): sem linha = sem malha → 1 elemento (maior distância entre cantos); "Number of Elements"
    (Number1 na borda 1-2, Number2 na 2-3), "Maximum Size" (Max1, Max2), "General" (GenMaxSize). None = malha geral."""
    if r is None:
        return float(np.max(np.linalg.norm(P[:, None] - P[None], axis=2))) * 1.01 + 1.0
    tipo = str(r.get("MeshType", "") or "")
    if tipo == "Number of Elements" and len(P) == 4:
        t1 = float(np.linalg.norm(P[1] - P[0])) / max(float(r.get("Number1", 1) or 1), 1.0)
        t2 = float(np.linalg.norm(P[2] - P[1])) / max(float(r.get("Number2", 1) or 1), 1.0)
        v = [t1, t2]
    elif tipo == "Maximum Size":
        v = [float(r.get(k, 0) or 0) * fL for k in ("Max1", "Max2") if float(r.get(k, 0) or 0) > 0]
    elif tipo == "General":
        v = [float(r.get("GenMaxSize", 0) or 0) * fL] if float(r.get("GenMaxSize", 0) or 0) > 0 else []
    else:
        v = []
    if not v:
        aviso("malha automática de área do SAP2000 lida como a malha geral do programa (tamanho máximo das cascas)")
        return None
    if max(v) - min(v) > 1e-6 * max(v):
        aviso("malha automática de área do SAP2000 com tamanhos diferentes nas duas direções: usado o menor")
    return min(v) * (1 + 1e-9)


def separar(m, T: dict, nos: dict, rj, fF: float, fL: float, aviso) -> dict:
    """Cria as áreas com rigidez de um .$2k de terceiros como objetos do programa (m.secoes_area, m.areas, cargas
    uniformes nos padrões) e devolve as tabelas SEM essas áreas, para o caminho antigo (Uniform to Frame das áreas
    None). nos = nos_das_areas(T)."""
    secs = _secoes(m, T, fL, aviso)
    atrib = {str(r["Area"]): str(r.get("Section")) for r in T.get("AREA SECTION ASSIGNMENTS", [])
             if str(r.get("Section")) in secs and str(r["Area"]) in nos}
    if not atrib:
        return T
    if any(str(r.get("MatProp", "Default")) not in ("Default", "") for r in T.get("AREA SECTION ASSIGNMENTS", [])
           if str(r["Area"]) in atrib):
        aviso("material sobrescrito na área (MatProp) ignorado: vale o da seção")
    malha = {str(r.get("Area")): r for r in T.get("AREA AUTO MESH ASSIGNMENTS", [])}
    ang = {str(r["Area"]): float(r.get("Angle", 0.0) or 0.0)
           for r in T.get("AREA LOCAL AXES ASSIGNMENTS 1 - TYPICAL", [])}
    usadas = {atrib[a] for a in atrib}
    for nome in usadas:
        m.secoes_area[nome] = secs[nome]
    num = {}
    for a, sec in atrib.items():
        try:
            k = int(float(a))
        except ValueError:
            k = None
        if k is None or k in m.areas:
            k = max(m.areas, default=0) + 1
            m.rotulos.setdefault("areas", {})[k] = a
        num[a] = k
        js = [rj(j) for j in nos[a]]
        tam = _tamanho(malha.get(a), np.array([m.juntas[j] for j in js], float), fL, aviso)
        m.areas[k] = {"nos": js, "secao": sec, **({"malha": tam} if tam else {})}
    _cargas(m, T, num, ang, fF / fL ** 2, aviso)
    # a conectividade e o Uniform to Frame ficam: a carga "to frame" da casca vai às barras das bordas (caminho antigo)
    filtro = {"AREA SECTION ASSIGNMENTS", "AREA LOADS - UNIFORM", "AREA AUTO MESH ASSIGNMENTS"}
    return {t: ([r for r in v if str(r.get("Area")) not in atrib] if t in filtro else v) for t, v in T.items()}


def _cargas(m, T: dict, num: dict, ang: dict, f_area: float, aviso) -> None:
    for r in T.get("AREA LOADS - UNIFORM", []):
        a = str(r.get("Area"))
        if a not in num or r.get("LoadPat") not in m.padroes:
            continue
        k = num[a]
        d, q = str(r.get("Dir", "Gravity")), float(r.get("UnifLoad", 0.0) or 0.0) * f_area
        x = direcao(d, [m.juntas[j] for j in m.areas[k]["nos"]], ang.get(a, 0.0))
        if x is None:
            aviso(f"carga de área na direção '{d}' ignorada")
            continue
        if q * x[1]:
            m.padroes[r["LoadPat"]].areas.append(AR.CargaArea(k, np.array(x[0], float), q * x[1]))


def direcao(d: str, P, ang: float = 0.0):
    """(vetor unitário global, fator da carga) da direção Dir do SAP2000 na área de cantos P: X/Y/Z/Gravity,
    eixos locais 1/2/3 (com o ângulo da área) e as projetadas (por área projetada → por área real); None = outra."""
    from nucleo.sap.areas_sap_bordas import eixos_area
    try:                                       # o leitor dá Dir=3 como 3.0 (erros-39: era ignorada)
        d = str(int(float(d)))
    except ValueError:
        pass
    if d == "Gravity":
        return GRAVIDADE, 1.0
    if d in DIRECOES:
        return DIRECOES[d], 1.0
    e1, e2, e3 = eixos_area(P, ang)
    if d in ("1", "2", "3"):
        return {"1": e1, "2": e2, "3": e3}[d], 1.0
    if d in ("Grav Proj", "X Proj", "Y Proj", "Z Proj"):
        v = GRAVIDADE if d == "Grav Proj" else DIRECOES[d[0]]
        return v, abs(float(e3 @ np.asarray(v, float)))
    return None
