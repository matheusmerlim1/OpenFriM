"""Aparar/Estender de perfil (nucleo.aparar_perfil) na gravação da peça soldada do SOLIDWORKS (nucleo.sw_gravar).

- Limite de corpos (ou face de um perfil): a linha do membro vai até o nó (eixo do limite, como no modelo de análise)
  e o corte vira o recurso nativo Aparar/Estender do SOLIDWORKS (IFeatureManager.InsertWeldmentTrimFeature2: tipo de
  canto, extensão permitida, folga de solda, corpos a aparar, corpos-limite) — editável lá como aqui.
- Plano de referência / face de chapa: o nó da ponta já está no plano (o modelo de análise foi até ele), então o
  membro do SOLIDWORKS termina ali, com a ponta reta (plano inclinado em relação à barra: o corte inclinado não vai;
  aviso no log)."""
from __future__ import annotations

import numpy as np

OPC_ESTENDER, OPC_FOLGA = 1, 8           # swWeldmentTrimExtendOption_AllowTrimmedExtensionTrim / _WeldGap


def _vizinhas_em_linha(m, g, tol: float = 1.0) -> list[int]:
    """g e as barras na mesma reta encostadas nela (o perfil-limite partido no nó do encontro)."""
    from .aparar_perfil import _colinear, _eixo
    A, B = _eixo(m, g)
    L = float(np.linalg.norm(B - A))
    u = (B - A) / L
    out = [g]
    for h in m.barras:
        if h != g and _colinear(m, h, A, B, tol):
            s = sorted(float((q - A) @ u) for q in _eixo(m, h))
            if s[1] >= -tol and s[0] <= L + tol:
                out.append(h)
    return out


def plano_aparos(m) -> tuple[list[dict], list[str]]:
    """([{"nome", "cond", "opcoes", "folga" (m), "corpos": [barras], "limites": [barras]}], avisos) — o que
    sw_gravar manda ao SOLIDWORKS."""
    from .aparar_perfil import COND_SW, _perto_de_limites, achar, candidatas
    e = getattr(m, "esboco", None) or {}
    out, avisos = [], []
    for a in e.get("aparos", []):
        if a.get("_previa"):
            continue
        perto = _perto_de_limites(m, a)
        corpos = [f for f in (achar(m, r, perto) for r in a["corpos"]) if f is not None]
        if a["modo"] == "corpos":
            limites = [g for r in a["limites"] for g in candidatas(m, r, todas=True)]
        elif a.get("plano") and a["plano"].get("barra") in m.barras:
            g = a["plano"]["barra"]
            limites = _vizinhas_em_linha(m, g)
        else:
            n = np.asarray(a["plano"]["n"], float)
            for f in corpos:
                b = m.barras[f]
                u = np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)
                if abs(float(u @ n)) < 0.999 * np.linalg.norm(u):
                    avisos.append(f"{a['nome']}: barra {f} com ponta reta no SOLIDWORKS (plano inclinado)")
            continue
        limites = [g for g in dict.fromkeys(limites) if g not in corpos]
        if not corpos or not limites:
            continue
        opc = (OPC_ESTENDER if a.get("estender", True) else 0) | (OPC_FOLGA if a.get("folga") else 0)
        out.append({"nome": a["nome"], "cond": COND_SW[a["tipo"]], "opcoes": opc,
                    "folga": float(a.get("folga", 0.0)) / 1000.0, "corpos": corpos, "limites": limites})
    return out, avisos


def corpo_da_barra(corpos_sw: list, p1, p2) -> int | None:
    """Índice do corpo do SOLIDWORKS (lista de caixas [x1, y1, z1, x2, y2, z2] em m) cujo centro fica mais perto do
    meio da linha p1–p2 (mm)."""
    if not corpos_sw:
        return None
    meio = (np.asarray(p1, float) + np.asarray(p2, float)) / 2000.0
    cs = np.array([[(c[0] + c[3]) / 2, (c[1] + c[4]) / 2, (c[2] + c[5]) / 2] for c in corpos_sw], float)
    return int(np.argmin(np.linalg.norm(cs - meio, axis=1)))


def _metodo(obj, nome, *args):
    return getattr(obj, nome)(*args)


def _disp(c):
    """Corpo devolvido cru pelo COM (PyIDispatch) → objeto com métodos."""
    if type(c).__name__ == "PyIDispatch":
        import win32com.client
        return win32com.client.Dispatch(c)
    return c


def aplicar_sw(doc, fm, plano: dict, arr, log=lambda t: None, chamar=_metodo) -> int:
    """Cria os recursos Aparar/Estender na peça (depois dos membros). arr = sw_gravar._arr, chamar = sw_gravar._call
    (método COM que o pywin32 confunde com propriedade). Devolve quantos."""
    aparos = plano.get("aparos") or []
    if not aparos:
        return 0
    linhas = {f: (p1, p2) for mb, L in plano["membros"].items() for f, (p1, p2, _) in zip(plano["barras"][mb], L)}
    feitos = 0
    for ap in aparos:
        # swSolidBody (de novo: o corte troca os corpos); com sw_gravar._call (Invoke direto, r25) o corpo fica cru —
        # embrulhar cada um pedia a informação de tipo dele ao SOLIDWORKS
        corpos = [c if chamar is not _metodo else _disp(c) for c in (chamar(doc, "GetBodies2", 0, False) or [])]
        caixas = [list(chamar(c, "GetBodyBox")) for c in corpos]

        def sw(fs):
            ks = [corpo_da_barra(caixas, *linhas[f]) for f in fs if f in linhas]
            return [corpos[k] for k in dict.fromkeys(k for k in ks if k is not None)]
        alvo, lim = sw(ap["corpos"]), sw(ap["limites"])
        if not alvo or not lim:
            log(f"aviso: {ap['nome']} sem corpo correspondente no SOLIDWORKS")
            continue
        doc.ClearSelection2(True)
        fe = chamar(fm, "InsertWeldmentTrimFeature2", ap["cond"], ap["opcoes"], ap["folga"], arr(alvo), arr(lim))
        if fe is None:
            log(f"aviso: o SOLIDWORKS não criou {ap['nome']}")
            continue
        try:
            fe.Name = ap["nome"]
        except Exception:  # noqa: BLE001
            pass
        feitos += 1
    log(f"{feitos} recurso(s) Aparar/Estender")
    return feitos
