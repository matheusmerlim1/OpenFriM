"""Botões do começo da aba 5 Fixações e cargas (18/dez: "verifique a carga por clique se já tem a carga por nó —
talvez valha a pena juntar os dois"): Fixação e Cargas ▾ (força no nó, momento no nó, distribuída na barra,
concentrada na barra) abrem o MESMO painel (interface/janela/carga_clique.py) já no tipo; Link; Conferir entradas.
Os botões antigos Força nos nós, Carga distribuída e Carga por clique saíram."""
from __future__ import annotations

# tipo do painel → (ícone, texto do menu, dica)
CARGAS = (("no", "forca", "Força no nó", "Força nos nós clicados: direção + valor ou os componentes Fx … Mz; por nó "
           "ou total repartido; carga segundo a norma (força fixa)"),
          ("momento", "momento", "Momento no nó", "Momento nos nós clicados (eixo + valor ou Mx, My, Mz)"),
          ("dist", "distribuida", "Distribuída na barra", "Carga distribuída nas barras clicadas: uniforme ou "
           "trapézio, barra inteira ou trecho, total repartido, pressão × área ou segundo a norma"),
          ("ponto", "concentrada", "Concentrada na barra",
           "Carga concentrada a uma distância do nó I (mm ou fração de L)"))


def botoes_entradas(j, p, c):
    """Aba 5: Fixação, Link | Cargas ▾ (o clique no corpo abre Força no nó), Conferir entradas."""
    from interface.janela.conferir_entradas import abrir_conferir
    j.ac_fixacao = c("fixacao", "Fixação", lambda: j.abrir_carga_clique("apoio"),
                     "Apoios: engaste, rótula, rolete, personalizado (GDL) ou deslizante com atrito — clique nos nós "
                     "ou nas linhas; a vista mostra o apoio antes de aplicar")
    p.grande(j.ac_fixacao)
    p.grande(c("link", "Link", lambda: j.abrir_pm("link"),
               "Prender uma peça a outra por nós que não se tocam (Link do SAP2000): rígido, rotulado, "
               "personalizado ou cinta (só tração, com a cinta recomendada nos resultados)"))
    p.separador()
    j.ac_cargas_menu = {k: c(ic, txt, lambda k=k: j.abrir_carga_clique(k), dica) for k, ic, txt, dica in CARGAS}
    j.ac_cargas = c("cargas", "Cargas", lambda: j.abrir_carga_clique("no"),
                    "Cargas nos nós e nas barras: a seta ▾ escolhe o tipo (força ou momento no nó, distribuída ou "
                    "concentrada na barra); escolha o padrão, a direção e o valor e clique nos nós/barras (Ctrl + "
                    "arrastar = janela). A vista mostra as setas com o valor antes de aplicar; Ctrl+Z desfaz",
                    demo="forca")
    j.bt_cargas = p.grande(j.ac_cargas, list(j.ac_cargas_menu.values()))
    j.ac_conferir = c("conferir_entradas", "Conferir entradas", lambda: abrir_conferir(j),
                      "Lista e destaca na vista o que parece errado: nós soltos, apoio insuficiente (por direção), "
                      "liberações instáveis, cargas fora da barra / zero / unidade suspeita, padrão sem carga, "
                      "combinação vazia. Roda sozinho ao analisar (só avisa)", demo="diagnostico")
    p.grande(j.ac_conferir)
