"""Rodada 26 de tempo — memória de cálculo de ponta a ponta num galpão sintético de treliças (testes/modelos_galpao):
conta os desenhos da vista 3D (o que domina o tempo) e confere um teto de tempo largo (não frágil). Antes da rodada
26 cada resultado do Apêndice desenhava o modelo 4× (um por ângulo) e todas as figuras vista × combinação eram
desenhadas; agora 1 desenho por resultado (menos a razão) e as vista × combinação só as que o Word usa.
Galpão de 2 000 barras e 70 combinações (medido): 42,8 → 18,6 s na 1ª memória, 20,7 → 11,3 s na 2ª; pico de RAM
da memória 2 222 → 1 846 MB."""
import time

from nucleo.modelador import escrever_s2k
from testes.modelos_galpao import galpao
from testes.test_simulacoes import app, j  # noqa: F401


def test_memoria_do_galpao_poucos_desenhos_e_tempo(j, tmp_path, monkeypatch):  # noqa: F811
    arq = escrever_s2k(galpao(2, 6, n_combos=6, n_strength=2), tmp_path / "g.$2k")
    j.abrir(str(arq))
    combos = list(j.proj.sap.combos)
    rods = j._rodar_varias(combos, "1a", "interno")
    j._rodaram(rods)
    n = []
    orig = type(j).desenhar
    monkeypatch.setattr(type(j), "desenhar", lambda self, *a, **k: (n.append(1), orig(self, *a, **k))[1])
    vistas = ["Deformada", "Esforço M3"]
    t = time.perf_counter()
    feitos = j.gerar_relatorio({"word": tmp_path / "mc.docx"}, combos, vistas, {"titulo": "T", "verificar": True})
    dt = time.perf_counter() - t
    assert feitos["word"].exists()
    analises = len(combos) * len(vistas)
    assert len(n) <= analises + 2 * len(combos) + 30, len(n)     # 35 hoje; antes da r26, 81
    assert dt < 180, dt
