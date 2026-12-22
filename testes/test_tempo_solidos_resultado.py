"""Sólidos dos perfis nos resultados (rodada 4 de tempo do Analisar, 22/dez): os trechos indeformados são montados uma
vez por malha (interface/janela/solidos_base) e cada desenho só leva os pontos pela deformada. Conferido contra a
conta antiga (copiada aqui): pontos, células e valores IGUAIS bit a bit — prédio com contraventamento, pórtico com
ponto de inserção, rótula e link (malha com trechos partidos) — e o tempo de 3 vistas seguidas."""
import time
from types import SimpleNamespace

import numpy as np
import pytest

from interface.janela.grafico import GraficoMixin
from nucleo import modelos_prontos as MP
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG


def _antigo(self, combo, pts_def, escalares=None):
    """GraficoMixin.solidos_deformados até 22/dez (um sólido por elemento, refeito a cada desenho)."""
    import pyvista as pv
    from interface.perfil_ui import malha_perfis
    from nucleo import perfil_3d as P3
    from nucleo.conversor_sap import deslocamentos_no
    m = self.proj.sap
    g = self.proj.geometria(combo)
    mapa = self.proj.mapa(combo)
    D = np.asarray(pts_def, float) - g["pontos"]
    partes = []
    for f, info in mapa["barras"].items():
        if f not in m.barras:
            continue
        b = m.barras[f]
        sec = m.secoes.get(b.get("secao"), {})
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        oi = oj = np.zeros(3)
        if b.get("jt_off"):
            oi, oj = deslocamentos_no(m, f)
        L = float(np.linalg.norm(xj - xi))
        if L <= 0:
            continue
        cortes = np.asarray(info["estacoes"], float)
        for k, e in enumerate(info["elementos"]):
            a, c = cortes[k] / L, cortes[k + 1] / L
            pa = xi + (xj - xi) * a + oi + (oj - oi) * a
            pc = xi + (xj - xi) * c + oi + (oj - oi) * c
            try:
                sol = malha_perfis([(P3.aneis_3d(pa, pc, sec, int(b.get("cardinal", 10) or 10),
                                                 float(b.get("ang", 0.0) or 0.0)), pc - pa)])
            except (KeyError, ZeroDivisionError, ValueError, FloatingPointError):
                continue
            if sol is None or not sol.n_points:
                continue
            V = np.asarray(sol.points, float)
            u = (pc - pa) / max(float(np.linalg.norm(pc - pa)), 1e-12)
            t = np.clip(((V - pa) @ u) / max(float(np.linalg.norm(pc - pa)), 1e-12), 0.0, 1.0)[:, None]
            ni, nj = g["elementos"][e - 1]
            sol.points = V + D[ni] * (1 - t) + D[nj] * t
            sol.point_data["resultado"] = np.full(len(V), float(escalares[e - 1]) if escalares is not None else 0.0)
            sol.cell_data["elem"] = np.full(sol.n_cells, e - 1)
            partes.append(sol)
    if not partes:
        return None
    out = partes[0].merge(partes[1:]) if len(partes) > 1 else partes[0]
    return out.extract_surface() if not isinstance(out, pv.PolyData) else out


def _iguais(a, b):
    assert a.n_points == b.n_points and a.n_cells == b.n_cells
    assert np.array_equal(np.asarray(a.points), np.asarray(b.points))
    assert np.array_equal(np.asarray(a.faces), np.asarray(b.faces))
    assert np.array_equal(np.asarray(a.point_data["resultado"]), np.asarray(b.point_data["resultado"]))
    assert np.array_equal(np.asarray(a.cell_data["elem"]), np.asarray(b.cell_data["elem"]))


def _janela(tmp_path, sap):
    return SimpleNamespace(proj=Projeto(tmp_path / "m.$2k", tmp_path / "t", sap))


@pytest.mark.parametrize("modelo", ["predio", "misto"])
def test_solidos_iguais_ao_antigo(tmp_path, modelo):
    if modelo == "predio":
        sap = MP.gerar("predio", {"vaos_x": 2, "vaos_y": 1, "pavimentos": 2, "contraventamento": True})
    else:
        sap = MG.portico_misto()
    j = _janela(tmp_path, sap)
    r = np.random.default_rng(5)
    for combo in j.proj.combos[:3]:
        g = j.proj.geometria(combo)
        pts = g["pontos"] + r.normal(0, 30, g["pontos"].shape)
        esc = r.normal(size=len(g["elementos"]))
        for e in (esc, None, esc * 3):
            _iguais(GraficoMixin.solidos_deformados(j, combo, pts, e), _antigo(j, combo, pts, e))
        _iguais(GraficoMixin.solidos_deformados(j, combo, g["pontos"], esc), _antigo(j, combo, g["pontos"], esc))


def test_solidos_refeitos_quando_a_secao_muda(tmp_path):
    sap = MP.gerar("predio", {"vaos_x": 1, "vaos_y": 1, "pavimentos": 1})
    j = _janela(tmp_path, sap)
    c = j.proj.combos[0]
    pts = j.proj.geometria(c)["pontos"]
    a = GraficoMixin.solidos_deformados(j, c, pts)
    f = next(iter(sap.barras))
    sap.barras[f]["ang"] = 90.0                                    # sem atualizar a malha: a assinatura muda
    b = GraficoMixin.solidos_deformados(j, c, pts)
    _iguais(b, _antigo(j, c, pts))
    assert not np.array_equal(np.asarray(a.points), np.asarray(b.points))


def test_tempo_tres_vistas_folgado(tmp_path):
    sap = MP.gerar("predio", {"vaos_x": 4, "vaos_y": 4, "pavimentos": 6, "contraventamento": True})
    j = _janela(tmp_path, sap)
    c = j.proj.combos[0]
    g = j.proj.geometria(c)
    esc = np.arange(len(g["elementos"]), dtype=float)
    t0 = time.perf_counter()
    for _ in range(3):
        assert GraficoMixin.solidos_deformados(j, c, g["pontos"], esc).n_points
    assert time.perf_counter() - t0 < 20.0          # medido: ~0,6 s as três (antes ~3,5 s cada)


def test_cor_da_razao_igual_a_um_pv_color_por_valor():
    import pyvista as pv
    from interface.janela.constantes import faixa_aisc
    from interface.janela.vista_razao import _rgb
    r = np.random.default_rng(2)
    v = np.concatenate([r.uniform(0, 1.5, 3000), [0.0, -0.0, 0.5, 0.7, 0.9, 1.0, 1.0000001, 99.0, -1.0]])
    antigo = np.array([pv.Color(faixa_aisc(float(x))).int_rgb for x in v], np.uint8).reshape(-1, 3)
    assert np.array_equal(_rgb(v), antigo)
    assert _rgb([]).shape == (0, 3) and _rgb(list(v[:5])).dtype == np.uint8


def test_aneis_3d_em_lote_iguais_ao_laco_por_ponto():
    from nucleo import modelador as M
    from nucleo import perfil_3d as P3
    secoes = [M.secao_catalogo(n, "A36") for n in ("W150X13", "W310X38.7", "C150X12.2", "L76X76X6.4", "HSS6X6X1/4")
              if _tem(n)]
    secoes += [{"Shape": "Pipe", "t3": 48.3, "tw": 3.2}, {"Shape": "Box/Tube", "t3": 100, "t2": 50, "tf": 5, "tw": 5},
               {"Shape": "Angle", "t3": 76, "t2": 76, "tf": 6.4, "tw": 6.4}, {"Shape": "Tee", "t3": 100, "t2": 80},
               {"Shape": "Pipe", "t3": 48.3, "tw": 3.2, "Tubos": 3}, {"Area": 900.0}]
    r = np.random.default_rng(4)
    for s in secoes:
        for card in (1, 5, 10, 11):
            xi, xj, ang = r.normal(0, 3000, 3), r.normal(0, 3000, 3), float(r.uniform(-180, 180))
            novo = P3.aneis_3d(xi, xj, s, card, ang)
            _, e2, e3 = P3.eixos_barra(xi, xj, ang)
            rs = P3.aneis(s)
            if int(s.get("Tubos", 1) or 1) > 1:
                continue                                           # feixe: mesmos anéis deslocados (igual abaixo)
            c = P3.deslocamento_caixa(card, s, rs)
            antigo = [np.array([np.asarray(xi, float) + (p[0] + c[0]) * e3 + (p[1] + c[1]) * e2 for p in a])
                      for a in rs]
            assert len(novo) == len(antigo) and all(np.array_equal(a, b) for a, b in zip(novo, antigo))


def _tem(nome):
    from nucleo import modelador as M
    try:
        M.secao_catalogo(nome, "A36")
        return True
    except Exception:  # noqa: BLE001
        return False
