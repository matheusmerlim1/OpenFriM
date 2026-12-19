"""Pasta do projeto do usuário sem pastas novas — regressão de 17/dez: rodar a análise pela interface criava
"<projeto> - opensees" ao lado do arquivo (pasta de projeto de cliente). Os temporários da análise já iam para a
pasta temporária (test_pasta_calculo); figuras e o Print da janela também criavam a pasta. Agora a pasta de trabalho
padrão é local (nucleo.pasta_trabalho); ao lado só se ela já existir ou se o usuário escolher."""
from __future__ import annotations

import pytest

from nucleo import pasta_trabalho as PT
from nucleo.projeto import Projeto, opensees_disponivel
from testes.test_projeto import S2K
from testes.test_simulacoes import app  # noqa: F401


def _conteudo(pasta):
    return sorted(str(p.relative_to(pasta)) for p in pasta.rglob("*"))


@pytest.fixture
def janela(app, tmp_path):  # noqa: F811
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._em_segundo_plano = lambda f, fim, *a, **kw: fim(f(*a, **kw))          # sem thread no teste
    j.vista.ren_win.SetSize(800, 500)
    yield j
    j.cfg.setValue("trabalho/ao_lado", "0")                      # o .ini dos testes é um só na sessão
    PT.AO_LADO = False
    j.modificado = False
    j.close()


def _rodar(j, motor):
    def escolher(d):
        d.marcar(["C1"])
        d.cb_motor.setCurrentIndex(d.cb_motor.findData(motor))
        d._ok()
        return True
    assert j.rodar(escolher) == ["C1"]
    assert ("C1", "1a") in j.proj.rodadas


@pytest.mark.parametrize("motor", ["interno", "opensees"])
def test_rodar_pela_interface_nao_cria_pasta_ao_lado(janela, tmp_path, motor):
    if motor == "opensees" and not opensees_disponivel():
        pytest.skip("OpenSees.exe não instalado")
    cli = tmp_path / "cliente"
    cli.mkdir()
    (cli / "portico.$2k").write_text(S2K, encoding="utf-8")
    antes = _conteudo(cli)
    janela.abrir(str(cli / "portico.$2k"))
    _rodar(janela, motor)
    janela.mostrar_resultado("Deformada")
    janela.print_janela(str(tmp_path / "janela.png"))           # o temporário da vista não vai para a pasta
    janela.salvar_figura()                                       # figura sem caminho: pasta de trabalho local
    assert _conteudo(cli) == antes
    assert janela.proj.pasta_trabalho.parent == PT.raiz_local()
    _rodar(janela, motor)                                        # rodadas reaproveitadas na mesma sessão
    assert _conteudo(cli) == antes


def test_pasta_ao_lado_que_ja_existe_continua_valendo(tmp_path):
    arq = tmp_path / "antigo.$2k"
    arq.write_text(S2K, encoding="utf-8")
    assert Projeto.abrir(arq).pasta_trabalho.parent == PT.raiz_local()
    (tmp_path / "antigo - opensees").mkdir()                      # projeto de antes: a pasta já está lá
    assert Projeto.abrir(arq).pasta_trabalho == tmp_path / "antigo - opensees"


def test_opcao_ao_lado(janela, tmp_path):
    arq = tmp_path / "p.$2k"
    arq.write_text(S2K, encoding="utf-8")
    janela.abrir(str(arq))
    assert not janela.trabalho_ao_lado()
    janela.definir_trabalho_ao_lado(True)
    assert janela.cfg.value("trabalho/ao_lado") == "1"
    proj = janela.proj.arquivo                                  # o .$2k do SAP2000 vira "p - OpenFriM.$2k"
    assert janela.proj.pasta_trabalho == tmp_path / f"{proj.stem} - opensees"
    assert Projeto.abrir(arq).pasta_trabalho == tmp_path / "p - opensees"
    assert "Pasta de trabalho ao lado do arquivo (figuras, relatórios)" in [
        a.text() for a in janela._montar_menu_config().actions()]
    janela.definir_trabalho_ao_lado(False)
    assert janela.proj.pasta_trabalho.parent == PT.raiz_local()


def test_mesmo_arquivo_mesma_pasta_local(tmp_path):
    a, b = tmp_path / "x" / "m.$2k", tmp_path / "y" / "m.$2k"
    assert PT.local(a) == PT.local(a) and PT.local(a) != PT.local(b)
    assert PT.local(a).name.startswith("m - ")
