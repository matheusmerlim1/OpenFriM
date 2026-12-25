"""Tempo r35: as chaves do cache dos 4 ângulos de uma figura do PowerPoint (imagem_analise com angulos=) leem o
modelo, a rodada, a verificação e o estado da tela 1× (cache_figuras.chaves) em vez de 1× por ângulo — 640 chaves no
relatório do andaime, ~0,5 s na linha da tela. As chaves são as mesmas de cache_figuras.chave, ângulo a ângulo."""
from interface.janela import cache_figuras as CF
from nucleo import cache_disco as CD
from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401


def test_chaves_iguais_as_de_chave(j, tmp_path, monkeypatch):  # noqa: F811
    portico(j, "AISC 360-16")
    prm = {"tamanho": (640, 400), "limpa": True, "escala_def": 0.0, "aparar": True}
    cams = ["xy", "xz", None, "iso"]
    assert CF.chaves(j, "C1", "Esforço M3", prm, cams) == [None] * 4      # cache desligado
    CD.ativar(j.proj, tmp_path / "cache")
    try:
        lidas = []
        real = CF.estado_tela
        monkeypatch.setattr(CF, "estado_tela", lambda jj: lidas.append(1) or real(jj))
        chs = CF.chaves(j, "C1", "Esforço M3", prm, cams)
        assert len(lidas) == 1
        assert chs == [CF.chave(j, "C1", "Esforço M3", {**prm, "camera": c}) for c in cams]
        assert chs[2] is None and len(set(chs[:2] + chs[3:])) == 3
        assert CF.chaves(j, "C1", "Esforço M3", prm, [None, None]) == [None, None]
    finally:
        CD.desativar(j.proj)
