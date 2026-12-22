"""Soltar do botão esquerdo nos painéis que selecionam por clique (Fixação/Cargas e Içamento).

O estilo de câmera do VTK (trackball) PEGA O FOCO do mouse ao apertar o botão (GrabFocus) para girar a vista: o
LeftButtonReleaseEvent vai só para ele e os observadores da janela não recebem o soltar — o clique no nó nunca
selecionava (22/dez: "estou tentando fixar essa estrutura mas não está funcionando"; o realce ao passar o mouse
funcionava). O fim da interação do estilo (EndInteractionEvent, disparado ao soltar mesmo sem arrastar) faz as vezes do
soltar; o observador é de uma vez só."""
from __future__ import annotations


def ouvir_soltar(j, it, soltou) -> bool:
    """Liga, até o próximo fim de interação do estilo atual, soltou(x, y) com a posição do evento. False sem estilo."""
    st = it.GetInteractorStyle() if hasattr(it, "GetInteractorStyle") else None
    if st is None:
        return False
    anterior = getattr(j, "_soltar_estilo", None)
    if anterior is not None:                               # um só pendente (clique novo antes do fim do anterior)
        anterior[0].RemoveObserver(anterior[1])

    def fim(_o, _e):
        st.RemoveObserver(tag)
        j._soltar_estilo = None
        soltou(*it.GetEventPosition())

    tag = st.AddObserver("EndInteractionEvent", fim)
    j._soltar_estilo = (st, tag)
    return True
