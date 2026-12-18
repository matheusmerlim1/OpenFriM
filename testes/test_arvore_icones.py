"""Todo tipo de feature da árvore tem ícone — regressão de 18/dez: os itens "Pega viga-N" apareciam sem ícone (a árvore
usava o tipo "pegaviga" como nome de ícone; o desenho é o do botão, "pega_viga")."""
import pytest
from PySide6.QtGui import QIcon

from nucleo import acessorios as ACC
from nucleo import esboco as S
from nucleo import trelica3d as T3
from testes.test_chapas import app, j  # noqa: F401


def _pintado(ic: QIcon) -> int:
    """Pixels não transparentes do ícone 16 × 16 (0 = ícone em branco)."""
    im = ic.pixmap(16, 16).toImage()
    return sum(1 for x in range(im.width()) for y in range(im.height()) if im.pixelColor(x, y).alpha() > 0)


@pytest.mark.parametrize("tipo", sorted(T3.NOMES))
def test_cada_tipo_de_feature_tem_icone(app, tipo):  # noqa: F811
    from interface.estudo_pm.arvore_features import nome_icone
    from interface.icones import icone
    assert _pintado(icone(nome_icone(tipo), 16)) > 10, tipo


def test_itens_da_arvore_com_icone(j):  # noqa: F811
    """Uma feature de cada tipo (pau de carga, andaime e formas, mão francesa, Pega viga) e cada acessório."""
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    for k, tipo in enumerate(sorted(T3.NOMES)):
        T3.lista(e).append({"tipo": tipo, "nome": f"{T3.NOMES[tipo]}-{k + 1}", "barras": []})
    e.setdefault("acessorios", []).extend({"tipo": t, "nome": f"{t}1", "barras": [1], "no": 1, "d1": 100.0,
                                          "d2": 100.0, "espessura": 8.0, "perna": 5.0} for t in ACC.TIPOS)
    j.arvore.carregar(m)
    its = [it for it in j.arvore._todos() if (it.data(0, 0x0100) or ("",))[0] == "trelica"]
    assert len(its) == len(T3.NOMES)
    sem = [it.text(0) for it in its if _pintado(it.icon(0)) <= 10]
    assert not sem, f"sem ícone: {sem}"
    assert any(it.text(0).startswith("Pega viga-") for it in its)
    acc = [it for it in j.arvore._todos() if (it.data(0, 0x0100) or ("",))[0] == "acessorio"]
    assert len(acc) == len(ACC.TIPOS) and all(_pintado(it.icon(0)) > 10 for it in acc)
