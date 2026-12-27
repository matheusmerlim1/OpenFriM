"""Tempo r43: pastas openfrim-calculo* (Projeto.pasta_calculo) e usim_* não se acumulam em %TEMP%.

Antes só o atexit apagava; processo morto à força deixava a pasta (~1 900 em uma semana). Agora o nome leva o PID,
a pasta some com o Projeto, e as órfãs (dono morto, > 1 dia) são apagadas na abertura da janela."""
import gc
import os
import subprocess
import sys
import time

from nucleo import temporarios_calculo as TC

UM_DIA = 86400.0


def _envelhecer(p, s=2 * UM_DIA):
    t = time.time() - s
    os.utime(p, (t, t))


def _pid_morto():
    r = subprocess.run([sys.executable, "-c", "import os; print(os.getpid())"], capture_output=True, text=True)
    return int(r.stdout)


def test_nome_com_pid_e_some_com_o_dono():
    class Dono:
        pass
    d = Dono()
    p = TC.nova(dono=d)
    assert p.name.startswith(f"openfrim-calculo-{os.getpid()}-") and p.is_dir()
    assert TC.pid_do_nome(p.name) == os.getpid()
    (p / "x.log").write_text("1")
    del d
    gc.collect()
    assert not p.exists()


def test_projeto_apaga_a_pasta_ao_sumir_e_limpar_cria_outra(tmp_path):
    from nucleo.projeto import Projeto
    proj = Projeto.novo(str(tmp_path / "proj"))
    a = proj.pasta_calculo
    assert a.is_dir() and TC.pid_do_nome(a.name) == os.getpid()
    proj.limpar_trabalho()
    assert not a.exists()
    b = proj.pasta_calculo                                  # antes apontava para a apagada
    assert b.is_dir() and b != a
    del proj
    gc.collect()
    assert not b.exists()


def test_pid_do_nome():
    assert TC.pid_do_nome("openfrim-calculo-123-ab_c9") == 123
    assert TC.pid_do_nome("openfrim-calculo-0226s3y6") is None          # nome antigo
    assert TC.pid_do_nome("openfrim-calculo-12ab") is None
    assert TC.pid_do_nome("outra-123-x") is None
    pre = ("usim_proj_", "usim_")
    assert TC.pid_do_nome("usim_proj_77-xx", pre) == 77 and TC.pid_do_nome("usim_88-yy", pre) == 88


def test_inicio_vivo_e_morto():
    assert TC.inicio(os.getpid()) is not None
    assert TC.inicio(_pid_morto()) is None


def test_orfas_so_velhas_de_dono_morto(tmp_path):
    morto = _pid_morto()
    velha_morta = tmp_path / f"openfrim-calculo-{morto}-aa"
    velha_viva = tmp_path / f"openfrim-calculo-{os.getpid()}-bb"
    nova_morta = tmp_path / f"openfrim-calculo-{morto}-cc"
    antiga = tmp_path / "openfrim-calculo-0226s3y6"
    alheia = tmp_path / "meu-projeto-1-x"
    arquivo = tmp_path / f"openfrim-calculo-{morto}-arquivo"
    for p in (velha_morta, velha_viva, nova_morta, antiga, alheia):
        p.mkdir()
    (velha_morta / "C1 - 1a.log").write_text("x")
    arquivo.write_text("não é pasta")
    for p in (velha_morta, velha_viva, antiga, alheia, arquivo):
        _envelhecer(p)
    sem_proc = TC.orfas(tmp_path, processos=lambda: [])
    assert sem_proc == sorted([velha_morta, antiga])
    # nome antigo: um processo Python vivo que começou antes da pasta pode ser o dono → fica
    assert TC.orfas(tmp_path, processos=lambda: [(os.getpid(), "python.exe")], vivo=lambda pid: 0.0) == []
    # o Python vivo mais antigo começou depois da pasta antiga: não é o dono → vai
    assert TC.orfas(tmp_path, processos=lambda: [(1, "python.exe")],
                    vivo=lambda pid: None if pid == morto else time.time()) == sorted([velha_morta, antiga])


def test_limpar_orfas_apaga_e_nunca_levanta(tmp_path, monkeypatch):
    morto = _pid_morto()
    p = tmp_path / f"openfrim-calculo-{morto}-aa"
    p.mkdir()
    (p / "sub").mkdir()
    (p / "sub" / "a.out").write_text("1")
    _envelhecer(p)
    fica = tmp_path / f"openfrim-calculo-{os.getpid()}-zz"
    fica.mkdir()
    _envelhecer(fica)
    assert TC.limpar_orfas(tmp_path) == 1 and not p.exists() and fica.exists()
    assert TC.orfas(tmp_path / "nao-existe") == []
    monkeypatch.setattr(TC, "orfas", lambda *a, **k: 1 / 0)
    assert TC.limpar_orfas(tmp_path) == 0


def test_janela_limpa_no_preaquecimento(monkeypatch):
    from interface import aquecer
    from nucleo.edicao import secoes as SE
    chamadas = []
    monkeypatch.setattr(SE, "precarregar", lambda: None)
    monkeypatch.setattr(TC, "limpar_orfas", lambda: chamadas.append(1))
    ts = aquecer.comecar(None)
    ts[-1].join(5)
    assert chamadas == [1]


def test_usim_nome_com_pid_e_antigas_de_dono_morto(tmp_path):
    from testes.usuarios import temporarias as T
    p = T.nova("usim_proj_")
    try:
        assert p.name.startswith(f"usim_proj_{os.getpid()}-")
    finally:
        T.limpar()
    morto = _pid_morto()
    a, b = tmp_path / f"usim_arq_{morto}-x", tmp_path / f"usim_sap_{os.getpid()}-y"
    a.mkdir(), b.mkdir()
    _envelhecer(a, 7200), _envelhecer(b, 7200)
    assert T.antigas(3600, raiz=tmp_path) == [a]
    assert T.limpar_antigas(3600, raiz=tmp_path) == 1 and not a.exists() and b.exists()


def test_sessao_dos_testes_numa_pasta_so_com_pid():
    from pathlib import Path
    cfg, trab, err = (Path(os.environ[k]) for k in ("OPENFRIM_CONFIG", "OPENFRIM_TRABALHO", "OPENFRIM_ERROS"))
    sessao = cfg.parent
    assert sessao.name.startswith(f"openfrim_teste_{os.getpid()}-")
    assert trab.parent == sessao and err.parent == sessao and trab.is_dir() and err.is_dir()


def test_copia_da_configuracao_com_pid(monkeypatch):
    import pytest
    pytest.importorskip("PySide6")
    from interface import config_janela as CJ
    cfg = CJ.copia_temporaria()
    from pathlib import Path
    assert Path(cfg.fileName()).parent.name.startswith(f"openfrim_config_{os.getpid()}-")


def test_nova_sem_dono_apaga_na_saida(tmp_path):
    codigo = ("import sys; sys.path.insert(0, sys.argv[1]); from nucleo import temporarios_calculo as TC; "
              "p = TC.nova(prefixo='openfrim_config_'); (p / 'a').write_text('1'); print(p)")
    r = subprocess.run([sys.executable, "-P", "-c", codigo, os.getcwd()], capture_output=True, text=True)
    from pathlib import Path
    p = Path(r.stdout.strip())
    assert p.name.startswith("openfrim_config_") and not p.exists()


def test_sessao_do_pytest_nao_deixa_pasta():
    """Uma sessão do pytest com o registro de erros instalado (falhas_graves.log aberto) apaga a pasta dela. Só as
    pastas da sessão filha contam (openfrim_teste_<PID dela>-…): outro pytest rodando ao mesmo tempo cria as dele."""
    import re
    import tempfile
    from pathlib import Path
    raiz = Path(tempfile.gettempdir())
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    codigo = ("import os, pytest, sys; print('PID_FILHA', os.getpid(), flush=True); "
              "rc = pytest.main(['-q', '-p', 'no:cacheprovider', "
              "'testes/test_tempo_temporarios_calculo.py::test_pid_do_nome']); "
              "print('SESSAO_FILHA', os.environ['OPENFRIM_CONFIG'], flush=True); "
              "import nucleo.registro_erros as R; R.instalar(); assert R._graves is not None; sys.exit(rc)")
    r = subprocess.run([sys.executable, "-P", "-c", codigo], capture_output=True, text=True, env=env, cwd=os.getcwd())
    assert r.returncode == 0, r.stdout[-500:] + r.stderr[-500:]
    sessao = Path(re.search(r"SESSAO_FILHA (.+)", r.stdout).group(1).strip()).parent
    pid = int(re.search(r"PID_FILHA (\d+)", r.stdout).group(1))
    assert pid != os.getpid() and sessao.name.startswith(f"openfrim_teste_{pid}-") and sessao.parent == raiz
    assert not sessao.exists() and not list(raiz.glob(f"openfrim_teste_{pid}-*"))
