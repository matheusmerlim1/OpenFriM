"""Aba 1 Esboço, grupo de edição: Ponto (também divide a linha), Cortar (tesoura), Aparar/Estender/Deslocar,
Espelhar/Padrões, Converter/Construção/Apagar — como os grupos do CommandManager do SOLIDWORKS."""
from __future__ import annotations


def botoes_editar(j, p, c, f):
    """p = painel da aba; c = fábrica de ações (ícone, texto, função, dica, atalho); f = ativa ferramenta do esboço."""
    pto = c("ponto", "Ponto", lambda: f("ponto"), "Ponto de esboço (para cotas e relações). Clicado sobre uma linha, "
            "divide a linha ali em duas")
    p.grande(pto, [pto, c("dividir", "Dividir linha", lambda: f("ponto"),
                          "Dividir entidades: clique na linha onde ela se parte em duas (fica um ponto ali)")])
    p.separador()
    p.grande(c("tesoura", "Cortar", lambda: f("tesoura"), "Tesoura: passe o mouse — o trecho que sai fica vermelho; "
               "clique corta; arraste com o botão apertado para cortar tudo o que o mouse cruzar", "X"))
    p.coluna([c("aparar", "Aparar", lambda: f("aparar"), "Aparar: clique no trecho que sai (fica vermelho antes)", "T"),
              c("estender", "Estender", lambda: f("estender"), "Estender até a próxima entidade"),
              c("deslocar", "Deslocar…", lambda: j._acao_esboco("deslocar"), "Deslocar (offset) as selecionadas")])
    p.coluna([c("espelhar", "Espelhar", lambda: j._acao_esboco("espelhar"),
                "Espelhar as selecionadas na linha de centro selecionada"),
              c("padrao_linear", "Padrão linear…", lambda: j._acao_esboco("padrao_linear"), "Cópias em linha"),
              c("padrao_circular", "Padrão circular…", lambda: j._acao_esboco("padrao_circular"),
                "Cópias em volta de um centro")])
    p.coluna([c("converter", "Converter", lambda: j._acao_esboco("converter"),
                "Converter entidades: linhas/barras de outro plano projetadas neste"),
              c("construcao", "Construção", lambda: j._acao_esboco("construcao"),
                "Geometria de construção (liga/desliga nas selecionadas)"),
              c("apagar", "Apagar", lambda: j.esb.apagar_selecionadas(), "Apagar as selecionadas", None)])
