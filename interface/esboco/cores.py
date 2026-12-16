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
    "cinta": "#ad1457",          # link-cinta (só tração): rosa-escuro, para não confundir com o link roxo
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
    "cinta": "#f48fb1",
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
AUXILIARES = ("sel", "previa", "link", "cinta", "construcao", "origem", "plano_texto", "plano_texto_fraco")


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
    return _separar(pal, meio, fundos, esc)


def _lab(cor: str):
    """CIE L*a*b* (D65) de "#rrggbb"."""
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
           for c in (int(cor.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))]
    X = (0.4124 * lin[0] + 0.3576 * lin[1] + 0.1805 * lin[2]) / 0.95047
    Y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    Z = (0.0193 * lin[0] + 0.1192 * lin[1] + 0.9505 * lin[2]) / 1.08883
    f = [t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116 for t in (X, Y, Z)]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def distancia(a: str, b: str) -> float:
    """Diferença de cor percebida (ΔE CIE76): ≥ DIST_MIN = dá para distinguir uma linha da outra."""
    return sum((p - q) ** 2 for p, q in zip(_lab(a), _lab(b))) ** 0.5


DIST_MIN = 30.0
DISTINTAS = ("def", "sub", "conf", "sel")      # o usuário tem de distinguir estas entre si, não só do fundo


def _separar(pal: dict, meio: str, fundos: tuple, esc: bool) -> dict:
    """Fundo de tom médio (cinza médio, azul, verde, vermelho escolhidos à mão): acertar o contraste empurra tudo
    para o branco (ou o preto) e a subdefinida, a definida, o conflito e a seleção ficam iguais. Aí a cor vai para
    o OUTRO lado do fundo (escura num fundo médio-escuro, clara num médio-claro), com o mesmo matiz e ≥ 3:1."""
    from interface.fundo_vista import contraste
    exig = [(meio, 3.0)] + [(f, 2.0) for f in fundos]
    feitas = [pal["def"]]
    for k in DISTINTAS[1:]:
        bases = (PALETA_CLARA[k], PALETA_ESCURA[k])
        cands = [_misturar(b, alvo, t / 20) for b in bases for alvo in ("#000000", "#ffffff") for t in range(21)]
        cands = [c for c in cands if all(contraste(c, f) >= m for f, m in exig)]   # mesmo matiz, mais claro/escuro
        if min(distancia(pal[k], c) for c in feitas) < DIST_MIN and cands:
            pal[k] = max(cands, key=lambda c: min(distancia(c, f) for f in feitas))
        feitas.append(pal[k])
    pal["linha"], pal["cota_conf"] = pal["sub"], pal["conf"]
    return pal


def paleta(j) -> dict:
    """Paleta do esboço para o fundo atual da janela j (escolha em ⚙ › Fundo da vista ou o do tema; figura exportada:
    sempre a clara)."""
    from interface import fundo_vista as FV
    cfg = getattr(j, "cfg", None)
    if getattr(j, "_tema_render", None) or cfg is None:
        return PALETA_CLARA
    return paleta_para_fundo(tuple(FV.cores_fundo(cfg, getattr(j, "tema", None))))
