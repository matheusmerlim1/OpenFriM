"""Tempo r44: motor_code_aster.procurar perguntava ao PATH (shutil.which de 3 nomes, ~11 ms) a cada janela nova; a
resposta agora fica guardada por (PATH, PATHEXT, pasta atual) — PATH novo ou run_aster que sumiu: procura de novo."""
from pathlib import Path

from nucleo import motor_code_aster as CA


def test_which_guardado_por_path(monkeypatch, tmp_path):
    chamadas = []
    exe = tmp_path / "run_aster.bat"
    exe.write_text("")
    monkeypatch.setattr(CA, "_WHICH", {})
    monkeypatch.setattr(CA, "EXE", None)
    monkeypatch.setattr(CA.shutil, "which",
                        lambda n: chamadas.append(n) or (str(exe) if n == "run_aster.bat" else None))
    monkeypatch.setenv("PATH", str(tmp_path))
    assert CA.procurar() == exe and chamadas == ["run_aster", "run_aster.bat"]
    assert CA.procurar() == exe and len(chamadas) == 2       # guardado
    exe.unlink()                                              # sumiu: procura de novo
    monkeypatch.setattr(CA, "_PADROES", ())
    monkeypatch.setattr(CA.shutil, "which", lambda n: chamadas.append(n) and None)
    assert CA.procurar() is None and len(chamadas) == 5
    assert CA.procurar() is None and len(chamadas) == 5       # "não achou" também fica guardado
    monkeypatch.setenv("PATH", str(tmp_path) + ";" + str(tmp_path / "outra"))
    assert CA.procurar() is None and len(chamadas) == 8       # PATH novo: procura de novo


def test_exe_definido_primeiro(monkeypatch, tmp_path):
    exe = tmp_path / "meu.bat"
    exe.write_text("")
    monkeypatch.setattr(CA, "EXE", exe)
    assert CA.procurar() == Path(exe)
