""".$2k do Aparar/Estender de perfil (nucleo.aparar_perfil): tabela "OPENSEES INTERFACE - APARAR PERFIL", uma linha
por feature. Corpos e limites: "barra@ax,ay,az,bx,by,bz;…" (barra e eixo original); plano: "ox,oy,oz,nx,ny,nz"."""
from __future__ import annotations

TABELA = "OPENSEES INTERFACE - APARAR PERFIL"


def _refs(lst) -> str:
    return ";".join(f"{r['barra']}@" + ",".join(f"{v:.9g}" for v in list(r["a"]) + list(r["b"])) for r in lst) or "-"


def _ler_refs(txt) -> list[dict]:
    out = []
    for x in str(txt).split(";"):
        if "@" not in x:
            continue
        f, v = x.split("@")
        c = [float(q) for q in v.split(",")]
        out.append({"barra": int(float(f)), "a": c[:3], "b": c[3:6]})
    return out


def linhas_s2k(e: dict) -> list[dict]:
    out = []
    for a in e.get("aparos", []):
        if a.get("_previa"):
            continue                                          # prévia do painel aberto não vai para o arquivo
        pl = a.get("plano") or {}
        out.append(dict(Nome=a["nome"], Tipo=a["tipo"], Modo=a["modo"], Corpos=_refs(a["corpos"]),
                        Limites=_refs(a.get("limites", [])),
                        Plano=",".join(f"{v:.9g}" for v in list(pl["o"]) + list(pl["n"])) if pl else "-",
                        Ref=str(pl.get("ref") or "-") if pl else "-",
                        BarraPlano=pl.get("barra") if pl and pl.get("barra") is not None else -1,
                        Estender="Yes" if a.get("estender", True) else "No", Folga=float(a.get("folga", 0.0)),
                        T=float(a.get("t") or 0)))
    return out


def ler_s2k(linhas: list[dict] | None) -> list[dict]:
    out = []
    for r in linhas or []:
        try:
            a = {"nome": str(r["Nome"]), "tipo": str(r["Tipo"]), "modo": str(r["Modo"]),
                 "corpos": _ler_refs(r["Corpos"]), "limites": _ler_refs(r.get("Limites", "-")),
                 "estender": str(r.get("Estender", "Yes")) == "Yes", "folga": float(r.get("Folga", 0) or 0),
                 "plano": None}
            if str(r.get("Plano", "-")) not in ("-", ""):
                v = [float(q) for q in str(r["Plano"]).split(",")]
                b = int(float(r.get("BarraPlano", -1)))
                a["plano"] = {"o": v[:3], "n": v[3:6], "ref": str(r.get("Ref", "Plano")), "barra": b if b >= 0 else None}
            if float(r.get("T", 0) or 0):
                a["t"] = float(r["T"])
        except (KeyError, ValueError, IndexError):
            continue
        out.append(a)
    return out
