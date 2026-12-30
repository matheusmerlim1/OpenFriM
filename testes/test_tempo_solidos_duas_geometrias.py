"""Tempo r66: com "Resultados: perfis" (diagrama desligado), trocar entre a Deformada (e os esforços/tensões, no
sólido deformado) e a Razão (norma) (no indeformado) refazia a fusão dos pontos e as normais do sólido a cada troca:
os guardados da janela tinham UMA geometria. Galpão de 2 122 barras (offscreen): voltar à Razão 180–190 → ~40 ms, à
Deformada da mesma combinação ~170 → ~30 ms. Agora ficam as duas usadas por último (solidos_base.GUARDADOS, ~35 MB
a mais no galpão); o sólido e as normais iguais bit a bit."""
import numpy as np

from interface.janela import solidos_base as SB
from interface.janela.grafico import GraficoMixin
from testes import modelos_grandes as MG
from testes.test_tempo_solidos_normais import _iguais, _janela


def test_alternar_deformada_e_indeformada_sem_refazer(tmp_path, monkeypatch):
    j = _janela(tmp_path, MG.portico_misto())
    combo = j.proj.combos[0]
    g = j.proj.geometria(combo)
    b = SB.base(j, combo)
    r = np.random.default_rng(66)
    deformada = g["pontos"] + r.normal(0, 25, g["pontos"].shape)
    esc = r.normal(size=len(g["elementos"]))
    feitos = {"fundir": 0, "normais": 0}
    orig_def = SB.deformados

    def contar_def(*a, **k):
        feitos["fundir"] += 1
        return orig_def(*a, **k)
    monkeypatch.setattr(SB, "deformados", contar_def)
    ref = {}
    for volta in range(3):
        for nome, pts in (("def", deformada), ("indef", g["pontos"])):
            sol = GraficoMixin.solidos_deformados(j, combo, pts, esc)
            n0 = {id(c) for c in getattr(j, "_solidos_normais", None) or ()}
            nm = SB.com_normais(j, sol)
            if {id(c) for c in j._solidos_normais} - n0:                 # uma geometria nova calculada
                feitos["normais"] += 1
            if volta == 0:                                   # o de antes, sem nada guardado
                ref[nome] = orig_def(b, np.asarray(pts, float) - g["pontos"], esc)
            _iguais(sol, ref[nome])
            _iguais(nm, sol.compute_normals(**SB.NORMAIS))
    assert feitos == {"fundir": 2, "normais": 2}, feitos          # uma vez cada geometria, não a cada troca
    assert len(j._solidos_fundidos) == len(j._solidos_normais) == SB.GUARDADOS


def test_terceira_geometria_sai_a_mais_antiga(tmp_path):
    j = _janela(tmp_path, MG.portico_misto())
    combo = j.proj.combos[0]
    g = j.proj.geometria(combo)
    for k in range(4):
        GraficoMixin.solidos_deformados(j, combo, g["pontos"] + k, None)
    assert len(j._solidos_fundidos) == SB.GUARDADOS
    hs = [c[1] for c in j._solidos_fundidos]
    assert len(set(hs)) == SB.GUARDADOS


def test_a_usada_por_ultimo_fica(tmp_path):
    """Indeformada (Razão) usada entre duas deformadas de combinações diferentes: a que sai é a deformada velha."""
    j = _janela(tmp_path, MG.portico_misto())
    combo = j.proj.combos[0]
    g = j.proj.geometria(combo)
    GraficoMixin.solidos_deformados(j, combo, g["pontos"], None)          # indeformada
    GraficoMixin.solidos_deformados(j, combo, g["pontos"] + 1.0, None)    # deformada da combinação 1
    GraficoMixin.solidos_deformados(j, combo, g["pontos"], None)          # Razão de novo (achada)
    GraficoMixin.solidos_deformados(j, combo, g["pontos"] + 2.0, None)    # deformada da combinação 2
    indef = [c for c in j._solidos_fundidos if c[1] == SB.com_origem.__globals__["hashlib"].blake2b(
        repr(g["pontos"].shape).encode() + np.zeros_like(g["pontos"]).tobytes(), digest_size=16).hexdigest()]
    assert indef                                                          # a indeformada continua guardada
