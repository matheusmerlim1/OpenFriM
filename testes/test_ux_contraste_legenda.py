"""UX A10 (25/dez): legendas de caixa da vista 3D (cor por perfil, faixas da razão) com o texto na cor da entrada —
amarelo sobre branco 1,35:1, azul-claro 2,31:1 — e caixa branca também no tema escuro (2,41:1). Agora a cor fica só
no símbolo e o texto/fundo seguem o fundo da vista (tema): razão WCAG ≥ 4,5:1 calculada das cores definidas, nos dois temas."""
from __future__ import annotations

import pytest

from interface import tema as T
from interface.janela import legenda_caixa as LC
from interface.janela.constantes import FAIXAS_AISC
from testes.test_simulacoes import app, j  # noqa: F401
from testes.test_ux_contraste import razao


def _hex(rgb):
    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)


@pytest.mark.parametrize("nome", ["claro", "escuro"])
def test_texto_e_fundo_da_legenda_pelo_tema(j, nome):  # noqa: F811
    j.definir_tema(nome)
    try:
        leg = LC.legenda_caixa(j, j.vista, [[t, c] for _, c, t in FAIXAS_AISC], "rectangle", (0.14, 0.2),
                               "legenda_razao")
        texto, fundo = _hex(leg.GetEntryTextProperty().GetColor()), _hex(leg.GetBackgroundColor())
        assert razao(texto, fundo) >= 4.5, (nome, texto, fundo)
        assert fundo == T.cores(nome)["rotulo_fundo"] or (nome == "claro" and fundo == "#ffffff")
        for i in range(len(FAIXAS_AISC)):
            assert leg.GetEntryColor(i)[0] < 0                          # o texto não herda a cor da entrada
            assert leg.GetEntrySymbol(i).GetPointData().GetScalars() is not None   # a cor vai no símbolo
        assert leg.GetScalarVisibility()
    finally:
        j.definir_tema("claro")


def test_cores_dos_temas_aa():
    for nome in ("claro", "escuro"):
        c = T.cores(nome)
        assert razao(c["texto"] if c["texto"].startswith("#") else {"black": "#000000"}[c["texto"]],
                     c["rotulo_fundo"] if c["rotulo_fundo"].startswith("#") else "#ffffff") >= 4.5
