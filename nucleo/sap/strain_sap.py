"""FRAME LOADS - STRAIN do .$2k do SAP2000 → deformações impostas do ModeloSAP (saiu de nucleo/sap/leitura).

- Strain11 (axial) → Padrao.deformacoes; com joint pattern, a média dos dois nós (erros-39, temperatura_sap.
  fator_padrao: é o que as pontas sentem);
- Curvature2/3 (erros-46) → Padrao.curvaturas (Curvature3 = −a2, Curvature2 = −a3 do gradiente α·∇T); com joint
  pattern (erros-47) LINEAR ao longo da barra: a média em curvaturas e a variação em curvaturas_var
  (nucleo/sap/curvatura_linear);
- Strain12/13 e Curvature1 (erros-47) → Padrao.distorcoes (γ12, γ13, κ1), joint pattern pela média (bateria_sap_
  erros47: dá o mesmo nas pontas)."""
from __future__ import annotations


def ler(m, T: dict, rf, jp: dict, fL: float, aviso) -> None:
    from nucleo.sap.temperatura_sap import fator_padrao
    for r in T.get("FRAME LOADS - STRAIN", []):
        f = rf(r["Frame"])
        _ler_strain(m, r, f, fator_padrao(m, jp, f, r), fL, aviso, _extremos(m, jp, f, r))


def _extremos(m, jp: dict, f, r: dict) -> tuple | None:
    """(p_i, p_j) do joint pattern da linha nas pontas da barra; None sem padrão."""
    pn = str(r.get("JtPattern", "None") or "None")
    if pn in ("None", "") or f not in m.barras:
        return None
    v = jp.get(pn, {})
    return v.get(m.barras[f]["i"], 0.0), v.get(m.barras[f]["j"], 0.0)


def _ler_strain(m, r: dict, f, fjp: float, fL: float, aviso, ext: tuple | None = None) -> None:
    """Uma linha de FRAME LOADS - STRAIN (fjp = média do joint pattern nas pontas, 1 sem ele — erros-39).
    Curvature2/3 (erros-46): Curvature3 = −a2 e Curvature2 = −a3 do gradiente (α·∇T), sinais do SAP2000 26.
    Strain12/13 e Curvature1 (erros-47): distorção γ12/γ13 e torção κ1 impostas (Padrao.distorcoes). Curvature2/3
    com joint pattern (erros-47, ext = padrão nas pontas): linear ao longo da barra (nucleo/sap/curvatura_linear)."""
    comp = str(r.get("Component", "Strain11"))
    p = m.padroes[r["LoadPat"]]
    if comp.startswith("Curvature"):
        k = float(r.get("Curvature", 0.0) or 0.0) / fL * fjp
        d = float(r.get("Curvature", 0.0) or 0.0) / fL * (ext[1] - ext[0]) if ext else 0.0
        if (k or d) and comp in ("Curvature2", "Curvature3"):
            p.curvaturas.append((f, -k, 0.0) if comp == "Curvature3" else (f, 0.0, -k))
            if d:
                p.curvaturas_var.append((f, -d, 0.0) if comp == "Curvature3" else (f, 0.0, -d))
        elif k and comp == "Curvature1":
            p.distorcoes.append((f, 0.0, 0.0, k))
        elif k:
            aviso(f"deformação imposta '{comp}' ignorada")
        return
    e = float(r.get("Strain", 0.0) or 0.0) * fjp
    if comp == "Strain11":
        p.deformacoes.append((f, e))
    elif comp in ("Strain12", "Strain13"):
        if e:
            p.distorcoes.append((f, e, 0.0, 0.0) if comp == "Strain12" else (f, 0.0, e, 0.0))
    else:
        aviso(f"deformação imposta '{comp}' ignorada")
