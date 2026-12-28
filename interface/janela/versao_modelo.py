"""Versão do modelo na janela (tempo-57): um contador que avança em toda edição, para guardar contas da vista que
só dependem do modelo (barras do SAP, símbolos dos apoios, tamanho do modelo) também FORA do lote do relatório.

Avança: ao marcar o projeto como modificado (qualquer atribuição a ``modificado``), no marco do desfazer, no
desfazer/refazer, ao carregar outro projeto e em todo desenho que não seja só de vista. Só de vista (``so_vista``):
trocar a combinação, a vista, o modo ou o passo e selecionar uma barra — não mexem no modelo, e é nesses que os
guardados valem (antes, cada troca de combinação refazia ~11 ms de contas do modelo no andaime de 11 mil barras).
O guardado é preso ao próprio objeto do modelo (o olho da árvore desenha uma cópia filtrada) e à versão."""
from __future__ import annotations

from contextlib import contextmanager


def versao(j) -> int:
    return j.__dict__.get("_versao_modelo", 0)


def avancar(j) -> None:
    """O modelo pode ter mudado: os guardados por versão deixam de valer."""
    j.__dict__["_versao_modelo"] = versao(j) + 1
    j.__dict__.pop("_memo_versao", None)


@contextmanager
def so_vista(j):
    """Desenho que não muda o modelo (combinação, vista, modo, passo, seleção): a versão não avança."""
    antes = j.__dict__.get("_so_vista", False)
    j.__dict__["_so_vista"] = True
    try:
        yield
    finally:
        j.__dict__["_so_vista"] = antes


def desenho(j) -> None:
    """Início de um desenho: fora de so_vista, a versão avança (o desenho pode vir de uma edição)."""
    if not j.__dict__.get("_so_vista", False):
        avancar(j)


def memo_modelo(j, nome: str, obj, fazer):
    """fazer() guardado para o mesmo objeto do modelo e a mesma versão; no lote do relatório, o plotter_lote.memo
    (o modelo não muda entre as figuras)."""
    from interface.janela.plotter_lote import memo
    if getattr(j, "_plotters_lote", None) is not None:
        return memo(j, nome, obj, fazer)
    guardados = j.__dict__.setdefault("_memo_versao", {})
    g = guardados.get(nome)
    v = versao(j)
    if g is not None and g[0] is obj and g[1] == v:
        return g[2]
    r = fazer()
    guardados[nome] = (obj, v, r)
    return r


def memo_varios(j, nome: str, objs: tuple, vals: tuple, fazer, n: int = 8):
    """fazer() guardado por versão do modelo para os mesmos objetos (``is``) e os mesmos valores (``==``), até n
    chaves por nome (tempo-58: o diagrama de esforço de cada combinação/esforço — trocar a combinação de volta ou
    selecionar uma barra não o refaz). Fora das trocas só de vista a versão avança e tudo é refeito."""
    v = versao(j)
    g = j.__dict__.setdefault("_memo_versao", {})
    lst = g.get(nome)
    if lst is None or lst[0] != v:
        lst = g[nome] = [v, []]
    for o, k, r in lst[1]:
        if k == vals and len(o) == len(objs) and all(a is b for a, b in zip(o, objs)):
            return r
    r = fazer()
    lst[1].append((objs, vals, r))
    del lst[1][:-n]
    return r


class VersaoModeloMixin:
    """``modificado`` como propriedade: marcar (ou desmarcar) avança a versão do modelo. (parte de Janela)."""

    @property
    def modificado(self) -> bool:
        return self.__dict__.get("_modificado", False)

    @modificado.setter
    def modificado(self, v) -> None:
        self.__dict__["_modificado"] = v
        avancar(self)

    def desenhar_so_vista(self, *a, **kw):
        """desenhar() de uma troca só de vista (os guardados por versão do modelo valem)."""
        with so_vista(self):
            return self.desenhar(*a, **kw)
