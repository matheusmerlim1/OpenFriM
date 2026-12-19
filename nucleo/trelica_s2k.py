""".$2k da Treliça/Torre/Andaime (tabela "OPENSEES INTERFACE - TRELICAS"): uma linha por feature com os parâmetros,
as barras geradas e a edição tubo a tubo. Separado de nucleo/trelica3d.py (17/dez, limite de linhas); trelica3d
reexporta linhas_s2k e ler_s2k."""
from __future__ import annotations

from nucleo import andaime_formas as AV, giro_barra as GB, mao_francesa as MF
from nucleo import trelica_geo as TG, trelica_orientar as TO

_NUM = ("tubos", "b0", "h0", "b1", "h1", "painel", "rot", "altura", "nivel", "vao_c", "vao_l", "diametro", "parede") \
    + AV.NUM + MF.NUM + TO.NUM + TG.NUM
_TXT = ("pontas", "padrao", "planta", "apoio", "p_banzo", "p_montante", "p_diagonal", "p_planta", "material",
        "diagonais", "faces", "modo_c", "modo_l", "vaos_c", "vaos_l", "horiz") + AV.TXT + MF.TXT + TO.TXT + TG.TXT
_SIM = ("inverter", "rotuladas", "base", "linhas_tubo", "afastados") + TG.SIM


def linhas_s2k(e: dict) -> list[dict]:
    from nucleo.trelica3d import PADRAO, lista
    out = []
    for t in lista(e):
        d = {"Nome": t["nome"], "Tipo": t["tipo"], "Linhas": ";".join(map(str, t["linhas"])) or "-",
             "Barras": ";".join(map(str, t["barras"])) or "-",
             "Removidos": ";".join(t.get("removidos", [])) or "-",
             "Ajustes": ";".join(f"{k}:{n:g}:{D:g}:{tw:g}" for k, (n, D, tw) in t.get("ajustes", {}).items()) or "-",
             "Extras": ";".join(f"{k}:{p}" for k, p in t.get("extras", [])) or "-", "Giros": GB.texto_feature(t)}
        d.update({k.capitalize(): "Yes" if t.get(k, PADRAO[k]) else "No" for k in _SIM})
        d.update({k.capitalize(): float(t.get(k, PADRAO[k])) for k in _NUM})
        d.update({k.capitalize(): str(t.get(k, PADRAO[k]) or "-") for k in _TXT})
        out.append(d)
    return out


def _lista(v) -> list[str]:
    return [x for x in str(v).split(";") if x not in ("", "-")]


def ler_s2k(linhas: list[dict] | None) -> list[dict]:
    from nucleo.trelica3d import PADRAO
    out = []
    for r in linhas or []:
        try:
            t = dict(PADRAO, nome=str(r["Nome"]), tipo=str(r["Tipo"]),
                     linhas=[int(float(x)) for x in _lista(r["Linhas"])],
                     barras=[int(float(x)) for x in _lista(r["Barras"])],
                     removidos=_lista(r.get("Removidos", "-")),
                     ajustes={x.split(":")[0]: [int(float(x.split(":")[1])), float(x.split(":")[2]),
                                                float(x.split(":")[3])] for x in _lista(r.get("Ajustes", "-"))},
                     extras=[x.split(":") for x in _lista(r.get("Extras", "-"))])
            for k in _SIM:
                t[k] = str(r.get(k.capitalize(), "Yes" if PADRAO[k] else "No")) == "Yes"
            for k in _NUM:
                t[k] = float(str(r.get(k.capitalize(), PADRAO[k])).replace(",", "."))
            t["tubos"] = int(t["tubos"])
            if GB.ler_feature(r.get("Giros")):                # giro barra a barra (só se houver: feature igual à nova)
                t["giros"] = GB.ler_feature(r.get("Giros"))
            for k in _TXT:
                v = str(r.get(k.capitalize(), PADRAO[k]))
                t[k] = "" if v == "-" else v
        except (KeyError, ValueError, IndexError):
            continue
        out.append(t)
    return out
