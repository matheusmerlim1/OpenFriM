"""Escolha do "Gerar automático" (pedido do usuário 29/dez): o botão abre um diálogo com o que entra no detalhamento —
folhas (isométrica com a lista de material detalhada, vistas ortogonais, prancha geral com a lista consolidada,
folha única), quais vistas de plano (frontal, superior, lateral esq./dir., posterior, inferior), detalhes de
ligação/treliça/contraventamento, notas gerais, formato e escala automáticos ou fixos. A última escolha fica nas
preferências do usuário (estado.prefs()["automatico"]).

aplicar(est, escolha) monta o estado: as edições de vistas, cotas e balões voltam ao automático (como antes), as
folhas são as escolhidas, as vistas padrão desmarcadas ficam apagadas e as vistas extra (lateral direita, posterior,
inferior) entram como vistas do usuário numa folha própria "Vistas adicionais"."""
from __future__ import annotations

from nucleo import idioma as I
from nucleo.detalhe import estado as E, formatos as F

PLANOS = ("frontal", "superior", "lateral", "lateral_dir", "posterior", "inferior")
PADRAO_VISTAS = ("frontal", "superior", "lateral")          # as da folha "vistas"
EXTRAS = tuple(p for p in PLANOS if p not in PADRAO_VISTAS)
ESCOLHA = {"conjunto": True, "vistas": list(PADRAO_VISTAS), "geral": True, "unica": False, "ligacoes": True,
           "notas": True, "formato": "", "escala": ""}
ROTULOS = {"conjunto": "Isométrica com a lista de material detalhada", "geral": "Prancha geral com a lista consolidada",
           "unica": "Folha única (vistas, isométrica e listas numa folha)",
           "ligacoes": "Detalhes de ligação, treliça e contraventamento", "notas": "Notas gerais em todas as folhas",
           "formato": "Formato", "escala": "Escala"}
ID_EXTRAS = "fx"


def escolha_salva() -> dict:
    """A última escolha do usuário (com as chaves que faltarem no padrão)."""
    d = E.prefs().get("automatico")
    return normalizar(d if isinstance(d, dict) else {})


def normalizar(d: dict) -> dict:
    out = {k: (list(v) if isinstance(v, list) else v) for k, v in ESCOLHA.items()}
    for k, v in (d or {}).items():
        if k == "vistas" and isinstance(v, (list, tuple)):
            out[k] = [p for p in PLANOS if p in v]
        elif k in ("formato", "escala"):
            out[k] = str(v or "") if (k != "formato" or not v or v in F.FORMATOS) else ""
        elif k in ESCOLHA:
            out[k] = bool(v)
    return out


def guardar(escolha: dict) -> None:
    p = E.prefs()
    p["automatico"] = normalizar(escolha)
    E.gravar_prefs(p)


def folhas(esc: dict) -> list[dict]:
    """Registros das folhas (nucleo/detalhe/folhas) da escolha; nada marcado = a folha de conjunto."""
    regs = []
    vs = [p for p in esc["vistas"] if p in PADRAO_VISTAS]
    if esc["unica"]:
        regs.append({"id": "f1", "tipo": "unica"})
    else:
        if esc["conjunto"]:
            regs.append({"id": "f1", "tipo": "conjunto"})
        if vs:
            regs.append({"id": "f2", "tipo": "vistas"})
    if esc["geral"]:
        regs.append({"id": "f3", "tipo": "geral"})
    if [p for p in esc["vistas"] if p in EXTRAS]:
        regs.append({"id": ID_EXTRAS, "tipo": "branca", "nome": I.t("Vistas adicionais")})
    if not regs:
        regs.append({"id": "f1", "tipo": "conjunto"})
    for r in regs:
        if esc["formato"]:
            r["formato"] = esc["formato"]
        n = F.ler_escala(esc["escala"]) if esc["escala"] else None
        if n:
            r["escala"] = float(n)
    return regs


def _posicoes(formato: str, n: int) -> list[tuple[float, float]]:
    """Centros das vistas extra na folha própria: 2 por linha, de cima para baixo (o carimbo fica embaixo)."""
    r = F.moldura(formato)
    cols = 2 if n > 1 else 1
    lin = (n + cols - 1) // cols
    out = []
    for k in range(n):
        i, j = k % cols, k // cols
        out.append((r.x + r.w * (i + 0.5) / cols, r.y + r.h * (1 - (j + 0.6) / (lin + 0.4))))
    return out


def aplicar(est: dict, esc: dict) -> None:
    """Estado do detalhamento conforme a escolha (dentro de um ed.editar: desfazível de uma vez)."""
    esc = normalizar(esc)
    est["vistas"], est["cotas"], est["baloes"] = {}, {}, {}
    est["folhas"] = folhas(esc)
    est["opcoes"]["ligacoes"] = bool(esc["ligacoes"])
    est["opcoes"]["unica"] = bool(esc["unica"])
    if not esc["unica"]:
        for p in PADRAO_VISTAS:
            if p not in esc["vistas"]:
                est["vistas"][p] = {"apagada": True}
    est["vistas_usuario"] = [u for u in est["vistas_usuario"] if str(u.get("folha")) != ID_EXTRAS]
    ex = [p for p in esc["vistas"] if p in EXTRAS]
    fmt = esc["formato"] or est.get("formato") or F.PADRAO
    for k, (p, pos) in enumerate(zip(ex, _posicoes(fmt, len(ex)))):
        est["vistas_usuario"].append({"id": f"{ID_EXTRAS}v{k + 1}", "tipo": p, "folha": ID_EXTRAS, "pai": None,
                                      "pos": [float(pos[0]), float(pos[1])]})
    if not esc["notas"]:
        est["notas"] = [n for n in est["notas"] if not n.get("gerais")]


def notas(des, est: dict) -> None:
    """Bloco NOTAS GERAIS (texto padrão) nas folhas geradas que ainda não têm um (depois de gerar as folhas)."""
    from nucleo.detalhe import anotacoes as AN
    tem = {str(n.get("folha")) for n in est["notas"] if n.get("gerais")}
    for fo in des.folhas:
        if fo.id in tem or fo.tipo == "lista":
            continue
        pos, t = AN.colocar_gerais(fo, AN.texto_padrao())
        k = max([int(n["id"]) for n in est["notas"] if str(n.get("id", "")).isdigit()] + [0]) + 1
        est["notas"].append({"id": k, "folha": fo.id, "pos": [float(pos[0]), float(pos[1])], "texto": t,
                             "gerais": True})
