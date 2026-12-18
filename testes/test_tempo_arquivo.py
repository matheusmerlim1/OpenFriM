"""Salvar o .$2k mais rápido (rodada 6 de tempo, 18/dez): ~1,4 milhão de valores no modelo grande passavam pela
cadeia de isinstance de _v; float, int e str agora vão pelo tipo exato, com o MESMO texto (arquivo igual byte a
byte ao de antes, conferido no andaime de 17 430 barras: 1,4 → 0,8 s)."""
import json

import numpy as np

from nucleo.edicao.exportar_sap import _v


def _v_antigo(x) -> str:
    if isinstance(x, (dict, list, tuple)):
        return json.dumps(x, separators=(",", ":"), ensure_ascii=True)
    if isinstance(x, bool):
        return "Yes" if x else "No"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        return f"{float(x):.10g}"
    s = str(x)
    return f'"{s}"' if (" " in s or not s) else s


def test_v_igual_ao_antigo():
    r = np.random.default_rng(2)
    vals = [0.0, -0.0, 1.0, 1e-300, 1e300, float("inf"), float("-inf"), float("nan"), 1 / 3, 123456789.123456789,
            0, -7, 2 ** 70, True, False, "", "A", "TUBO 48.3x3.2", "a b", np.float64(2.5), np.float32(0.1),
            np.int64(5), np.int32(-3), np.bool_(True), (1, 2), [1.5, "x"], {"a": 1}, None]
    vals += list(r.normal(size=300) * 10.0 ** r.integers(-8, 8, 300)) + [int(x) for x in r.integers(-1e9, 1e9, 50)]
    for x in vals:
        assert _v(x) == _v_antigo(x), repr(x)
