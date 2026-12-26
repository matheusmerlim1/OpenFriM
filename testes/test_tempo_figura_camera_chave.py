"""Rodada 42 de tempo — sobras da linha da tela por figura do relatório (andaime: 207 desenhos, 687 capturas):
- cache_disco.chave_codigo sem o Path.resolve() a cada consulta (era antes de olhar o que já foi calculado);
- cache_figuras._chaves: o estado da tela entra 1× num hash base e cada ângulo só junta os parâmetros dele (as
  chaves mudam de valor — o cache em disco já muda a cada versão pela chave do código —, continuam distintas por
  ângulo e iguais entre chave() e chaves());
- desenho da figura sem pôr no plotter a câmera da tela (imagem_analise põe a de cada ângulo logo depois).
As figuras saem iguais (pixels) às desenhadas com a câmera da tela posta antes."""
from pathlib import Path

from interface.janela import cache_figuras as CF
from nucleo import cache_disco as CD
from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401


def test_chave_codigo_sem_resolve(monkeypatch):
    primeira = CD.chave_codigo("nucleo")
    chamadas = []
    real = Path.resolve
    monkeypatch.setattr(Path, "resolve", lambda self, *a, **k: chamadas.append(1) or real(self, *a, **k))
    assert CD.chave_codigo("nucleo") == primeira
    assert not chamadas


def test_chave_codigo_com_raiz_continua_separada(tmp_path):
    (tmp_path / "nucleo").mkdir()
    (tmp_path / "nucleo" / "a.py").write_text("x = 1\n")
    outra = CD.chave_codigo("nucleo", raiz=tmp_path)
    assert outra != CD.chave_codigo("nucleo")
    CD._codigo.pop((tmp_path, ("nucleo",)), None)


def test_chaves_distintas_e_iguais_a_chave(j, tmp_path):  # noqa: F811
    portico(j, "AISC 360-16")
    prm = {"tamanho": (640, 400), "limpa": True, "escala_def": 0.0}
    CD.ativar(j.proj, tmp_path / "cache")
    try:
        cams = ["xy", "xz", "iso", "perspectiva"]
        chs = CF.chaves(j, "C1", "Esforço M3", prm, cams)
        assert len(set(chs)) == 4 and None not in chs
        assert chs == [CF.chave(j, "C1", "Esforço M3", {**prm, "camera": c}) for c in cams]
        j.ck_valores.setChecked(not j.ck_valores.isChecked())          # a tela mudou: outras chaves
        assert not set(CF.chaves(j, "C1", "Esforço M3", prm, cams)) & set(chs)
    finally:
        CD.desativar(j.proj)


def test_figura_igual_sem_a_camera_da_tela(j, tmp_path, monkeypatch):  # noqa: F811
    portico(j, "AISC 360-16")
    j.vista.camera.Azimuth(33)                     # câmera da tela bem diferente da dos ângulos
    j.vista.camera.Elevation(21)
    cams = ("xy", "iso", "perspectiva")
    import interface.janela.desenho as D
    orig, postas = D.DesenhoMixin._desenhar_vista, []

    def espiar(self, resetar, pl):
        postas.append(getattr(self, "_camera_depois", False))
        return orig(self, resetar, pl)
    monkeypatch.setattr(D.DesenhoMixin, "_desenhar_vista", espiar)
    novas = [(tmp_path / f"n_{c}.png", c) for c in cams]
    j.imagem_analise(None, "C1", "Esforço M3", tamanho=(640, 400), angulos=novas)
    assert postas and all(postas) and not j._camera_depois

    def como_antes(self, resetar, pl):             # referência: a câmera da tela posta no plotter (antes da r42)
        self._camera_depois = False
        return orig(self, resetar, pl)
    monkeypatch.setattr(D.DesenhoMixin, "_desenhar_vista", como_antes)
    ref = [(tmp_path / f"r_{c}.png", c) for c in cams]
    j.imagem_analise(None, "C1", "Esforço M3", tamanho=(640, 400), angulos=ref)
    for (a, _), (b, _) in zip(novas, ref):
        assert a.read_bytes() == b.read_bytes(), a.name
