"""Nº de amostras do anti-aliasing (MSAA) das vistas e figuras — tempo r50.

As figuras saíam diferentes entre duas rodadas iguais (±1 nível em poucos pixels; ~330 figuras no relatório do
andaime). Causa medida (VTK puro, sem pyvista, 2D e 3D): com MSAA de 8 amostras, na placa e driver medidos
(NVIDIA T600, 551.86), CADA desenho da mesma cena dá um de vários resultados nos pixels de borda entre cores
próximas (barra de cores com 256 cores, sombreado suave). Não é a ordem dos atores, o contexto OpenGL, threads,
o pontilhamento (GL_DITHER), as posições das amostras (as mesmas, e fixá-las com ARB_sample_locations não muda) nem a
resolução do MSAA (resolver 2× o mesmo quadro dá bytes iguais): é o conteúdo das amostras de cada desenho. Com 2 ou 4
amostras ainda varia, mais raro (blocos de 4 px na borda da barra de cores sobre o sombreado); com 16 não variou nos
casos medidos; sem anti-aliasing, nunca.

O programa continua com o anti-aliasing do tema do pyvista (MSAA 8 — a escolha é do usuário). A variável de
ambiente OPENFRIM_MSAA_AMOSTRAS troca o nº de amostras (0 = sem anti-aliasing): a suíte de testes usa 0
(testes/conftest.py), e aí duas renderizações iguais dão PNG iguais byte a byte."""
from __future__ import annotations

import os

VARIAVEL = "OPENFRIM_MSAA_AMOSTRAS"


def amostras_pedidas() -> int | None:
    """Nº de amostras pedido pela variável de ambiente (inteiro ≥ 0) ou None (o do tema)."""
    v = os.environ.get(VARIAVEL, "").strip()
    try:
        n = int(v)
    except ValueError:
        return None
    return n if n >= 0 else None


def aplicar(tema=None) -> None:
    """Põe no tema do pyvista (o global, se tema=None) o nº de amostras pedido; sem pedido, não muda nada."""
    n = amostras_pedidas()
    if n is None:
        return
    if tema is None:
        import pyvista as pv
        tema = pv.global_theme
    if n == 0:
        tema.anti_aliasing = None
    else:
        tema.anti_aliasing = "msaa"
        tema.multi_samples = n
