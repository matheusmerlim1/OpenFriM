"""Abertura do exe pela rede (18/dez: 611 s na 1ª vez do dia em P:\\, 25 s na 2ª, ~5 s local).

- nucleo/copia_local: o exe da rede roda de uma cópia em %LOCALAPPDATA%, refeita só quando a versão muda; falha de
  cópia → roda direto (como antes);
- a janela principal não carrega na abertura o que só um comando usa (SciPy, python-docx, python-pptx, openpyxl,
  `import vtk` = os ~150 módulos do VTK) — cada um custava dezenas de MB de DLL lidos pela rede.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from nucleo import copia_local as C

RAIZ = Path(__file__).resolve().parents[1]


def _programa(pasta: Path, commit="abc123def4567890", exe=b"exe-1") -> Path:
    (pasta / "_internal" / "sub").mkdir(parents=True)
    (pasta / "_internal" / "sub" / "x.pyd").write_bytes(b"pyd")
    (pasta / "OpenFriM.exe").write_bytes(exe)
    (pasta / "versao.json").write_text(json.dumps({"commit": commit, "data": "2026-12-18"}), encoding="utf-8")
    (pasta / "OpenFriM-Instalador.exe").write_bytes(b"inst")
    return pasta / "OpenFriM.exe"


class _Abrir:
    def __init__(self, codigo=0):
        self.chamadas, self.codigo = [], codigo

    def __call__(self, cmd, env=None, cwd=None):
        self.chamadas.append((cmd, env))
        return self

    def wait(self):
        return self.codigo


@pytest.fixture()
def rede(tmp_path, monkeypatch):
    monkeypatch.delenv(C.ORIGEM, raising=False)
    monkeypatch.setenv(C.VARIAVEL, "1")                  # pasta temporária "é" a rede
    monkeypatch.setenv("OPENFRIM_AVISO_COPIA", "0")      # sem a janela de aviso na tela durante a suíte
    return _programa(tmp_path / "rede"), tmp_path / "local"


def test_versao_nova_copia_e_abre_a_copia_local(rede):
    exe, base = rede
    ab = _Abrir()
    assert C.lancar([str(exe), "m.$2k"], exe=str(exe), frozen=True, base=base, abrir=ab) == 0
    dest = base / "abc123def456"
    assert (dest / "_internal" / "sub" / "x.pyd").read_bytes() == b"pyd" and (dest / C.MARCA).exists()
    assert not (dest / "OpenFriM-Instalador.exe").exists()          # só os itens do programa
    cmd, env = ab.chamadas[0]
    assert cmd == [str(dest / "OpenFriM.exe"), "m.$2k"] and env[C.ORIGEM] == str(exe)
    assert [p.name for p in base.iterdir()] == ["abc123def456"]      # sem pasta temporária sobrando


def test_mesma_versao_nao_copia_de_novo(rede, monkeypatch):
    exe, base = rede
    C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=_Abrir())

    def proibido(*a, **k):
        raise AssertionError("copiou de novo")
    monkeypatch.setattr(C, "copiar", proibido)
    ab = _Abrir()
    assert C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=ab) == 0 and ab.chamadas


def test_exe_regerado_do_mesmo_commit_copia_de_novo(rede):
    exe, base = rede
    C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=_Abrir())
    exe.write_bytes(b"exe-2-maior")
    C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=_Abrir())
    assert (base / "abc123def456" / "OpenFriM.exe").read_bytes() == b"exe-2-maior"


def test_versao_nova_apaga_a_antiga_que_nao_esta_aberta(rede, tmp_path):
    exe, base = rede
    C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=_Abrir())
    (exe.parent / "versao.json").write_text(json.dumps({"commit": "fff000111222333"}), encoding="utf-8")
    ab = _Abrir()
    C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=ab)
    assert [p.name for p in base.iterdir()] == ["fff000111222"]
    assert ab.chamadas[0][0][0] == str(base / "fff000111222" / "OpenFriM.exe")


def test_versao_antiga_aberta_nao_e_apagada(rede):
    exe, base = rede
    C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=_Abrir())
    velho = base / "abc123def456" / "OpenFriM.exe"
    with open(velho, "rb"):                                # Windows: arquivo aberto não deixa renomear
        (exe.parent / "versao.json").write_text(json.dumps({"commit": "fff000111222333"}), encoding="utf-8")
        C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=_Abrir())
        if sys.platform == "win32":
            assert (base / "abc123def456" / "_internal" / "sub" / "x.pyd").exists()


def test_duas_aberturas_ao_mesmo_tempo_nao_apagam_a_copia_pronta(rede):
    """A 2ª instância termina a cópia depois da 1ª: fica a que já estava pronta (a 1ª pode estar abrindo dela)."""
    exe, base = rede
    C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=_Abrir())
    dest = base / "abc123def456"
    marca = (dest / C.MARCA).read_text(encoding="utf-8")
    (dest / C.MARCA).write_text("primeira", encoding="utf-8")
    versao = (exe.parent / "versao.json").read_bytes()
    C.copiar(exe.parent, dest, lambda d: C.pronta(d, versao, exe.parent))
    assert (dest / C.MARCA).read_text(encoding="utf-8") == "primeira" != marca
    assert [p.name for p in base.iterdir()] == ["abc123def456"]


def test_falha_de_copia_roda_direto_da_rede(rede, monkeypatch):
    exe, base = rede

    def falha(*a, **k):
        raise OSError("disco cheio")
    monkeypatch.setattr(C.shutil, "copytree", falha)
    ab = _Abrir()
    assert C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=ab) is None and not ab.chamadas
    assert "disco cheio" in (base / "erro.txt").read_text(encoding="utf-8")
    assert [p.name for p in base.iterdir()] == ["erro.txt"]          # nem meia cópia nem temporária


def test_falha_ao_abrir_a_copia_roda_direto(rede):
    exe, base = rede

    def nao_abre(*a, **k):
        raise OSError("bloqueado pelo antivírus")
    assert C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=nao_abre) is None


def test_print_espera_e_devolve_o_codigo(rede):
    exe, base = rede
    assert C.lancar([str(exe), "m.$2k", "--print", "o.png"], exe=str(exe), frozen=True, base=base,
                    abrir=_Abrir(3)) == 3


def test_nao_copia_fora_do_exe_nem_na_copia_nem_desligado(rede, monkeypatch):
    exe, base = rede
    ab = _Abrir()
    assert C.lancar([str(exe)], exe=str(exe), frozen=False, base=base, abrir=ab) is None      # python do clone
    monkeypatch.setenv(C.ORIGEM, str(exe))                                                       # já é a cópia
    assert C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=ab) is None
    monkeypatch.delenv(C.ORIGEM)
    monkeypatch.setenv(C.VARIAVEL, "0")                                                          # desligado
    assert C.lancar([str(exe)], exe=str(exe), frozen=True, base=base, abrir=ab) is None
    assert not ab.chamadas and not base.exists()


def test_disco_local_nao_copia(tmp_path, monkeypatch):
    monkeypatch.delenv(C.VARIAVEL, raising=False)
    monkeypatch.delenv(C.ORIGEM, raising=False)
    assert not C.na_rede(tmp_path)
    assert C.na_rede(r"\\servidor\pasta\OpenFriM")
    assert not C.deve_copiar(str(tmp_path / "OpenFriM.exe"), frozen=True)


def test_associacao_aponta_para_o_exe_da_rede(monkeypatch):
    monkeypatch.setenv(C.ORIGEM, r"P:\Matheus\OpenFriM\OpenFriM.exe")
    assert C.executavel_origem() == r"P:\Matheus\OpenFriM\OpenFriM.exe"
    monkeypatch.delenv(C.ORIGEM)
    assert C.executavel_origem() == sys.executable
    txt = (RAIZ / "interface" / "associacao.py").read_text(encoding="utf-8")
    assert "registrar(executavel_origem())" in txt


def test_ponto_de_entrada_lanca_antes_de_carregar_a_interface():
    txt = (RAIZ / "opensees_interface.py").read_text(encoding="utf-8")
    assert 0 < txt.index("copia_local.lancar") < txt.index("from interface.app import main")
    assert "import interface" not in txt.split("copia_local.lancar")[0]


def test_copia_local_so_usa_biblioteca_padrao():
    """Roda antes de tudo, ainda lendo da rede: nada de numpy/Qt aqui."""
    cod = ("import sys; sys.path.insert(0, %r); import nucleo.copia_local; "
           "print(sorted(m for m in ('numpy', 'PySide6', 'vtkmodules', 'interface') if m in sys.modules))" % str(RAIZ))
    out = subprocess.run([sys.executable, "-P", "-c", cod], capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "[]", out.stderr


def test_janela_principal_nao_carrega_modulos_pesados_na_abertura():
    pesados = ("scipy", "docx", "pptx", "openpyxl", "vtkmodules.all", "nucleo.memoria", "nucleo.memoria_mc")
    cod = ("import sys; sys.path.insert(0, %r); import interface.app; "
           "print([m for m in %r if m in sys.modules])" % (str(RAIZ), pesados))
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    out = subprocess.run([sys.executable, "-P", "-c", cod], capture_output=True, text=True, timeout=120, env=env)
    assert out.stdout.strip().splitlines()[-1] == "[]", out.stdout + out.stderr


def test_sem_import_vtk_inteiro_no_programa():
    """`import vtk` carrega todos os módulos do VTK (~150 DLL): usar vtkmodules.<módulo>."""
    for pasta in ("interface", "nucleo"):
        for arq in (RAIZ / pasta).rglob("*.py"):
            for linha in arq.read_text(encoding="utf-8").splitlines():
                s = linha.strip()
                assert s not in ("import vtk",) and not s.startswith(("import vtk ", "from vtk import",
                                                                      "import vtkmodules.all", "from vtkmodules.all")), \
                    f"{arq.name}: {s}"


@pytest.mark.parametrize("n", [0, 1, 2, 50, 700])
def test_proximidade_igual_a_ckdtree(n):
    from scipy.spatial import cKDTree
    from nucleo.proximidade import pares_proximos, perto_de
    rng = np.random.default_rng(n)
    P = np.round(rng.uniform(0, 20, (n, 3)), 1)              # muitos pontos coincidentes ou a 0,1–0,5 mm
    if n:
        P[-1] = P[0] + [0.5, 0, 0]                            # exatamente na tolerância (<=)
    assert pares_proximos(P, 0.5) == (sorted(cKDTree(P).query_pairs(0.5)) if n > 1 else [])
    X = np.round(rng.uniform(0, 20, (30, 3)), 1)
    esperado = cKDTree(P).query(X)[0] <= 0.5 if n else np.zeros(30, bool)
    assert (perto_de(P, X, 0.5) == esperado).all()
