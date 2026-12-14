"""Cor das linhas/perfis na vista do modelo (09/dez: "adicione a opção de editar a cor das linhas, cores iguais para
mesmo perfil ou para mesmo material").

m.cores = {"modo": "perfil" | "material" | "unica", "perfil": {seção: "#rrggbb"}, "material": {material: "#rrggbb"},
           "unica": "#rrggbb"} — o que não foi escolhido usa a paleta padrão (20 cores, sem repetir até a 20ª).
Gravado no .$2k na tabela própria OPENSEES INTERFACE - CORES (o SAP2000 ignora).
"""
from __future__ import annotations

TABELA = "OPENSEES INTERFACE - CORES"
MODOS = {"perfil": "Mesma cor para o mesmo perfil", "material": "Mesma cor para o mesmo material",
         "unica": "Uma cor só"}
COR_UNICA = "#455a64"
# tab10 + tab20 (pares claros) — as 10 primeiras iguais às de antes (tab10)
PALETA = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22",
          "#17becf", "#aec7e8", "#ffbb78", "#98df8a", "#ff9896", "#c5b0d5", "#c49c94", "#f7b6d2", "#c7c7c7",
          "#dbdb8d", "#9edae5"]


def cores(m) -> dict:
    c = getattr(m, "cores", None)
    if not isinstance(c, dict):
        c = {}
        m.cores = c
    c.setdefault("modo", "perfil")
    c.setdefault("perfil", {})
    c.setdefault("material", {})
    c.setdefault("unica", COR_UNICA)
    return c


def modo(m) -> str:
    md = cores(m)["modo"]
    return md if md in MODOS else "perfil"


def grupo_da_barra(m, f, md: str | None = None) -> str:
    md = md or modo(m)
    sec = m.barras[f]["secao"]
    if md == "material":
        return str(m.secoes.get(sec, {}).get("Material", "?"))
    if md == "unica":
        return "Todas as barras"
    return sec


def grupos(m, md: str | None = None) -> list[str]:
    md = md or modo(m)
    return sorted({grupo_da_barra(m, f, md) for f in m.barras})


def cor_padrao(k: int) -> str:
    return PALETA[k % len(PALETA)]


def mapa(m, md: str | None = None, primeira: str | None = None) -> dict:
    """{grupo: '#rrggbb'} — escolhida pelo usuário ou da paleta (pela ordem alfabética dos grupos).
    primeira: cor do 1º grupo da paleta (o tema CAESAR usa o azul-aço dos tubos)."""
    md = md or modo(m)
    c = cores(m)
    if md == "unica":
        return {"Todas as barras": c.get("unica") or COR_UNICA}
    salvas = c[md]
    return {g: salvas.get(g) or (primeira if k == 0 and primeira else cor_padrao(k))
            for k, g in enumerate(grupos(m, md))}


def cor_da_barra(m, f) -> str:
    md = modo(m)
    return mapa(m, md)[grupo_da_barra(m, f, md)]


def definir(m, md: str, grupo: str | None = None, cor: str | None = None) -> None:
    """Muda o modo; com grupo/cor, grava a cor do grupo (cor None = volta à da paleta)."""
    if md not in MODOS:
        raise ValueError(f"modo de cor '{md}' desconhecido")
    c = cores(m)
    c["modo"] = md
    if grupo is None:
        return
    if md == "unica":
        c["unica"] = cor or COR_UNICA
    elif cor:
        c[md][grupo] = cor.lower()
    else:
        c[md].pop(grupo, None)


def rgb(hexa: str) -> tuple[float, float, float]:
    h = hexa.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def linhas_s2k(m) -> list[dict]:
    c = getattr(m, "cores", None)
    if not c:
        return []
    out = [{"Tipo": "Modo", "Nome": "-", "Cor": c.get("modo", "perfil")}]
    if c.get("unica") and c["unica"] != COR_UNICA:
        out.append({"Tipo": "Unica", "Nome": "-", "Cor": c["unica"]})
    for tipo, chave in (("Perfil", "perfil"), ("Material", "material")):
        out += [{"Tipo": tipo, "Nome": nm, "Cor": cor} for nm, cor in sorted(c.get(chave, {}).items())]
    return out


def ler_s2k(linhas: list[dict]) -> dict:
    c = {"modo": "perfil", "perfil": {}, "material": {}, "unica": COR_UNICA}
    for r in linhas or []:
        t, nm, cor = str(r.get("Tipo", "")), str(r.get("Nome", "")), str(r.get("Cor", ""))
        if t == "Modo" and cor in MODOS:
            c["modo"] = cor
        elif t == "Unica":
            c["unica"] = cor
        elif t in ("Perfil", "Material"):
            c[t.lower()][nm] = cor
    return c
