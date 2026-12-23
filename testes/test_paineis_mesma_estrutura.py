"""Os painéis seguem o MESMO padrão (pedido de 23/dez: "o programa tem que seguir um padrão. a estrutura de cada aba
tem que seguir a mesma lógica"): Membro estrutural, Fixação e Cargas têm as caixas na mesma ordem — Tipo → … →
Grupos → Configurações — <grupo> (lista do que foi selecionado) → parâmetros —, os mesmos botões (Novo grupo, Excluir
grupo, Remover, Limpar) e todas as caixas recolhem pelo título."""
from PySide6.QtWidgets import QGroupBox, QPushButton

from interface.recolher import seta
from testes.test_interface_solidworks import app, j  # noqa: F401


def _caixas(painel):
    """Títulos (sem o nome do grupo) das caixas de 1º nível do painel, na ordem do layout."""
    lay, out = painel.layout(), []
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        if isinstance(w, QGroupBox) and not w.isHidden():
            out.append(w.title().split(" — ")[0])
    return out


def _botoes(painel):
    return {b.text() for b in painel.findChildren(QPushButton)}


def _estrutura(titulos):
    """O que tem de ser igual: a 1ª caixa é a do tipo; Grupos vem logo antes de Configurações."""
    k = titulos.index("Grupos")
    return titulos[0].split(" ")[0], titulos[k:k + 2]


def test_membro_fixacao_e_cargas_mesma_ordem_de_caixas(j):  # noqa: F811
    from interface.esboco.painel_membro import PainelMembro
    pm = PainelMembro()
    membro = _caixas(pm)
    assert _estrutura(membro) == ("Tipo", ["Grupos", "Configurações"])
    for tipo in ("apoio", "no", "dist", "ponto"):
        j.abrir_carga_clique(tipo)
        t = _caixas(j.pcc)
        assert _estrutura(t) == _estrutura(membro), (tipo, t)
        assert t.index("Configurações") < t.index("Parâmetros")          # parâmetros abaixo da lista, como no Membro
        assert {"Novo grupo", "Excluir grupo", "Remover", "Limpar"} <= _botoes(j.pcc)
        assert {"Novo grupo", "Excluir grupo", "Remover", "Limpar"} <= _botoes(pm)
        assert all(seta(g) is not None for g in j.pcc.findChildren(QGroupBox))     # recolhem pelo título
        assert j.pcc.lb_titulo.text() and j.cc_g_itens.title() == "Configurações — " + j.cc_gr_atual()["nome"]
    j.cc_fechar()


def test_campos_novos_das_cargas_tem_dica_e_traducao(j):  # noqa: F811
    from interface.dicas_campos_textos import dica
    from nucleo import idioma as I
    j.abrir_carga_clique("dist")
    novos = ["Modo da direção", "Plano", "Ângulo no plano (de u para v)", "Sistema dos componentes", "Cor do padrão",
             "qx", "qy", "qz", "q1", "q2", "q3", "Px", "P1", "Fx", "Mz"]
    for rot in novos:
        d = dica(rot)
        assert d is not None, rot
        for cod in ("en", "es"):
            assert I._ler(cod).t(d[1]) != d[1], (cod, rot)
    j.cc_fechar()
