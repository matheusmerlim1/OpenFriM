"""Rodada 29 de tempo — figuras da memória guardadas também na sessão (interface/janela/cache_figuras): a memória
seguinte no mesmo processo não abre o .pkl nem o .png do cache em disco (arquivos recém-gravados passam pelo
antivírus na 1ª leitura: galpão de 1 913 barras e 624 figuras, 2ª memória 11,6 → 5,1 s). As imagens são os mesmos
bytes; sem o .pkl no disco (podado/apagado) a figura é desenhada de novo; acima de MAX_SESSAO as mais antigas saem."""
import shutil
from pathlib import Path

from interface.janela import cache_figuras as CF
from nucleo import cache_disco as CD
from nucleo.modelador import escrever_s2k
from testes.modelos_galpao import galpao
from testes.test_simulacoes import app, j  # noqa: F401

VISTAS = ["Deformada", "Esforço M3"]


def _memoria(j, saida, combos):
    j.gerar_relatorio({"word": saida}, combos, VISTAS, {"titulo": "T"})
    pasta = saida.parent / "imagens"
    return {p.name: p.read_bytes() for p in sorted(pasta.glob("*.png"))}


def test_segunda_memoria_sem_abrir_o_cache_em_disco(j, tmp_path, monkeypatch):  # noqa: F811
    CF.limpar_sessao()
    j.abrir(str(escrever_s2k(galpao(2, 4, n_combos=3, n_strength=1), tmp_path / "g.$2k")))
    combos = list(j.proj.sap.combos)
    j._rodaram(j._rodar_varias(combos, "1a", "interno"))
    saida = tmp_path / "mc.docx"
    cache = CD.pasta_padrao(saida) / "figuras"
    try:
        img1 = _memoria(j, saida, combos)
        assert len(CF._sessao) > 3
        assert all(m is not None and d is not None for m, d in CF._sessao.values())
        abertos = []
        orig_ler, orig_rb = CD.ler, Path.read_bytes
        monkeypatch.setattr(CD, "ler", lambda p, tipo, ch: (abertos.append(tipo), orig_ler(p, tipo, ch))[1])
        monkeypatch.setattr(Path, "read_bytes", lambda self: (abertos.append(self.parent), orig_rb(self))[1])
        desenhos = []
        orig_d = type(j).desenhar
        monkeypatch.setattr(type(j), "desenhar", lambda self, *a, **k: (desenhos.append(1), orig_d(self, *a, **k))[1])
        img2 = _memoria(j, saida, combos)
        assert "figuras" not in abertos and cache not in abertos and not desenhos
        assert img2 == img1                                          # os mesmos bytes
        assert CD.uso(j.proj)["figuras"] >= len(CF._sessao)
        for a in [*cache.glob("*.pkl"), *cache.glob("*.ofp")]:   # cache em disco apagado (tempo-59: pacotes)
            a.unlink()
        monkeypatch.undo()
        n = []
        monkeypatch.setattr(type(j), "desenhar", lambda self, *a, **k: (n.append(1), orig_d(self, *a, **k))[1])
        assert _memoria(j, saida, combos).keys() == img1.keys() and n
    finally:
        CD.desativar(j.proj)
        CF.limpar_sessao()
        shutil.rmtree(cache.parent, ignore_errors=True)


def test_limite_da_sessao(monkeypatch):
    class J:
        proj = type("P", (), {})()
    monkeypatch.setattr(CF, "MAX_SESSAO", 250)
    monkeypatch.setattr(CD, "pasta", lambda proj: Path("x"))
    CF.limpar_sessao()
    try:
        for k in range(5):
            CF._na_sessao(J, f"c{k}", meta=b"m", dados=b"0" * 100)
        assert [k for _, k in CF._sessao] == ["c3", "c4"]            # as mais antigas saíram
        assert CF._na_sessao(J, "c3") is not None and list(CF._sessao)[-1][1] == "c3"
    finally:
        CF.limpar_sessao()
