"""Atualização pelo GitHub: sem rede nos testes (urlopen falso) e com um repositório git temporário."""
import io
import json
import subprocess
import urllib.error

import pytest

from nucleo import atualizacao as A


def _commit(sha, msg, data="2026-12-09T10:00:00Z", autor="Matheus"):
    return {"sha": sha, "commit": {"message": msg, "author": {"name": autor, "date": data}}}


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _abrir(rotas):
    def abrir(req, timeout=None):
        url = req.full_url
        for k, v in rotas.items():
            if url.endswith(k):
                if isinstance(v, Exception):
                    raise v
                return _Resp(json.dumps(v).encode())
        raise AssertionError(f"URL inesperada: {url}")
    return abrir


def test_sem_novidade_quando_local_igual_ao_main():
    r = A.procurar("abc", abrir=_abrir({"/commits/main": {"sha": "abc"}}))
    assert not r.ha_nova and r.erro is None


def test_lista_as_alteracoes_da_mais_nova_para_a_mais_velha_sem_co_authored():
    cmp = {"status": "ahead", "commits": [_commit("111aaaa", "Primeira\n\nDetalhe 1\n\nCo-Authored-By: X <x@y>"),
                                          _commit("222bbbb", "Segunda", "2026-12-10T08:00:00Z")]}
    r = A.procurar("000", abrir=_abrir({"/commits/main": {"sha": "222bbbb"}, "/compare/000...main": cmp}))
    assert r.ha_nova and [a.titulo for a in r.alteracoes] == ["Segunda", "Primeira"]
    log = A.texto_log(r.alteracoes)
    assert log.startswith("2026-12-10  222bbbb  Segunda") and "    Detalhe 1" in log and "Co-Authored" not in log


def test_local_a_frente_do_github_nao_avisa():
    r = A.procurar("999", abrir=_abrir({"/commits/main": {"sha": "222"},
                                        "/compare/999...main": {"status": "behind", "commits": []}}))
    assert not r.ha_nova


def test_commit_local_desconhecido_no_github_mostra_os_ultimos():
    err = urllib.error.HTTPError("u", 404, "Not Found", {}, None)
    r = A.procurar("local", abrir=_abrir({"/commits/main": {"sha": "222"}, "/compare/local...main": err,
                                          "/commits?sha=main&per_page=30": [_commit("222", "Última")]}))
    assert r.ha_nova and r.alteracoes[0].titulo == "Última"


def test_executavel_de_commit_nao_enviado_e_mais_novo_que_o_release_nao_avisa():
    """Erro de 16/dez: exe gerado de um commit ainda não enviado (404 no compare) listava os 30 últimos commits do
    release v0.4.4 como versão nova. Commit local mais novo que o release → sem aviso; mais velho → avisa."""
    err = urllib.error.HTTPError("u", 404, "Not Found", {}, None)
    rel = {"sha": "r44", "commit": {"committer": {"date": "2026-12-16T10:03:00Z"}}}
    rotas = {"/releases/latest": {"tag_name": "v0.4.4"}, "/commits/v0.4.4": rel, "/compare/loc...v0.4.4": err,
             "/commits?sha=v0.4.4&per_page=30": [_commit("r44", "v0.4.4")]}
    assert not A.procurar("loc", abrir=_abrir(rotas), release=True, data="2026-12-16T12:40:00-03:00").ha_nova
    assert not A.procurar("loc", abrir=_abrir(rotas), release=True, data="2026-12-16").ha_nova   # versao.json antigo
    assert A.procurar("loc", abrir=_abrir(rotas), release=True, data="2026-12-15T09:00:00Z").ha_nova


def test_data_local_do_executavel(tmp_path):
    (tmp_path / "versao.json").write_text(json.dumps({"commit": "x", "data": "2026-12-16T12:40:00-03:00"}))
    assert A.data_local(tmp_path) == "2026-12-16T12:40:00-03:00"


def test_sem_rede_nao_levanta_excecao():
    r = A.procurar("abc", abrir=_abrir({"/commits/main": urllib.error.URLError("offline")}))
    assert not r.ha_nova and "GitHub" in r.erro


def _git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


@pytest.fixture()
def clones(tmp_path):
    try:
        subprocess.run(["git", "--version"], capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git não instalado")
    orig = tmp_path / "orig"
    orig.mkdir()
    _git(orig, "init", "-q", "-b", "main")
    _git(orig, "config", "user.email", "t@t")
    _git(orig, "config", "user.name", "t")
    (orig / "a.txt").write_text("1")
    _git(orig, "add", ".")
    _git(orig, "commit", "-q", "-m", "um")
    _git(tmp_path, "clone", "-q", str(orig), "clone")
    return orig, tmp_path / "clone"


def test_versao_local_do_clone_e_do_executavel(clones, tmp_path):
    orig, clone = clones
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=orig, capture_output=True, text=True).stdout.strip()
    assert A.versao_local(clone) == sha
    exe = tmp_path / "exe"
    exe.mkdir()
    A.gravar_versao(exe, "feedbeef")
    assert A.versao_local(exe) == "feedbeef" and not A.eh_clone(exe)


def test_aplicar_faz_pull_no_clone_e_recusa_no_executavel(clones, tmp_path):
    orig, clone = clones
    (orig / "a.txt").write_text("2")
    _git(orig, "commit", "-q", "-am", "dois")
    ok, _ = A.aplicar(clone)
    assert ok and (clone / "a.txt").read_text() == "2"
    ok, msg = A.aplicar(tmp_path)
    assert not ok and "releases" in msg


def test_executavel_compara_com_o_ultimo_release_e_nao_com_o_main():
    cmp = {"status": "ahead", "commits": [_commit("r2", "Novidade")]}
    rotas = {"/releases/latest": {"tag_name": "v1.1.0"}, "/commits/v1.1.0": {"sha": "r2"}, "/compare/r1...v1.1.0": cmp}
    r = A.procurar("r1", abrir=_abrir(rotas), release=True)
    assert r.ha_nova and r.alteracoes[0].titulo == "Novidade"
    assert not A.procurar("r2", abrir=_abrir(rotas), release=True).ha_nova


def test_instalado_pelo_instalador(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    destino = tmp_path / "Programs" / "OpenFriM"
    destino.mkdir(parents=True)
    assert not A.instalado_pelo_instalador(destino)
    A.instalador().parent.mkdir()
    A.instalador().write_bytes(b"")
    assert A.instalado_pelo_instalador(destino) and not A.instalado_pelo_instalador(tmp_path)


def test_pasta_escolhida_na_instalacao_e_instalador_renovado(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    destino = tmp_path / "Ação" / "OpenFriM"
    destino.mkdir(parents=True)
    A.instalador().parent.mkdir(parents=True)
    A.instalador().write_bytes(b"antigo")
    (A.instalador().parent / "pasta.txt").write_text(str(destino), encoding="utf-8")
    assert A.instalado_pelo_instalador(destino)
    assert not A.renovar_instalador(destino)                      # pacote sem o instalador
    (destino / "OpenFriM-Instalador.exe").write_bytes(b"novo")
    assert A.renovar_instalador(destino) and A.instalador().read_bytes() == b"novo"
    assert not A.renovar_instalador(destino) and not A.renovar_instalador(tmp_path)
