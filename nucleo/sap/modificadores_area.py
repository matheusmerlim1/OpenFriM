"""Modificadores de rigidez das áreas (AREA STIFFNESS MODIFIERS do SAP2000, AreaObj.SetModifiers) — caça erros-35.

Antes a tabela só dava aviso ("modificadores … ignorados (1,0 na análise)"). A regra da MEMBRANA foi medida no
SAP2000 26 (testes/bateria_sap_erros34, caso "mod": quadrado de um elemento com f11 0,5, f22 0,7, f12 0,3 e os 24
GDL presos) e é reproduzida a ~3e-10 (nucleo/casca_giro.d_modificada): nos eixos locais 1-2 da área D11·f11,
D22·f22, D12·√(f11·f22), D33·f12; a penalidade e a ampulheta do giro normal × f12.

Guardados em m.areas[k]["mod"] (os 10 valores, na ordem MODS) só quando algum ≠ 1; no .$2k gravado voltam na mesma
tabela. Na malha (nucleo.sap.areas_sap._areas_na_malha) cada elemento recebe c["mod"] = (f11, f22, f12, eixo 1 da
área nos eixos da malha) — sem modificador de membrana nada muda.
Erros-36 (bateria_sap_erros36, medido no SAP2000 26): as forças/tensões da área usam a D modificada; o ângulo do eixo
local da área (AREA LOCAL AXES, m.areas[k]["ang"]) gira a direção dos modificadores; flexão m11, m22, m12 na placa
DKQ do Shell-Thin/Plate-Thin com a mesma regra (c["modf"]; v13/v23 não agem: sem cortante); WeightMod × peso
próprio. Flexão/cortante do Shell-Thick (placa do SAP2000 não identificada, erros-35): aviso, 1,0. MassMod: guardado
(o programa não tem análise com massa)."""
from __future__ import annotations

import numpy as np

TABELA = "AREA STIFFNESS MODIFIERS"
EIXOS = "AREA LOCAL AXES ASSIGNMENTS 1 - TYPICAL"
MODS = ("f11", "f22", "f12", "m11", "m22", "m12", "v13", "v23", "MassMod", "WeightMod")
MEMBRANA = (0, 1, 2)
FLEXAO = (3, 4, 5)
FINAS = ("Shell-Thin", "Plate-Thin")


def _nome(v) -> str:
    try:
        f = float(v)
        return str(int(f)) if f.is_integer() else str(v)
    except (TypeError, ValueError):
        return str(v)


def _um(v) -> bool:
    return abs(float(v) - 1.0) <= 1e-12


def ler(m, T: dict, aviso=lambda t: None) -> None:
    """AREA STIFFNESS MODIFIERS → m.areas[k]["mod"]; aviso dos que a análise não usa. AREA LOCAL AXES (erros-36):
    o ângulo do eixo 1 da área → m.areas[k]["ang"] (graus, só ≠ 0) — gira a direção dos modificadores."""
    linhas = T.get(TABELA) or []
    nomes = {_nome(m.rotulos.get("areas", {}).get(k, str(k))): k for k in m.areas}
    for r in T.get(EIXOS) or []:
        k = nomes.get(_nome(r.get("Area")))
        ang = float(r.get("Angle", 0.0) or 0.0)
        if k is not None and abs(ang) > 1e-12:
            m.areas[k]["ang"] = ang
    fora = set()
    for r in linhas:
        k = nomes.get(_nome(r.get("Area")))
        if k is None:
            continue
        v = [float(r.get(c, 1.0) if r.get(c, 1.0) not in (None, "") else 1.0) for c in MODS]
        if all(_um(x) for x in v):
            continue
        m.areas[k]["mod"] = v
        fina = (m.secoes_area.get(m.areas[k].get("secao")) or {}).get("sap_tipo") in FINAS
        fora |= {MODS[i] for i in range(3, 8) if not _um(v[i]) and not fina}    # Thin: flexão DKQ; sem cortante
    if fora:
        aviso(f"modificadores de área não usados na análise (1,0): {', '.join(c for c in MODS if c in fora)}")


def linhas_s2k(m, nome_area) -> list[dict]:
    return [{"Area": nome_area(k), **dict(zip(MODS, a["mod"]))} for k, a in sorted(m.areas.items()) if a.get("mod")]


def linhas_eixos(m, nome_area) -> list[dict]:
    """AREA LOCAL AXES ASSIGNMENTS das áreas com ângulo (como o SAP2000 26 grava: Area, Angle, AdvanceAxes)."""
    return [{"Area": nome_area(k), "Angle": float(a["ang"]), "AdvanceAxes": "No"}
            for k, a in sorted(m.areas.items()) if a.get("ang")]


def do_elemento(m, a: dict, eixo1_malha) -> tuple | None:
    """c["mod"] dos elementos da área a: (f11, f22, f12, *eixo 1 da área nos eixos da malha) ou None (sem
    modificador de membrana)."""
    v = a.get("mod")
    if not v or all(_um(v[i]) for i in MEMBRANA):
        return None
    return (float(v[0]), float(v[1]), float(v[2]), *map(float, eixo1_malha))


def flexao_do_elemento(a: dict, eixo1_malha) -> tuple | None:
    """c["modf"] dos elementos DKQ (Shell-Thin/Plate-Thin) da área a: (m11, m22, m12, *eixo 1 da área) ou None."""
    v = a.get("mod")
    if not v or all(_um(v[i]) for i in FLEXAO):
        return None
    return (float(v[3]), float(v[4]), float(v[5]), *map(float, eixo1_malha))


def peso(a: dict) -> float:
    """WeightMod da área (multiplica o peso próprio, como o SAP2000 — bateria_sap_erros36 "peso_mod")."""
    v = a.get("mod")
    return float(v[9]) if v else 1.0


def eixo1(m, a: dict) -> np.ndarray:
    """Eixo local 1 da área (SAP2000: 2 para cima, área horizontal 2 = +Y; girado do ângulo da área, erros-36) nos
    eixos da malha (MASTAN2). a["eixo1"] = "lado" (paredes das barras convertidas em cascas, erros-38): o 1º lado da
    área — ao longo da barra."""
    from nucleo.sap.areas_sap_bordas import eixos_area
    from nucleo.sap.constantes import SAP_PARA_MASTAN
    P = [m.juntas[j] for j in a["nos"]]
    e1, _, e3 = eixos_area(P, float(a.get("ang") or 0.0))
    if a.get("eixo1") == "lado":
        d = np.asarray(P[1], float) - np.asarray(P[0], float)
        d -= (d @ e3) * e3
        if np.linalg.norm(d) > 1e-12:
            e1 = d / np.linalg.norm(d)
    return SAP_PARA_MASTAN @ e1
