"""Recarregar (Ctrl+B) mantém a câmera (22/dez): aplicar o painel e o modelo mudar de tamanho (ex. altura da treliça
300 → 400 mm) não reenquadra a vista — a câmera fica como o usuário deixou."""
import numpy as np

from nucleo import esboco as S
from testes.test_chapas import app, j  # noqa: F401
from testes.test_trelica_perfis_ui import CASO_B, _abrir

CAM = [(5000.0, -8000.0, 3000.0), (1500.0, 0.0, 0.0), (0.0, 0.0, 1.0)]


def _cam(j):
    return np.round(np.array([list(v) for v in j.vista.camera_position], float), 3)


def test_trelica_recarregar_nao_mexe_na_camera(j, monkeypatch):  # noqa: F811
    esb = _abrir(j, monkeypatch, **CASO_B)
    j.desenhar()
    assert esb.recarregar()
    j.vista.camera_position = CAM
    esb.pfs.definir("h0", 400.0)                                   # a treliça cresce: a extensão do modelo muda
    assert esb.recarregar()
    assert np.allclose(_cam(j), CAM)


def test_membro_recarregar_nao_mexe_na_camera(j):  # noqa: F811
    e = S.esboco_do_modelo(j.proj.sap)
    S.nova_linha(e, (0, 0, 0), (3000, 0, 0))
    j.desenhar()
    j.esb.abrir_membro(modo="coord")
    j.vista.camera_position = CAM
    for w, v in zip(j.esb.pmb.e_p2, ("0", "0", "6000")):          # barra nova: o modelo fica mais alto
        w.setText(v)
    assert j.esb.recarregar()
    assert np.allclose(_cam(j), CAM)
