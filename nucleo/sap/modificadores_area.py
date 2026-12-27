"""Modificadores de rigidez das áreas (AREA STIFFNESS MODIFIERS do SAP2000, AreaObj.SetModifiers) — caça erros-35.

Antes a tabela só dava aviso ("modificadores … ignorados (1,0 na análise)"). A regra da MEMBRANA foi medida no
SAP2000 26 (testes/bateria_sap_erros34, caso "mod": quadrado de um elemento com f11 0,5, f22 0,7, f12 0,3 e os 24
GDL presos) e é reproduzida a ~3e-10 (nucleo/casca_giro.d_modificada): nos eixos locais 1-2 da área D11·f11,
D22·f22, D12·√(f11·f22), D33·f12; a penalidade e a ampulheta do giro normal × f12.

Guardados em m.areas[k]["mod"] (os 10 valores, na ordem MODS) só quando algum ≠ 1; no .$2k gravado voltam na mesma
tabela. Na malha (nucleo.sap.areas_sap._areas_na_malha) cada elemento recebe c["mod"] = (f11, f22, f12, eixo 1 da
área nos eixos da malha) — sem modificador de membrana nada muda. Flexão/cortante (m11, m22, m12, v13, v23: a placa
do SAP2000 não é a MITC4 do programa, erros-34), massa e peso: aviso, 1,0 na análise."""
from __future__ import annotations

import numpy as np

TABELA = "AREA STIFFNESS MODIFIERS"
MODS = ("f11", "f22", "f12", "m11", "m22", "m12", "v13", "v23", "MassMod", "WeightMod")
MEMBRANA = (0, 1, 2)


def _nome(v) -> str:
    try:
        f = float(v)
        return str(int(f)) if f.is_integer() else str(v)
    except (TypeError, ValueError):
        return str(v)


def _um(v) -> bool:
    return abs(float(v) - 1.0) <= 1e-12


def ler(m, T: dict, aviso=lambda t: None) -> None:
    """AREA STIFFNESS MODIFIERS → m.areas[k]["mod"]; aviso dos que a análise não usa."""
    linhas = T.get(TABELA) or []
    nomes = {_nome(m.rotulos.get("areas", {}).get(k, str(k))): k for k in m.areas}
    fora = set()
    for r in linhas:
        k = nomes.get(_nome(r.get("Area")))
        if k is None:
            continue
        v = [float(r.get(c, 1.0) if r.get(c, 1.0) not in (None, "") else 1.0) for c in MODS]
        if all(_um(x) for x in v):
            continue
        m.areas[k]["mod"] = v
        fora |= {MODS[i] for i in range(3, 10) if not _um(v[i])}
    if fora:
        aviso(f"modificadores de área não usados na análise (1,0): {', '.join(c for c in MODS if c in fora)}")


def linhas_s2k(m, nome_area) -> list[dict]:
    return [{"Area": nome_area(k), **dict(zip(MODS, a["mod"]))} for k, a in sorted(m.areas.items()) if a.get("mod")]


def do_elemento(m, a: dict, eixo1_malha) -> tuple | None:
    """c["mod"] dos elementos da área a: (f11, f22, f12, *eixo 1 da área nos eixos da malha) ou None (sem
    modificador de membrana)."""
    v = a.get("mod")
    if not v or all(_um(v[i]) for i in MEMBRANA):
        return None
    return (float(v[0]), float(v[1]), float(v[2]), *map(float, eixo1_malha))


def eixo1(m, a: dict) -> np.ndarray:
    """Eixo local 1 da área (SAP2000: 2 para cima, área horizontal 2 = +Y) nos eixos da malha (MASTAN2)."""
    from nucleo.sap.areas_sap_bordas import eixos_area
    from nucleo.sap.constantes import SAP_PARA_MASTAN
    return SAP_PARA_MASTAN @ eixos_area([m.juntas[j] for j in a["nos"]])[0]
