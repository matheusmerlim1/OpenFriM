"""Gravação dos chumbadores no .$2k (tabela OPENSEES INTERFACE - CHUMBADORES; o arquivo só do SAP2000 não leva).
Colunas de 21/dez: Produto, AutoCriterio, AutoTipos, CargaFs; ligação (Ligacao, N, NAuto, Raio, Bx, By, Hp, Laje) —
arquivo sem elas = placa de base, genérico; Ligacao=laje (24/dez) = direto na laje (ha = Laje). Vergalhão
(21/dez): Ponta (reto/gancho), Eh (mm; 0 = 4,5·d) — arquivo sem elas = reto; Material "CA-50" e Diametro "V16"
etc. nas colunas de sempre. Ex, Ey (24/dez): posição da barra no ressalto (mm; arquivo sem elas = centrada);
Grupo (24/dez): apoios no mesmo ressalto ("-" ou sem a coluna = sozinho); Ang0 (24/dez): ângulo do
1º chumbador em graus ("-" ou sem a coluna = π/n).
Mínimos da N-0134 (N0134) e solda
barra–membro do ressalto (SoldaB, SoldaLw, Eletrodo, SoldaLinhas), 21/dez — arquivo sem elas = sem N-0134 (mínimos do
ACI 318-19 17.9) e a solda padrão. Reexportado por nucleo/chumbadores."""
from __future__ import annotations

from nucleo import chumbadores_catalogo as K
from nucleo import chumbadores_dados as D


def linhas_s2k(m, nome_junta) -> list[dict]:
    out = []
    for j, ch in sorted(getattr(m, "chumbadores", {}).items()):
        out.append({"Joint": nome_junta(j), "Tipo": ch["tipo"], "Linhas": int(ch["linhas"]),
                    "Colunas": int(ch["colunas"]), "Sx": float(ch["sx"]), "Sy": float(ch["sy"]), "Diametro": ch["d"],
                    "Material": ch["material"], "Hef": float(ch["hef"]), "Fc": float(ch["fc"]),
                    "Fissurado": bool(ch["fissurado"]), "Borda": float(ch["borda"] or 0.0),
                    "Ha": float(ch["ha"] or 0.0), "Np": float(ch["np"] or 0.0), "Auto": bool(ch["auto"]),
                    "Graute": bool(ch["graute"]), "Fator": float(ch["fator"] or 0.0),
                    "Produto": ch.get("produto") or "Generico", "AutoCriterio": ch.get("auto_criterio", "diametro"),
                    "AutoTipos": _sem_acento(ch.get("auto_tipos", "todos")),
                    "CargaFs": ch.get("carga_fs", "estatica"), "Ligacao": ch.get("ligacao", "placa"),
                    "N": int(ch.get("n", D.PADRAO["n"])), "NAuto": bool(ch.get("n_auto")),
                    "Raio": float(ch.get("raio") or 0.0), "Ponta": ch.get("ponta") or "reto",
                    "Eh": float(ch.get("eh") or 0.0), "N0134": bool(ch.get("n0134")),
                    "SoldaB": float(ch.get("solda_b", D.PADRAO["solda_b"])),
                    "SoldaLw": float(ch.get("solda_lw", D.PADRAO["solda_lw"])),
                    "Eletrodo": ch.get("solda_eletrodo", D.PADRAO["solda_eletrodo"]),
                    "SoldaLinhas": int(ch.get("solda_linhas", D.PADRAO["solda_linhas"])),
                    **{c: float(ch.get(k, D.PADRAO[k])) for k, c in (("bx", "Bx"), ("by", "By"), ("hp", "Hp"),
                                                                       ("laje", "Laje"))},
                    "Ex": float(ch.get("ex") or 0.0), "Ey": float(ch.get("ey") or 0.0),
                    "Grupo": ch.get("grupo") or "-",
                    "Ang0": "-" if ch.get("ang0") is None else float(ch["ang0"])})
    return out


def _sem_acento(t: str) -> str:
    """'químico' → 'quimico' no .$2k (texto ASCII); _com_acento desfaz."""
    return t.replace("í", "i").replace("â", "a")


def _com_acento(t: str) -> str:
    return {_sem_acento(k): k for k in D.AUTO_TIPOS}.get(str(t).strip(), "todos")


def _sim(v) -> bool:
    return v is True or str(v).strip().lower() in ("yes", "true", "sim", "1")


def rotulo(v) -> str:
    """Texto de um rótulo lido do .$2k: o leitor devolve '1' como 1.0 (diâmetro do chumbador, nome do link da
    cinta)."""
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v).strip()


def _ligacao(r: dict) -> dict:
    """Campos da ligação (colunas de 21/dez; arquivo antigo = placa de base com os padrões)."""
    lig = str(r.get("Ligacao") or "placa").strip()
    out = {"ligacao": lig if lig in ("placa", "ressalto", "laje") else "placa", "n_auto": _sim(r.get("NAuto"))}
    out["n"] = int(float(r.get("N") or D.PADRAO["n"]))
    out["raio"] = float(str(r.get("Raio") or 0).replace(",", ".")) or None
    for k, c in (("bx", "Bx"), ("by", "By"), ("hp", "Hp"), ("laje", "Laje")):
        v = r.get(c)
        out[k] = D.PADRAO[k] if v in (None, "") else float(str(v).replace(",", "."))
    for k, c in (("ex", "Ex"), ("ey", "Ey")):                     # barra fora do centro do ressalto (24/dez)
        out[k] = float(str(r.get(c) or 0).replace(",", "."))
    g = rotulo(r.get("Grupo") or "")                              # ressalto comum (24/dez); "-" = sozinho
    out["grupo"] = "" if g in ("-", "") else g
    a = str(r.get("Ang0") if r.get("Ang0") is not None else "-").strip().replace(",", ".")   # 24/dez; "-" = π/n
    out["ang0"] = None if a in ("-", "") else float(a)
    return out


def _solda(r: dict) -> dict:
    """N-0134 e solda do ressalto (colunas de 21/dez; arquivo antigo = sem N-0134, solda padrão)."""
    out = {"n0134": _sim(r.get("N0134"))}
    for k, c in (("solda_b", "SoldaB"), ("solda_lw", "SoldaLw"), ("solda_linhas", "SoldaLinhas")):
        v = r.get(c)
        out[k] = D.PADRAO[k] if v in (None, "") else float(str(v).replace(",", "."))
    out["solda_eletrodo"] = str(r.get("Eletrodo") or D.PADRAO["solda_eletrodo"]).strip()
    return out


def ler_s2k(linhas: list[dict] | None, junta) -> dict:
    from nucleo.chumbadores import normalizar
    out = {}
    for r in linhas or []:
        try:
            num = {k: float(str(r.get(c, 0)).replace(",", ".")) for k, c in
                   (("sx", "Sx"), ("sy", "Sy"), ("hef", "Hef"), ("fc", "Fc"), ("borda", "Borda"), ("ha", "Ha"),
                    ("np", "Np"), ("fator", "Fator"))}
            ch = {"tipo": str(r["Tipo"]), "linhas": int(float(r["Linhas"])), "colunas": int(float(r["Colunas"])),
                  "d": rotulo(r["Diametro"]), "material": str(r["Material"]), "fissurado": _sim(r.get("Fissurado")),
                  "auto": _sim(r.get("Auto")), "graute": _sim(r.get("Graute")), **num}
            prod = str(r.get("Produto") or "").strip()            # coluna de 21/dez; arquivos antigos: genérico
            ch["produto"] = prod if prod in K.familias() or prod == D.TODOS else None
            ch["auto_criterio"] = str(r.get("AutoCriterio") or "diametro").strip()      # colunas de 21/dez (tarde)
            ch["auto_tipos"] = _com_acento(r.get("AutoTipos") or "todos")
            ch["carga_fs"] = str(r.get("CargaFs") or "estatica").strip()
            ch.update(_ligacao(r))
            ch["ponta"] = str(r.get("Ponta") or "reto").strip()                    # vergalhão (21/dez)
            ch["eh"] = float(str(r.get("Eh") or 0).replace(",", ".")) or None
            ch.update(_solda(r))
            out[junta(r["Joint"])] = normalizar(ch)
        except (KeyError, ValueError, TypeError):
            continue
    return out
