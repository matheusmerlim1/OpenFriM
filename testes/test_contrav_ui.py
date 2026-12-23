"""Contraventamento (23/dez): o pilar de um contraventamento serve para outro e os tubos aparecem na vista Cargas."""
from __future__ import annotations

from nucleo import esboco as S
from testes.test_andaime_ui import _cliques
from testes.test_chapas import app, j  # noqa: F401


def test_contraventamento_reaproveita_pilar_de_outro(j, monkeypatch):
    """23/dez: "não consigo gerar um contraventamento com os dois tubos da frente porque ele seleciona o conjunto com
    o contraventamento, não o tubo separado" — a linha (pilar) de um contraventamento serve para outro; editar é
    clicando num tubo dele."""
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (0, 0, 4000))
    S.nova_linha(e, (2000, 0, 4000), (2000, 0, 0))
    S.nova_linha(e, (0, 2000, 0), (0, 2000, 4000))
    j.ac_contrav.trigger()
    _cliques(j, monkeypatch, [0, 1])
    j.esb.clique_trelica(0, 0)
    j.esb.clique_trelica(0, 0)
    j.canto._ok()
    j.ac_contrav.trigger()
    _cliques(j, monkeypatch, [0, 2])                       # o pilar 0 já é do 1º contraventamento
    j.esb.clique_trelica(0, 0)
    assert not j.esb._fs.get("editar") and len(j.esb._fs["linhas"]) == 1
    j.esb.clique_trelica(0, 0)
    j.canto._ok()
    assert [t["tipo"] for t in e["trelicas"]] == ["contrav", "contrav"]


def test_tubos_do_contraventamento_aparecem_na_vista_cargas(j, monkeypatch):
    """23/dez: "contraventamento gerado não está mostrando os tubos" — na vista Cargas os perfis em 3D também saem
    (esmaecidos sob as setas); sem Estrutura: perfis, só as linhas, como antes."""
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (0, 0, 4000))
    S.nova_linha(e, (2000, 0, 4000), (2000, 0, 0))
    j.ac_contrav.trigger()
    _cliques(j, monkeypatch, [0, 1])
    j.esb.clique_trelica(0, 0)
    j.esb.clique_trelica(0, 0)
    j.canto._ok()
    j.ck_perfis.setChecked(True)
    j.cb_vista.setCurrentText("Cargas")
    j.desenhar()
    assert any(a.startswith("perfil_carga_") for a in j.vista.actors)
    j.ck_perfis.setChecked(False)
    j.desenhar()
    assert not any(a.startswith("perfil_carga_") for a in j.vista.actors)
