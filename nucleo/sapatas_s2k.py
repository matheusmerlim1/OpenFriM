"""Sapatas no .$2k: tabela própria OPENSEES INTERFACE - SAPATAS (uma linha por sapata, todos os campos de
nucleo/sapatas_dados.PADRAO + "Apoio" = GDL presos originais, ex. "111111") e, para as sapatas com molas, a tabela
do SAP2000 JOINT SPRING ASSIGNMENTS 1 - UNCOUPLED (U3, R1, R2 em N/mm e N·mm/rad) com esses GDL soltos em JOINT
RESTRAINT ASSIGNMENTS — o arquivo só do SAP2000 (limpo) leva as molas e o SAP2000 analisa igual. Na leitura, o apoio
original volta (as molas são refeitas pelos dados da sapata)."""
from __future__ import annotations

from nucleo import sapatas_dados as D

T_MOLAS = "JOINT SPRING ASSIGNMENTS 1 - UNCOUPLED"
_COLS = {k: "".join(p.capitalize() for p in k.split("_")) for k in D.PADRAO}      # phi_a → PhiA


def _gdl_molas(m, j) -> tuple:
    """GDL que viram mola: U3 sempre; R1 e R2 só se estavam presos (o apoio rotulado continua rotulado)."""
    r = tuple(m.restricoes.get(j, (False,) * 6))
    return (False, False, True, bool(r[3]), bool(r[4]), False)


def restricao_exportada(m, j, r) -> tuple:
    """GDL presos gravados no .$2k: sem os que viram mola."""
    from nucleo.sapatas import molas
    if molas(m, j) is None:
        return tuple(r)
    g = _gdl_molas(m, j)
    return tuple(bool(x) and not y for x, y in zip(r, g))


def molas_s2k(m, nome_junta) -> list[dict]:
    from nucleo.sapatas import molas, sapatas
    out = []
    for j in sapatas(m):
        k = molas(m, j)
        if k is None:
            continue
        g = _gdl_molas(m, j)
        out.append({"Joint": nome_junta(j), "CoordSys": "GLOBAL", "U1": 0.0, "U2": 0.0, "U3": k[0],
                    "R1": k[1] if g[3] else 0.0, "R2": k[2] if g[4] else 0.0, "R3": 0.0})
    return out


def linhas_s2k(m, nome_junta) -> list[dict]:
    from nucleo.sapatas import sapatas
    out = []
    for j, s in sapatas(m).items():
        r = m.restricoes.get(j, (False,) * 6)
        out.append({"Joint": nome_junta(j), "Apoio": "".join("1" if x else "0" for x in r),
                    **{_COLS[k]: s[k] for k in D.PADRAO}})
    return out


def ler_s2k(linhas: list[dict] | None, junta) -> dict:
    """{junta: (dados, apoio original | None)}; linha ruim é pulada."""
    out = {}
    for r in linhas or []:
        try:
            d = {k: r.get(c, D.PADRAO[k]) for k, c in _COLS.items()}
            d = {k: (v.replace(",", ".") if isinstance(v, str) else v) for k, v in d.items()}
            ap = r.get("Apoio")
            ap = str(int(float(ap))).zfill(6) if isinstance(ap, (int, float)) else str(ap or "").strip().zfill(6)
            apoio = tuple(c == "1" for c in ap) if len(ap) == 6 and set(ap) <= {"0", "1"} else None
            out[junta(r["Joint"])] = (D.normalizar(d), apoio)
        except (KeyError, ValueError, TypeError):
            continue
    return out


def aplicar_leitura(m, T: dict, junta) -> None:
    """Leitura do .$2k: m.sapatas e o apoio original dos nós com molas."""
    from nucleo.sapatas import TABELA
    m.sapatas = {}
    for j, (s, apoio) in ler_s2k(T.get(TABELA), junta).items():
        if j not in m.juntas:
            continue
        if apoio is not None and any(apoio):
            m.restricoes[j] = apoio
        if any(m.restricoes.get(j, ())):
            m.sapatas[j] = s
