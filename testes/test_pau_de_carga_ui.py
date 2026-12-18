"""Pau de carga na interface (15/dez): botões Treliça (N tubos), Torre (planta) e Cabo da aba 2 Perfil — clique na
linha do esboço, PropertyManager com tubos/seção/painel/perfis, prévia, ✓ cria (Ctrl+Z desfaz), clicar de novo
edita, ✗ cancela."""
import numpy as np

from nucleo import cabos as CB
from nucleo import esboco as S
from testes.test_chapas import app, j  # noqa: F401


def _linhas(j, monkeypatch, *ks):
    """A vista devolve, clique a clique, as linhas do esboço dadas (índice)."""
    fila = list(ks)
    monkeypatch.setattr(j.esb, "linha_na_tela", lambda x, y, tol_px=10.0: fila.pop(0))


def _retangulo(m, L=2000.0):
    e = S.esboco_do_modelo(m)
    pts = [(0, 0, 0), (L, 0, 0), (L, L, 0), (0, L, 0)]
    for k in range(4):
        S.nova_linha(e, pts[k], pts[(k + 1) % 4])
    return e


def test_trelica_de_3_tubos_previa_criar_editar_desfazer(j, monkeypatch):
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (6000, 0, 0))
    j.ac_trelica.trigger()
    assert j.esb.ferr_solda == "trelica" and j.canto.modo == "soldagem"
    assert j.esb.pfs.campos["p_banzo"].isEditable() and len(j.esb.pfs.campos["p_banzo"].perfis_da_lista()) > 5   # seletor tipo → perfil (18/dez)
    _linhas(j, monkeypatch, 0)
    assert j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("tubos", 3)
    j.esb.pfs.definir("painel", 1000.0)
    j.esb.pfs.definir("p_banzo", "Pipe80STD")
    assert len(j.esb.segmentos_previa()) == 18 + 21 + 36 + 6                   # prévia = o que vai ser criado
    j.desenhar()
    assert "trelica_previa" in j.vista.actors
    j.canto._ok()
    (t,) = e["trelicas"]
    assert t["tubos"] == 3 and len(t["barras"]) == 81 and j.esb.ferr_solda is None
    assert {m.barras[f]["secao"] for f in t["barras"]} == {"Pipe80STD", "Pipe50STD"}
    j.ac_trelica.trigger()                                                    # clicar na linha de novo: edita
    _linhas(j, monkeypatch, 0)
    j.esb.clique_trelica(0, 0)
    assert j.esb._fs["editar"] == "Treliça-1" and j.esb.pfs.valores()["p_banzo"] == "Pipe80STD"
    j.esb.pfs.definir("tubos", 2)
    j.esb.aplicar_solda()
    # 2 tubos: o montante da ponta passa pelo eixo — as pontas fechadas são as duas metades dele (sem duplicar)
    assert len(e["trelicas"]) == 1 and len(j.proj.sap.barras) == 12 + 7 + 12 + 2
    j.desfazer()
    assert len(j.proj.sap.barras) == 81


def test_torre_pelo_retangulo_e_cabo(j, monkeypatch):
    m = j.proj.sap
    e = _retangulo(m)
    S.nova_linha(e, (0, 0, 0), (5000, 0, 0))                                   # linha solta (não fecha)
    j.ac_torre.trigger()
    logs = []
    monkeypatch.setattr(j, "log", logs.append)
    _linhas(j, monkeypatch, 4, 4)
    j.esb.clique_trelica(0, 0)                                                 # linha solta: espera mais linhas
    assert "escolha mais" in logs[-1]
    j.esb.clique_trelica(0, 0)                                                 # de novo: tira
    _linhas(j, monkeypatch, 1)
    j.esb.clique_trelica(0, 0)
    assert "contorno fechado" in logs[-1]
    for k, v in (("altura", 6000.0), ("painel", 2000.0), ("planta", "extremos"), ("apoio", "rotula")):
        j.esb.pfs.definir(k, v)
    j.esb.aplicar_solda()
    (t,) = e["trelicas"]
    assert t["tipo"] == "torre" and len(t["barras"]) == 12 + 16 + 24 + 4 and len(m.restricoes) == 4
    topo = max(m.juntas.values(), key=lambda c: c[2])
    assert topo[2] == np.float64(6000)
    j.ac_cabo.trigger()                                                        # estai: linha nova do topo ao chão
    S.nova_linha(e, (2000, 2000, 6000), (6000, 2000, 0))
    _linhas(j, monkeypatch, len(e["linhas"]) - 1)
    j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("diametro", 16.0)
    j.esb.aplicar_solda()
    (f,) = CB.cabos(m)
    assert m.barras[f]["secao"] == "CABO-D16" and m.barras[f]["rel_i"] == ("M2I", "M3I")
    j.ac_cabo.trigger()                                                        # ✗ não cria nada
    j.esb.fechar_solda()
    assert len(CB.cabos(m)) == 1
