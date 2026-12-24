"""Chamada COM direta ao SOLIDWORKS: IDispatch.Invoke com o DISPID guardado (rodada 25 de tempo).

Pelo win32com dinâmico (prop/getattr), cada objeto devolvido pelo SOLIDWORKS (face, corpo) vira um CDispatch novo —
o pywin32 pede a informação de tipo dele (GetTypeInfo, GetTypeAttr, Bind: idas e voltas ao processo do SOLIDWORKS)
antes da primeira chamada, e o nome de cada método é procurado de novo (GetIDsOfNames). Na malha das faces
(sw_com.triangulos: GetFaces, GetTessTriangles e o corpo de cada face) isso custava a maior parte do tempo.

Aqui o objeto fica cru (PyIDispatch, sem embrulho) e o DISPID é pedido UMA vez por (interface, nome) — todos os objetos
da mesma interface do SOLIDWORKS (IFace2, IBody2…) têm o mesmo DISPID para o mesmo nome. O resultado da chamada é o
mesmo do caminho dinâmico (os mesmos valores; objetos voltam crus)."""
from __future__ import annotations

METODO = 1                          # DISPATCH_METHOD: só método (o pywin32 confunde alguns com propriedade)
METODO_OU_PROP = 3                  # DISPATCH_METHOD | DISPATCH_PROPERTYGET: serve para método e para propriedade
_DISPID: dict[tuple[str, str], int] = {}


def cru(o):
    """PyIDispatch do objeto (CDispatch → _oleobj_; o cru fica como está)."""
    return getattr(o, "_oleobj_", o)


def dispid(o, interface: str, nome: str) -> int:
    k = (interface, nome)
    d = _DISPID.get(k)
    if d is None:
        d = _DISPID[k] = o.GetIDsOfNames(nome)
    return d


def _atributo(o, nome, *a):
    """Objeto sem Invoke (objeto falso dos testes): como sw_com.prop."""
    v = getattr(o, nome)
    if not a and hasattr(v, "_oleobj_"):
        return v
    return v(*a) if callable(v) else v


def chamar(o, interface: str, nome: str, *args):
    """o.nome(*args) direto pelo Invoke (o: objeto cru da interface dita); objetos COM voltam crus. Objeto sem
    Invoke (falso, dos testes) é lido como atributo, como sw_com.prop."""
    o = cru(o)
    if not hasattr(o, "Invoke"):
        return _atributo(o, nome, *args)
    return o.Invoke(dispid(o, interface, nome), 0, METODO_OU_PROP, True, *args)


def chamar_sem_cache(o, nome: str, *args):
    """Como chamar, pedindo o DISPID de novo (objeto que pode ser de mais de uma interface: linha ou arco)."""
    o = cru(o)
    if not hasattr(o, "Invoke"):
        return _atributo(o, nome, *args)
    return o.Invoke(o.GetIDsOfNames(nome), 0, METODO_OU_PROP, True, *args)


def metodo(o, interface: str, nome: str, *args):
    """Como chamar, mas só como MÉTODO (DISPATCH_METHOD)."""
    o = cru(o)
    return o.Invoke(dispid(o, interface, nome), 0, METODO, True, *args)


def limpar() -> None:
    """Esquece os DISPIDs (outra versão do SOLIDWORKS aberta depois, testes)."""
    _DISPID.clear()


class SemRedesenho:
    """Gravar sem redesenhar (rodada 25): durante a criação dos membros o SOLIDWORKS não atualiza a vista nem a árvore
    de recursos, não mostra o esboço a cada linha e sabe que há um comando em andamento (não para para redesenhar
    entre as chamadas). Tudo volta como estava no fim, mesmo com erro. Cada ajuste é opcional (versão sem a
    propriedade: segue). Não muda o que é criado — só o que é mostrado."""

    def __init__(self, sw, doc):
        self.sw, self.doc, self.feitos = sw, doc, []

    def _por(self, obj, nome, valor):
        if obj is None:
            return
        try:
            antes = getattr(obj, nome)
            setattr(obj, nome, valor)
            self.feitos.append((obj, nome, antes))
        except Exception:  # noqa: BLE001 — propriedade ausente nesta versão
            pass

    def __enter__(self):
        doc = self.doc
        try:
            vista = doc.ActiveView
        except Exception:  # noqa: BLE001
            vista = None
        self._por(vista, "EnableGraphicsUpdate", False)
        try:
            fm = doc.FeatureManager
        except Exception:  # noqa: BLE001
            fm = None
        self._por(fm, "EnableFeatureTree", False)
        self._por(fm, "EnableFeatureTreeWindow", False)
        try:
            skm = doc.SketchManager
        except Exception:  # noqa: BLE001
            skm = None
        self._por(skm, "DisplayWhenAdded", False)
        self._por(self.sw, "CommandInProgress", True)
        return self

    def __exit__(self, *exc):
        for obj, nome, antes in reversed(self.feitos):
            try:
                setattr(obj, nome, antes)
            except Exception:  # noqa: BLE001
                pass
        self.feitos.clear()
        return False
