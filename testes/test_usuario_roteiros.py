"""Usuários simulados — versões rápidas dos roteiros (testes/usuarios/): o usuário dirige a janela real do esboço
até os apoios (galpão) ou até o andaime criado, e o teste falha se o fluxo quebrar: comando sem caminho, campo que não
se acha, resultado errado no modelo, salto novo contra a ordem de leitura, ação lenta demais (limite folgado).

O roteiro COMPLETO (análise, norma, relatório) com todos os perfis é pesado: USIM_COMPLETO=1 para rodar aqui, ou
    python -P -m testes.usuarios.executar todos todos --pasta <dir> [--prints]"""
import os

import pytest


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtWidgets
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


LIMITE_MS = 3000                     # folgado: a meta de Doherty (400 ms) é medida no relatório, não aqui
QUEBRAS = ("beco_sem_saida", "comando_sem_caminho", "roteiro_quebrou", "resultado_errado", "campo_escondido",
           "dialogo_nao_abriu")


def _rodar(app, roteiro, perfil, etapas):
    from testes.usuarios import roteiro_andaime, roteiro_galpao
    from testes.usuarios.executar import nova_janela
    from testes.usuarios.motor import Usuario
    from testes.usuarios.perfis import PERFIS
    mod = {"galpao": roteiro_galpao, "andaime": roteiro_andaime}[roteiro]
    j = nova_janela()
    u = Usuario(j, PERFIS[perfil], roteiro)
    try:
        for e in etapas:
            for fn in mod.ETAPAS[e]:
                fn(u)
    finally:
        j.modificado = False
        j.close()
    return u


def _sem_quebra(u):
    ruins = [a for a in u.achados if a["tipo"] in QUEBRAS]
    assert not ruins, ruins
    lentos = [(p["alvo"], p["t_ms"]) for p in u.passos if p["t_ms"] > LIMITE_MS and p["acao"] != "espera"]
    assert not lentos, lentos


def test_galpao_iniciante_do_esboco_aos_apoios(app):
    u = _rodar(app, "galpao", "iniciante", ("geometria", "secoes", "apoios"))
    _sem_quebra(u)
    m = u.j.proj.sap
    assert len(m.barras) > 10 and len(m.restricoes) == 2
    r = u.resumo()
    assert r["ordem"]["saltos_cima_esq"] <= 4, r["ordem"]["saltos"]     # base medida em 25/dez (subir = piorou)


def test_andaime_projetista_esboco_e_andaime(app):
    u = _rodar(app, "andaime", "andaime", ("geometria", "secoes"))
    _sem_quebra(u)
    assert len(u.j.proj.sap.restricoes) >= 4


@pytest.mark.skipif(os.environ.get("USIM_COMPLETO") != "1", reason="roteiro completo é pesado (USIM_COMPLETO=1)")
@pytest.mark.parametrize("roteiro", ["galpao", "andaime"])
def test_roteiro_completo(app, roteiro):
    from testes.usuarios import roteiro_andaime, roteiro_galpao
    mod = {"galpao": roteiro_galpao, "andaime": roteiro_andaime}[roteiro]
    u = _rodar(app, roteiro, "iniciante", [e for e in mod.ETAPAS])
    _sem_quebra(u)


@pytest.mark.xfail(reason="25/dez: 'Novo padrão' não seleciona o padrão criado (Tipo vai para o DEAD); a distribuída "
                          "digitada 2,5 sai 1,0 kN/m (KeyError cc_tipo None ao editar o valor); clique no banzo da "
                          "treliça centrada cai nas diagonais", strict=False)
def test_galpao_cargas_ficam_como_digitadas(app):
    u = _rodar(app, "galpao", "iniciante", ("geometria", "secoes", "apoios", "cargas"))
    ruins = [a["texto"] for a in u.achados if a["tipo"] in ("resultado_errado", "excecao_programa")]
    assert not ruins, ruins
