"""Variação uniforme de temperatura nas áreas (AREA LOADS - TEMPERATURE do SAP2000) — caça erros-35.

Antes a tabela era lida só para avisar ("a casca do programa não tem carga térmica"). A regra do SAP2000 26 foi
medida pela OAPI (testes/bateria_sap_erros34, caso "temp": quadrilátero torto com os 4 nós presos e ΔT = 10 °C) e
é reproduzida exatamente:

- deformação livre do elemento: d_livre = α·ΔT·(p − c) no plano (c = centro dos nós, giros nulos);
- carga nodal equivalente F = K·d_livre (K = a rigidez do elemento usada na análise) — com os nós presos a reação é
  −K·d_livre, a do SAP2000;
- tensão de membrana: σ = D·(ε − α·ΔT·[1, 1, 0]), ou seja σ11 e σ22 menos E·α·ΔT/(1 − ν).

A deformação imposta α·ΔT (α = A1 do material da seção da área no .$2k) fica no padrão (Padrao.temp_areas,
[(área, α·ΔT)]); no .$2k gravado volta como AREA LOADS - TEMPERATURE com o α que o exportador grava. Só nas áreas
de membrana e de casca (a placa não tem rigidez no plano). Gradiente na espessura e joint pattern: aviso."""
from __future__ import annotations

import numpy as np

TABELA = "AREA LOADS - TEMPERATURE"
COM_MEMBRANA = ("membrana", "casca")


def _nome(v) -> str:
    try:
        f = float(v)
        return str(int(f)) if f.is_integer() else str(v)
    except (TypeError, ValueError):
        return str(v)


def ler(m, T: dict, aviso=lambda t: None) -> None:
    """AREA LOADS - TEMPERATURE (Type = Temperature, sem joint pattern) → Padrao.temp_areas."""
    linhas = T.get(TABELA) or []
    if not linhas:
        return
    alfa = {str(r["Material"]): float(r.get("A1", 0.0) or 0.0)
            for r in T.get("MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES", []) if "Material" in r}
    nomes = {_nome(m.rotulos.get("areas", {}).get(k, str(k))): k for k in m.areas}
    fora = 0
    for r in linhas:
        k = nomes.get(_nome(r.get("Area")))
        if k is None or r.get("LoadPat") not in m.padroes:
            continue
        if str(r.get("Type", "Temperature")) != "Temperature" or str(r.get("JtPattern", "None")) not in ("None", ""):
            fora += 1
            continue
        s = m.secoes_area.get(m.areas[k].get("secao")) or {}
        e = alfa.get(str(s.get("Material", "")), 0.0) * float(r.get("Temp", 0.0) or 0.0)
        if e and s.get("tipo") in COM_MEMBRANA:
            m.padroes[r["LoadPat"]].temp_areas.append((k, e))
    if fora:
        aviso(f"{fora} carga(s) de temperatura em área com gradiente ou joint pattern ignorada(s) (só a variação "
              "uniforme é lida)")


def linhas_s2k(m, nome_area) -> list[dict]:
    """De volta para o .$2k: Temp = (α·ΔT)/α, com o α que o exportador grava (concreto 1e-5, aço 1,17e-5)."""
    from nucleo.concreto.s2k import _tipo
    alfa = {k: 1.0e-5 if _tipo(v) == "Concrete" else 1.17e-5 for k, v in m.materiais.items()}
    out = []
    for nome, p in m.padroes.items():
        for k, e in getattr(p, "temp_areas", []):
            if k not in m.areas:
                continue
            a = alfa.get(str((m.secoes_area.get(m.areas[k].get("secao")) or {}).get("Material", "")), 0.0)
            if a:
                out.append({"Area": nome_area(k), "LoadPat": nome, "Type": "Temperature", "Temp": e / a,
                            "JtPattern": "None"})
    return out


def da_combinacao(m, casos) -> dict:
    """{área: α·ΔT} da combinação (fatores já aplicados), só áreas de membrana/casca."""
    out: dict = {}
    for caso, fc in casos:
        p = m.padroes.get(caso)
        for k, e in getattr(p, "temp_areas", []) if p is not None else ():
            a = m.areas.get(k)
            if a is not None and (m.secoes_area.get(a.get("secao")) or {}).get("tipo") in COM_MEMBRANA:
                out[k] = out.get(k, 0.0) + fc * e
    return {k: v for k, v in out.items() if v}


def forcas(mod, mapa: dict, temp: dict) -> np.ndarray | None:
    """(n_nós, 6) cargas nodais equivalentes F = K·d_livre das cascas das áreas com temperatura (eixos da malha);
    None sem temperatura. A mesma conta na montagem completa e na malha reaproveitada (mesmas coordenadas)."""
    if not temp or not getattr(mod, "cascas", None):
        return None
    from nucleo import areas_elemento as AE
    from nucleo.areas_lote import k_cascas_modelo
    idx = [i for k in sorted(temp) for i in mapa.get("cascas", {}).get(k, ())
           if mod.cascas[i]["tipo"] in COM_MEMBRANA]
    if not idx:
        return None
    eps = {i: temp[mod.cascas[i]["area"]] for i in idx}
    cs = [mod.cascas[i] for i in idx]
    X = np.array([[n.x, n.y, n.z] for n in mod.nos], float)
    F = np.zeros((len(mod.nos), 6))
    for i, c, K in zip(idx, cs, k_cascas_modelo(mod, cs)):
        q = np.asarray(c["nos"], int) - 1
        P = X[q]
        R = AE._local(np.ascontiguousarray(P))[1]
        r = P - np.unique(P, axis=0).mean(axis=0)
        r -= np.outer(r @ R[2], R[2])                              # no plano do elemento
        d = np.zeros((len(q), 6))
        d[:, :3] = eps[i] * r
        np.add.at(F, q, (K @ d.reshape(-1)).reshape(-1, 6))
    return F


def aplicar(mod, mapa: dict, temp: dict) -> None:
    """Montagem completa (nucleo.sap.mastan): soma forcas() nas cargas dos nós; mod.casca_e0 (α·ΔT de cada casca)
    para a KG das cascas (nucleo/casca_kg: N = D·(ε − α·ΔT), erros-36) na 2ª ordem e na flambagem."""
    if temp and getattr(mod, "cascas", None):
        e0 = np.zeros(len(mod.cascas))
        for k, e in temp.items():
            for i in mapa.get("cascas", {}).get(k, ()):
                if mod.cascas[i]["tipo"] in COM_MEMBRANA:
                    e0[i] = e
        mod.casca_e0 = e0
    F = forcas(mod, mapa, temp)
    if F is None:
        return
    for i in np.flatnonzero(np.abs(F).max(axis=1) > 0).tolist():
        n, f = mod.nos[i], F[i].tolist()
        n.carga = tuple(a + b for a, b in zip(n.carga, f))


def tensao_termica(E: float, nu: float, e0: float) -> float:
    """σ de membrana impedida da expansão livre: E·α·ΔT/(1 − ν) (em σ11 e σ22)."""
    return E * e0 / (1.0 - nu)


def e0_elementos(proj, combo: str, cascas: list) -> np.ndarray:
    """α·ΔT de cada casca da malha na combinação (zeros sem temperatura)."""
    from nucleo.sap.modelo_sap import expandir
    out = np.zeros(len(cascas))
    if not any(getattr(p, "temp_areas", None) for p in proj.sap.padroes.values()):
        return out
    temp = da_combinacao(proj.sap, expandir(proj.sap, combo))
    for i, c in enumerate(cascas):
        if c["tipo"] in COM_MEMBRANA:
            out[i] = temp.get(c["area"], 0.0)
    return out
