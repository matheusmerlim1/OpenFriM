"""Fundo da vista 3D escolhido pelo usuário (⚙ Configurações › Fundo da vista, pedido de 16/dez): o do tema, branco,
degradê como o do SOLIDWORKS, cinza, escuro, preto (16/dez) ou uma cor qualquer. Fica salvo em "vista/fundo" (e "vista/fundo_cor").
Vale só para as vistas da janela; as figuras exportadas continuam no fundo do tema claro.

Fundo escuro (preto, escuro, tema escuro ou cor escura): as cores do que é desenhado por cima trocam para versões
claras (como o SOLIDWORKS em fundo escuro) — ver escuro(), cores_vista() e interface/esboco/cores.py."""
from __future__ import annotations

# chave → (nome no menu, cor de baixo, cor de cima ou None = cor única)
FUNDOS = {
    "tema": ("Do tema", None, None),
    "branco": ("Branco", "#ffffff", None),
    "solidworks": ("Degradê (SOLIDWORKS)", "#ffffff", "#b4c3d6"),
    "cinza": ("Cinza claro", "#d9dce1", None),
    "escuro": ("Escuro", "#1e2023", "#3a3e44"),
    "preto": ("Preto", "#000000", None),
    "cor": ("Outra cor…", None, None),
}


def escolha(cfg) -> tuple[str, str | None, str | None]:
    """(chave, cor de baixo, cor de cima) salvos; chave desconhecida volta para "tema"."""
    k = str(cfg.value("vista/fundo", "tema"))
    if k not in FUNDOS:
        k = "tema"
    if k == "cor":
        return k, str(cfg.value("vista/fundo_cor", "#ffffff")), None
    return k, FUNDOS[k][1], FUNDOS[k][2]


_NOMES = {"white": "#ffffff", "black": "#000000"}


def _rgb(cor: str) -> tuple[float, float, float]:
    h = _NOMES.get(cor, cor).lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def luminancia(cor: str) -> float:
    """Luminância relativa (WCAG 2) de uma cor "#rrggbb" (ou white/black)."""
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in _rgb(cor)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contraste(a: str, b: str) -> float:
    """Razão de contraste WCAG entre duas cores (1 a 21; texto/linha legível ≥ 4,5)."""
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def cores_fundo(cfg, tema: str) -> list[str]:
    """Cores do fundo em uso: [baixo] ou [baixo, meio, cima] no degradê (o do tema, se a escolha for "tema")."""
    from interface import tema as T
    k, baixo, cima = escolha(cfg)
    if k == "tema" or baixo is None:
        baixo, cima = T.cores(tema)["fundo"], T.cores(tema)["fundo_topo"]
    if not cima:
        return [_NOMES.get(baixo, baixo)]
    meio = "#" + "".join(f"{round((x + y) / 2 * 255):02x}" for x, y in zip(_rgb(baixo), _rgb(cima)))
    return [_NOMES.get(baixo, baixo), meio, _NOMES.get(cima, cima)]


def meio(cfg, tema: str) -> str:
    """Cor efetiva do fundo: a única ou o meio do degradê (onde costuma ficar o modelo)."""
    fs = cores_fundo(cfg, tema)
    return fs[len(fs) // 2]


def cor_escura(cor: str) -> bool:
    """A cor contrasta mais com o branco que com o preto?"""
    return contraste(cor, "#ffffff") > contraste(cor, "#000000")


def escuro(cfg, tema: str) -> bool:
    """O fundo da vista é escuro? (vale também a escolha "tema" com tema escuro)."""
    return cor_escura(meio(cfg, tema))


def cores_vista(cfg, tema: str) -> dict:
    """Cores do tema para a vista, acertadas ao fundo escolhido: fundo escuro no tema claro (ou claro no escuro) troca
    textos, rótulos e traços para os do outro lado; barras sem contraste com o fundo (até o meio do degradê) ficam
    azul-claras no escuro (as arestas escuras dos perfis aparecem sobre elas)."""
    from interface import tema as T
    c = dict(T.cores(tema))
    esc = escuro(cfg, tema)
    if esc != (luminancia(c["texto"]) > 0.5):
        o = T.cores("escuro" if esc else "claro")
        c.update(texto=o["texto"], texto_rgb=o["texto_rgb"], rotulo_fundo=o["rotulo_fundo"])
    c["traco"] = "#b0bec5" if esc else "#37474f"           # nós livres, contornos finos
    if esc and contraste(c["barra"], meio(cfg, tema)) < 3:                           # também no tema escuro
        c["barra"] = "#64b5f6"
    return c


def contrastar(cores: dict, cfg, tema: str, minimo: float = 3.0) -> dict:
    """Cores das barras (por perfil/material/única) acertadas ao fundo: a que fica sem contraste com o meio do fundo
    (≥ minimo) ou com as pontas do degradê (≥ 2) é clareada no escuro / escurecida no claro, só na vista (a cor
    escolhida pelo usuário continua gravada como está). Ex.: azul da paleta sobre fundo azul ou cinza médio."""
    from interface.esboco.cores import ajustar
    fs = cores_fundo(cfg, tema)
    exig = [(fs[len(fs) // 2], minimo)] + [(f, 2.0) for f in fs]
    esc = cor_escura(fs[len(fs) // 2])
    return {g: ajustar(c, exig, esc) for g, c in cores.items()}


def pintar(pl, cfg, tema: str) -> None:
    """Fundo de UMA vista conforme a escolha salva (ou o do tema)."""
    from interface import tema as T
    k, baixo, cima = escolha(cfg)
    if k == "tema" or baixo is None:
        T.fundo_vista(pl, tema)
    elif cima:
        pl.set_background(baixo, top=cima)
    else:
        pl.set_background(baixo)


def aplicar(j) -> None:
    """Pinta o fundo de todas as vistas da janela conforme a escolha (ou o do tema)."""
    for pl in (j._vistas() if hasattr(j, "_vistas") else [j.vista]):
        pintar(pl, j.cfg, j.tema)
        try:
            pl.render()
        except Exception:                                   # fora da tela não há janela para redesenhar
            pass


def definir(j, chave: str, cor: str | None = None) -> None:
    """Grava a escolha e aplica. chave "cor" usa a cor dada (ou abre o seletor de cor)."""
    if chave == "cor" and cor is None:
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QColorDialog
        c = QColorDialog.getColor(QColor(str(j.cfg.value("vista/fundo_cor", "#ffffff"))), j, "Cor do fundo da vista")
        if not c.isValid():
            return
        cor = c.name()
    j.cfg.setValue("vista/fundo", chave if chave in FUNDOS else "tema")
    if cor is not None:
        j.cfg.setValue("vista/fundo_cor", cor)
    aplicar(j)
    if getattr(j, "proj", None) and hasattr(j, "desenhar"):
        j.desenhar()                                        # cores das linhas/textos acompanham o fundo


def menu(j, m) -> None:
    """Submenu "Fundo da vista" no menu m, com a escolha atual marcada."""
    from PySide6.QtGui import QActionGroup
    sub = m.addMenu("Fundo da vista")
    grupo = QActionGroup(sub)
    atual = escolha(j.cfg)[0]
    for k, (nome, _, _) in FUNDOS.items():
        a = sub.addAction(nome)
        a.setCheckable(True)
        a.setChecked(k == atual)
        grupo.addAction(a)
        a.triggered.connect(lambda _=False, k=k: definir(j, k))
    return sub
