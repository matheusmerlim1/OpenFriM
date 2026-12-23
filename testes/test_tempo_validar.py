"""validar (antes da análise e a cada edição, no rodapé): o comprimento nulo das barras numa conta só (rodada 7 de
tempo, 23/dez — 17 mil np.linalg.norm no andaime grande). As mesmas mensagens, na mesma ordem."""
import numpy as np

from nucleo import modelador as M
from nucleo.edicao.validacao import validar


def _antigas(m):
    err = []
    for f, b in m.barras.items():
        if b.get("secao") not in m.secoes:
            err.append(f"barra {f}: seção '{b.get('secao')}' não definida")
        if b["i"] not in m.juntas or b["j"] not in m.juntas:
            err.append(f"barra {f}: nó inexistente")
        elif np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]) < 1e-6:
            err.append(f"barra {f}: comprimento nulo")
    return err


def test_mensagens_das_barras_iguais_as_de_antes():
    m = M.novo_modelo()
    rng = np.random.default_rng(2)
    for k in range(1, 40):
        m.juntas[k] = rng.normal(size=3) * 1e3
    m.juntas[40] = m.juntas[1] + [3e-7, 0, 0]                    # 0,3 µm: comprimento nulo
    m.juntas[41] = m.juntas[2] + [2e-6, 0, 0]                    # 2 µm: não é nulo
    for f in range(1, 120):
        m.barras[f] = {"i": int(rng.integers(1, 44)), "j": int(rng.integers(1, 44)), "secao": rng.choice(["A", "B"])}
    m.barras[200] = {"i": 1, "j": 40, "secao": "B"}
    m.barras[201] = {"i": 2, "j": 41, "secao": "A"}
    m.barras[202] = {"i": 3, "j": 3, "secao": "Z"}
    m.secoes["A"] = {"Material": "X"}
    ant = _antigas(m)
    novas = [e for e in validar(m) if e.startswith("barra ")]
    assert novas == ant
    assert any("comprimento nulo" in e for e in ant) and any("inexistente" in e for e in ant)
    assert "barra 201: comprimento nulo" not in ant


def test_sem_barras():
    m = M.novo_modelo()
    assert not [e for e in validar(m) if e.startswith("barra ")]
