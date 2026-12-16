"""Cores do esboço na vista conforme o fundo (pedido de 16/dez: fundo preto).

Mesmo significado do SOLIDWORKS nos dois fundos: azul = subdefinida, "preta" = totalmente definida, vermelha = em
conflito. No fundo claro a definida é preta; no escuro (preto, escuro, tema escuro, cor escura) vira branca e o azul
e o vermelho ficam claros, para manter o contraste (≥ 4,5:1 nas linhas — testes/test_fundo_preto_contraste.py).
As cores saem na hora de desenhar (paleta(j)), não ficam presas na importação: trocar o fundo redesenha certo."""
from __future__ import annotations
from functools import lru_cache

PALETA_CLARA = {
    "sub": "#0000ff",            # subdefinida: azul do SOLIDWORKS
    "def": "#111111",            # totalmente definida: preta
    "conf": "#b71c1c",           # conflito: vermelho
    "linha": "#0000ff",          # linha sem estado calculado (subdefinida)
    "membro": "#37474f",         # linha que já é membro estrutural
    "sel": "#c66900",            # selecionada: laranja (16/dez: o azul-claro sumia sobre a linha azul)
    "previa": "#00897b",
    "link": "#8e24aa",
    "outro": "#a7b0b8",          # linha de outro esboço (cinza, de propósito apagada)
    "construcao": "#78909c",
    "grade": "#d5dde5",
    "origem": "#d32f2f",
    "cota": "#000000", "cota_sel": "#1e88e5", "cota_conf": "#b71c1c",
    "plano_texto": "#1565c0", "plano_texto_fraco": "#5c8fbf",
}

PALETA_ESCURA = {
    "sub": "#64b5f6",            # azul-claro
    "def": "#ffffff",            # totalmente definida: branca
    "conf": "#ff8a80",           # vermelho-claro
    "linha": "#64b5f6",
    "membro": "#b0bec5",
    "sel": "#ff9100",            # selecionada: laranja-âmbar (o azul-claro já é a subdefinida)
    "previa": "#80cbc4",
    "link": "#e1bee7",
    "outro": "#8a949e",
    "construcao": "#90a4ae",
    "grade": "#4a5058",
    "origem": "#ff6e6e",
    "cota": "#f2f2f2", "cota_sel": "#90caf9", "cota_conf": "#ff8a80",
    "plano_texto": "#90caf9", "plano_texto_fraco": "#64b5f6",
}


# linhas e cotas: ≥ 4,5:1 contra a cor efetiva do fundo (e ≥ 3:1 nas pontas do degradê); auxiliares ≥ 3:1.
# Fora do acerto: "outro" (apagada de propósito) e "grade". A seleção é laranja nos dois fundos: matiz longe do
# azul/preto/branco/vermelho dos estados (contraste só de luminância não separa as três cores ao mesmo tempo).
ESSENCIAIS = ("sub", "def", "conf", "linha", "membro", "cota", "cota_conf", "cota_sel")
AUXILIARES = ("sel", "previa", "link", "construcao", "origem", "plano_texto", "plano_texto_fraco")


def _misturar(cor: str, alvo: str, t: float) -> str:
    a, b = (tuple(int(x.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) for x in (cor, alvo))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def ajustar(cor: str, exigencias, escuro: bool) -> str:
    """Clareia (fundo escuro) ou escurece (claro) a cor aos poucos até cumprir cada (fundo, contraste mínimo)."""
    from interface.fundo_vista import contraste
    alvo = "#ffffff" if escuro else "#000000"
    for passo in range(21):
        c = _misturar(cor, alvo, passo / 20)
        if all(contraste(c, f) >= m for f, m in exigencias):
            return c
    return alvo


@lru_cache(maxsize=32)
def paleta_para_fundo(fundos: tuple) -> dict:
    """Paleta do esboço para as cores do fundo (uma, ou baixo/meio/cima do degradê): escolhe a clara ou a escura
    pela cor do meio e acerta o que ficar sem contraste (tema escuro em degradê cinza, cor escolhida à mão…)."""
    from interface.fundo_vista import cor_escura
    meio = fundos[len(fundos) // 2]
    esc = cor_escura(meio)
    pal = dict(PALETA_ESCURA if esc else PALETA_CLARA)
    for chaves, minimo in ((ESSENCIAIS, 4.5), (AUXILIARES, 3.0)):
        for k in chaves:
            pal[k] = ajustar(pal[k], [(meio, minimo)] + [(f, 3.0) for f in fundos if minimo > 3], esc)
    return pal


def paleta(j) -> dict:
    """Paleta do esboço para o fundo atual da janela j (escolha em ⚙ › Fundo da vista ou o do tema; figura exportada:
    sempre a clara)."""
    from interface import fundo_vista as FV
    cfg = getattr(j, "cfg", None)
    if getattr(j, "_tema_render", None) or cfg is None:
        return PALETA_CLARA
    return paleta_para_fundo(tuple(FV.cores_fundo(cfg, getattr(j, "tema", None))))
