"""O olho da árvore só MOSTRA (pedido do usuário, 23/dez: "o olho só mostra o item, ele não pode anular nada").

Antes, o desenho fazia ``self.proj.sap = modelo_visivel(...)`` e devolvia o modelo no fim: durante o desenho o
PROJETO ficava com o modelo sem os itens ocultos — uma análise em segundo plano (F5, Verificar modelo, fadiga,
içamento, que recebem o mesmo Projeto) lia esse modelo no meio do caminho e perdia barras, cargas e apoios ocultos.

Agora o Projeto nunca é mexido: o desenho da tela vê uma VISTA dele (ProjetoVista), igual em tudo menos no ``.sap``
(o modelo filtrado só para desenhar). Os métodos do Projeto chamados pelo desenho rodam com a vista como ``self``
(veem o mesmo modelo filtrado que o resto do desenho, como antes); atributos gravados vão para o Projeto; os caches
do Projeto (``proj.__dict__``) são os mesmos. Uma vista por Projeto (a mesma identidade de um desenho para o
outro: caches por id/weakref continuam valendo). Só a vista da tela (e o print da janela) usa o olho; figuras de
relatório, memória e PowerPoint mostram o modelo inteiro."""
from __future__ import annotations

import inspect
import types


class ProjetoVista:
    """O Projeto com outro .sap só para desenhar. ``vista.sap = …`` troca o modelo da vista, nunca o do Projeto."""

    __slots__ = ("_proj", "sap", "__weakref__")

    def __init__(self, proj, sap):
        object.__setattr__(self, "_proj", proj)
        object.__setattr__(self, "sap", sap)

    @property
    def projeto(self):
        """O Projeto de verdade (o modelo inteiro)."""
        return self._proj

    def __getattr__(self, nome):
        proj = object.__getattribute__(self, "_proj")
        attr = inspect.getattr_static(type(proj), nome, None)
        if isinstance(attr, property):
            return attr.fget(self)
        if inspect.isfunction(attr):                     # método: self = a vista (vê o .sap filtrado)
            return types.MethodType(attr, self)
        return getattr(proj, nome)

    def __setattr__(self, nome, valor):
        if nome == "sap":
            object.__setattr__(self, "sap", valor)
        else:
            setattr(self._proj, nome, valor)

    def __delattr__(self, nome):
        delattr(self._proj, nome)

    @property
    def __dict__(self):                                  # proj.__dict__.setdefault(…): os caches do Projeto
        return self._proj.__dict__

    def __bool__(self):
        return True


def olho_vale(j, pl=None) -> bool:
    """O olho vale neste desenho? Só na tela (e no print da janela): figuras de relatório/memória/PowerPoint e
    imagens exportadas (_tema_render ligado) mostram o modelo inteiro."""
    return getattr(j, "_tema_render", None) is None


def vista_de(j, proj, sap):
    """A ProjetoVista de proj com o modelo sap (a mesma de um desenho para o outro); sap é o próprio → proj."""
    if sap is proj.sap:
        return proj
    v = getattr(j, "_projeto_vista", None)
    if v is None or v.projeto is not proj:
        v = j._projeto_vista = ProjetoVista(proj, sap)
    else:
        v.sap = sap
    return v
