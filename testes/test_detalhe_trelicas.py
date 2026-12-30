"""Detalhes de treliça (nucleo/detalhe/trelicas): a elevação da treliça INTEIRA, uma por tipo ("TRELIÇA TÍPICA — n
TRELIÇAS"), com rótulo por função, cotas que fecham (painéis n × p, total, altura entre eixos), ângulo da diagonal e
solda TÍP.; detalhe de ligação com o nó inteiro e o triângulo de inclinação; cotas com extensão saindo da peça."""
import numpy as np

from nucleo.detalhe import cotas_coerencia as CC, primitivas as PR, trelicas as TR
from nucleo.detalhe.inclinacao import notas_inclinacao
from testes.detalhe_completo import detalhar
from testes.detalhe_modelos_tipicos import galpao


def _gerar():
    from nucleo.detalhe import estado as E
    m = galpao()
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    d, _e = detalhar(m, est)
    return m, d


def test_trelica_inteira_por_tipo_com_funcoes_cotas_e_solda():
    m, d = _gerar()
    tipos = TR.tipos(m, list(m.barras))
    vs = [v for fo in d.folhas for v in fo.vistas if v.id.startswith("tre:")]
    assert len(vs) == len(tipos) >= 1
    for v, grupo in zip(vs, tipos):
        assert "TRELIÇA" in v.titulo and set(v.geo.barras) == set(grupo[0].barras)   # todas as barras dela
        rot = " ".join(c["texto"] for c in v.cotas if c["tipo"] == "drot")
        assert "BANZO SUPERIOR" in rot and "BANZO INFERIOR" in rot and "DIAGONAL" in rot
        tipos_c = {c["tipo"] for c in v.cotas}
        assert {"h", "v", "dang", "dsolda"} <= tipos_c
        assert any(c.get("tip") for c in v.cotas if c["tipo"] == "dsolda")
        assert any("EIXOS" in c["texto"] for c in v.cotas if c["tipo"] == "v")
    assert CC.conferir(m, d) == []


def test_extensao_das_cotas_sai_da_peca():
    """Toda cota h/v: a linha de extensão começa a no máximo a folga + 0,5 mm do ponto medido da geometria."""
    m, d = _gerar()
    n = 0
    for fo in d.folhas:
        for v in fo.vistas:
            pts = (np.concatenate([np.asarray(v.geo.eixos, float).reshape(-1, 2),       # eixos e contornos (largura
                                   np.asarray(v.geo.contorno, float).reshape(-1, 2)])     # da peça, nó único)
                   - [v.cx, v.cy]) / v.escala
            hw, hh = v.meia
            for c in v.cotas:
                if c["tipo"] not in ("h", "v") or "pa" not in c or c.get("oculta"):
                    continue
                k = 1 if c["tipo"] == "h" else 0
                ext = [p for p in PR.prims_cota(c, hw, hh, v.escala, v.cx, v.cy) if p[0] == "l"][0]
                inicio = ext[2] if k == 1 else ext[1]
                pos = ext[1] if k == 1 else ext[2]
                perto = pts[np.abs(pts[:, 1 - k] - pos) < 1.0]
                assert len(perto), (v.id, c["id"])
                assert float(np.min(np.abs(perto[:, k] - inicio))) <= PR.EXT_FOLGA + 0.5, (v.id, c["id"])
                n += 1
    assert n > 10


def test_inclinacao_fecha_com_o_angulo():
    from types import SimpleNamespace
    d = np.array([np.cos(np.radians(54.5)), np.sin(np.radians(54.5))])
    v = SimpleNamespace(id="lig:1", geo=SimpleNamespace(barras=[7]))
    c = notas_inclinacao(v, [{"pts": [(0, 0), (9, 0), tuple(9 * d)], "barra": 7}])[0]
    assert c["texto"].endswith(f"100 : {100 * min(d) / max(d):.0f}")
