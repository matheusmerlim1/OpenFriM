"""Tempo r49: nas figuras do relatório (lote de plotter_lote) os perfis 3D esmaecidos sob as cargas
(selecao.perfis_nas_cargas, 21 figuras de cargas no andaime) e os perfis da vista Modelo (selecao._perfis_3d) eram
postos com add_mesh novos (sólido + arestas por grupo) a cada desenho — a malha já era feita 1× (memo). Agora os
atores também saem 1× por lote para a mesma chave (plotter_lote.atores, como apoios e abraçadeiras): imagens iguais
byte a byte; na vista da tela e fora do lote, add_mesh sempre."""
from pyvista.plotting.plotter import BasePlotter as BP

from interface.janela import plotter_lote as PL
from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401


def _contar(monkeypatch, prefixo):
    n = []
    orig = BP.add_mesh

    def contar(self, *a, **kw):
        if str(kw.get("name") or "").startswith(prefixo):
            n.append(1)
        return orig(self, *a, **kw)
    monkeypatch.setattr(BP, "add_mesh", contar)
    return n


def _figuras(j, pasta, vista, combos, marcar):
    pasta.mkdir(parents=True, exist_ok=True)
    out = []
    with PL.lote(j):
        for k, c in enumerate(combos * 2):
            a = pasta / f"f{k}.png"
            j.imagem_analise(str(a), c, vista, camera="iso", marcar=marcar)
            out.append(a)
        from interface.janela import captura as CA
        CA.terminar()
    return [a.read_bytes() for a in out]


def _caso(j, tmp_path, monkeypatch, vista, prefixo, nome, combos, marcar):
    n = _contar(monkeypatch, prefixo)
    novas = _figuras(j, tmp_path / "novo", vista, combos, marcar)
    feitas = len(n)
    orig = PL.atores
    monkeypatch.setattr(PL, "atores", lambda j_, pl, nm, ch, fazer: fazer() if nm == nome
                        else orig(j_, pl, nm, ch, fazer))          # o de antes: os atores a cada desenho
    n.clear()
    antes = _figuras(j, tmp_path / "antes", vista, combos, marcar)
    assert antes == novas
    assert 0 < feitas < len(n), (feitas, len(n))


def test_perfis_nas_cargas_1x_por_lote(j, tmp_path, monkeypatch):  # noqa: F811
    portico(j, "AISC 360-16")
    pads = list(j.proj.sap.padroes)[:2]
    _caso(j, tmp_path, monkeypatch, "Cargas", "perfil_carga_", "perfis_cargas", pads, {"perfis": True})


def test_perfis_do_modelo_1x_por_lote(j, tmp_path, monkeypatch):  # noqa: F811
    portico(j, "AISC 360-16")
    combos = list(j.combos_rodados())[:1]
    _caso(j, tmp_path, monkeypatch, "Modelo (seções)", "perfil_", "perfis_3d", combos, {"perfis": True})


def test_fora_do_lote_sempre(j, monkeypatch):  # noqa: F811
    portico(j, "AISC 360-16")
    j.ck_perfis.setChecked(True)
    j.cb_vista.setCurrentText("Cargas")
    n = _contar(monkeypatch, "perfil_carga_")
    for _ in range(2):
        off = PL.novo(j, (400, 300))
        j.desenhar(pl=off)
        PL.devolver(j, off)
    assert len(n) >= 2
