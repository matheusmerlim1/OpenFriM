"""Padrão das abas (regra do usuário, 23/dez: "a estrutura de cada aba tem que seguir a mesma lógica").

Pilar/Viga de concreto (aba 4) e Tubo de andaime (aba 3) abrem o MESMO painel do Membro estrutural (aba 2), com as
mesmas caixas na mesma ordem (Tipo de membro → Seleção → Grupos → … → Alinhamento), o mesmo título "Membro
estrutural — …", o "Editar…" ao lado do tamanho e ✓/✗ no cabeçalho; as abas 2, 3 e 4 têm os botões na ordem criar →
editar/ajustar → cargas → verificar → material/norma (23/dez: a aba 3 ganhou Cargas EN 12811-1, Analisar
abraçadeiras e a norma EN 12811-1)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco as S  # noqa: E402
from testes.test_interface_solidworks import app, j  # noqa: E402,F401  (fixtures)


def _linhas(j):
    e = S.esboco_do_modelo(j.proj.sap)
    S.nova_linha(e, (0.0, 0, 0), (0.0, 0, 3000))


def _caixas(pm) -> list[str]:
    """Títulos das caixas visíveis, na ordem do painel, sem o complemento entre parênteses / após o travessão."""
    from PySide6.QtWidgets import QGroupBox
    gs = [g for g in pm.findChildren(QGroupBox) if g.isVisibleTo(pm)]
    gs.sort(key=lambda g: g.mapTo(pm, g.rect().topLeft()).y())
    return [g.title().split(" (")[0].split(" —")[0] for g in gs]


def _abrir(j, elemento):
    if elemento == "tubo":
        j.ac_tubo_andaime.trigger()
    else:
        j.esb.abrir_membro(elemento=elemento)
    pm = j.esb.pmb
    pm.resize(360, 2400)
    pm.adjustSize()
    return pm


def test_mesmas_caixas_na_mesma_ordem_do_membro(j):
    _linhas(j)
    base = None
    for el in (None, "pilar", "viga", "tubo"):
        pm = _abrir(j, el)
        cx = _caixas(pm)
        assert pm.lb_titulo.text().startswith("Membro estrutural"), (el, pm.lb_titulo.text())
        editar = pm.bt_editar_tubo if el == "tubo" else pm.bt_editar
        assert editar.text() == "Editar…" and editar.isVisibleTo(pm), el
        assert pm.bt_ok.isVisibleTo(pm) if hasattr(pm, "bt_ok") else True
        if base is None:
            base = cx
            assert cx.index("Seleção") < cx.index("Grupos") < cx.index("Alinhamento do perfil"), cx
        assert cx == base, (el, cx, base)
        j.esb.fechar_membro()


def test_tubo_fica_dentro_da_selecao(j):
    from PySide6.QtWidgets import QGroupBox
    _linhas(j)
    pm = _abrir(j, "tubo")
    assert pm.g_andaime.parent() is pm.g_selecao and isinstance(pm.g_selecao, QGroupBox)
    assert pm.g_selecao.title().startswith("Seleção (tubo de andaime")
    pm.bt_editar_tubo.click()                                   # Editar… → Personalizado (Ø e parede livres)
    assert pm.cb_tubo.currentText() == "Personalizado"
    j.esb.fechar_membro()
    pm = _abrir(j, None)                                        # aba 2 de novo: título e seletor de volta
    assert pm.g_selecao.title() == pm.titulo_selecao and not pm.sel.isHidden()
    j.esb.fechar_membro()


def _ordem(j, aba):
    return [b for b in j.cm.paginas[aba].botoes if b != "|"]


ETAPAS = ("criar", "ajustar", "cargas", "verificar", "biblioteca")
CRIAR = {"Membro estrutural", "Chapa / Área", "Treliça", "Torre", "Andaime", "Plataforma", "Contraventamento",
         "Mão francesa", "Pega viga", "Guarda-corpo", "Tubo de andaime", "Cabo", "Combinar em treliça",
         "Pilar de concreto", "Viga de concreto", "Laje", "Sapata"}
CARGAS = {"Cargas EN 12811-1", "Cargas pré-estabelecidas"}
VERIFICAR = {"Lista de soldas", "Verificar abraçadeiras", "Analisar abraçadeiras", "Verificar lajes"}
BIBLIOTECA = {"Materiais", "Seções", "Norma e parâmetros", "Meus perfis…", "Material concreto", "Norma de concreto",
              "EN 12811-1:2003"}                     # Seções e Norma na aba 2 (UX A16, 25/dez)


def _etapa(b):
    return ("criar" if b in CRIAR else "cargas" if b in CARGAS else "verificar" if b in VERIFICAR
            else "biblioteca" if b in BIBLIOTECA else "ajustar")


def test_botoes_criar_ajustar_verificar(j):
    """Abas 2, 3 e 4 na mesma ordem: criar → editar/ajustar → cargas → verificar → material/biblioteca/norma (a 4
    não tem botão de ajuste: os seus ajustes são o Editar… dos painéis)."""
    for aba in ("2 Perfil", "3 Treliça e pau de carga", "4 Concreto"):
        etapas = [_etapa(b) for b in _ordem(j, aba)]
        assert etapas == sorted(etapas, key=ETAPAS.index), (aba, list(zip(_ordem(j, aba), etapas)))
        assert etapas[0] == "criar" and "verificar" in etapas, (aba, etapas)
        assert "ajustar" in etapas or aba == "4 Concreto", (aba, etapas)
    e3 = {_etapa(b) for b in _ordem(j, "3 Treliça e pau de carga")}
    assert e3 == set(ETAPAS), e3                               # aba 3 tem os 5 grupos (23/dez)


def _grupos_na_faixa(pg) -> list[list[str]]:
    """Botões da página entre os traços (QFrame VLine), na ordem da faixa."""
    from PySide6.QtWidgets import QFrame, QToolButton
    grupos, atual = [], []
    lay = pg.h
    for k in range(lay.count()):
        w = lay.itemAt(k).widget()
        if isinstance(w, QFrame) and w.frameShape() == QFrame.VLine:
            grupos.append(atual)
            atual = []
        elif w is not None:
            atual += [b.defaultAction().text() for b in ([w] if isinstance(w, QToolButton) else
                                                         w.findChildren(QToolButton))]
    return grupos + [atual]


def test_aba3_grupos_separados_por_traco(j):
    """Aba 3: Criar | Ajustar | Cargas de andaime | Verificar | Norma — cada grupo entre traços, como as abas 2 e 4."""
    from interface.janela.ribbon_trelica import GRUPOS
    assert _grupos_na_faixa(j.cm.paginas["3 Treliça e pau de carga"]) == [list(v) for v in GRUPOS.values()]
