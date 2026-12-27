"""Ctrl+Z mais rápido (rodada 7 de tempo, 18/dez): o estado do modelo é guardado com nucleo.copia_rapida.copia em vez
de copy.deepcopy (~0,25 → 0,12 s por marco no modelo grande, e o mesmo no desfazer/refazer). A cópia tem de ser
IGUAL à do deepcopy: mesmos valores e tipos, objetos repetidos continuam repetidos (e os distintos, distintos),
tupla só de imutáveis é a própria tupla, nada da cópia é o original (salvo imutáveis)."""
import copy
from dataclasses import dataclass, field

import numpy as np

from nucleo import modelador as M
from nucleo.copia_rapida import copia
from testes.cronometro import mais_rapida


@dataclass
class _Carga:
    nome: str
    nos: list = field(default_factory=list)


class _Propria:
    """Classe com __deepcopy__ próprio: vai para o deepcopy (com o mesmo memo)."""

    def __init__(self, v):
        self.v = v

    def __deepcopy__(self, memo):
        return _Propria(copy.deepcopy(self.v, memo) + ["copiado"])


def _mesma(a, b, orig, ida: dict, idb: dict) -> bool:
    """a (deepcopy) e b (copia) iguais em valor, tipo e no padrão de identidade em relação ao original."""
    if type(a) is not type(b):
        return False
    if not isinstance(a, (int, float, str, bool, type(None))):
        visto = id(orig) in ida
        if ida.setdefault(id(orig), id(a)) != id(a) or idb.setdefault(id(orig), id(b)) != id(b):
            return False
        if (a is orig) != (b is orig):
            return False
        if visto:                                                 # já comparado (e estrutura que se contém)
            return True
    if isinstance(a, dict):
        return list(a) == list(b) and all(_mesma(a[k], b[k], orig[k], ida, idb) for k in a)
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(_mesma(x, y, o, ida, idb) for x, y, o in zip(a, b, orig))
    if isinstance(a, np.ndarray) and a.dtype == object:
        return a.shape == b.shape and _mesma(list(a.ravel()), list(b.ravel()), list(orig.ravel()), ida, idb)
    if isinstance(a, np.ndarray):
        return (a.dtype == b.dtype and a.shape == b.shape and a.strides == b.strides
                and np.array_equal(a, b, equal_nan=True) and not np.shares_memory(b, orig))
    if hasattr(a, "__dict__"):
        return _mesma(vars(a), vars(b), vars(orig), ida, idb)
    return a == b or (a != a and b != b)


def test_igual_ao_deepcopy_com_objetos_repetidos():
    F = np.array([1.0, -2.0, 0.0, 0.0, 0.0, 3.5])
    comum = [1, 2, [3]]
    rec: list = [0]
    rec.append(rec)                                               # lista que contém a si mesma
    t_atomos = (1, 2.5, "x", None, True)
    estado = {
        "juntas": {k: np.array([k, 2.0 * k, -k]) for k in range(50)},
        "fortran": np.asfortranarray(np.arange(12.0).reshape(3, 4)),
        "fatia": np.arange(20.0)[::3],
        "objetos": np.array([{"a": 1}, [2]], dtype=object),
        "escalares": [np.float64(1.5), np.int64(3), 2 ** 70, 1e-300, float("nan"), b"b", 1 + 2j],
        "cargas": [(k, F) for k in range(30)] + [(99, F.copy())],  # o MESMO array em várias cargas
        "padrao": _Carga("V", [(1, F), (2, F)]),
        "dois": [comum, comum, {"c": comum}],
        "tuplas": [t_atomos, t_atomos, ((1, 2), (3, comum)), ()],
        "rec": rec,
        "propria": _Propria([1, 2]),
        "conjunto": {1, 2, 3},
        (1, 2): "chave tupla",
    }
    a, b = copy.deepcopy(estado), copia(estado)
    assert _mesma(a, b, estado, {}, {})
    assert b["cargas"][0][1] is b["cargas"][5][1] is b["padrao"].nos[0][1] and b["cargas"][0][1] is not F
    assert b["tuplas"][0] is t_atomos and b["rec"][1] is b["rec"] and b["propria"].v[-1] == "copiado"
    b["juntas"][0][0] = 123.0
    assert estado["juntas"][0][0] == 0.0                          # cópia independente


def test_modelo_real_igual_e_desfazer_volta(tmp_path):
    from testes.test_abracadeira_giro import _andaime_vento
    m, _ = _andaime_vento(tmp_path)
    M.carga_nodal(m, "W", next(iter(m.juntas)), (1, 2, 3, 0, 0, 0))
    v = vars(m)
    assert _mesma(copy.deepcopy(v), copia(v), v, {}, {})


def test_mais_rapida_que_deepcopy():
    F = [np.arange(6.0) for _ in range(200)]
    estado = {"padroes": [_Carga(str(k), [(j, F[j % 200]) for j in range(2000)]) for k in range(8)],
              "barras": {k: {"i": k, "j": k + 1, "secao": "S", "ang": 0.0, "rel": (False,) * 12} for k in range(8000)}}
    # r48: medidas intercaladas, mínimo de cada e nova tentativa (testes/cronometro) — uma medida só falhava sob carga
    mais_rapida(lambda: copia(estado), lambda: copy.deepcopy(estado), fator=1.2, folga=0.05)
