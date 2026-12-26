"""Tempo r35: os usuários simulados não deixam pastas usim_* em %TEMP% (antes ~130 por bateria: projeto, arquivos
salvos, cópia do .$2k para o SAP2000) — testes/usuarios/temporarias registra cada uma e limpar() as apaga."""
import os
import time

import pytest

from testes.usuarios import temporarias as T


def test_nova_registra_e_limpar_apaga():
    a, b = T.nova("usim_proj_"), T.nova("usim_arq_")
    (a / "x.txt").write_text("1")
    assert a in T.criadas() and b in T.criadas()
    assert T.limpar(manter=[b]) >= 1
    assert not a.exists() and b.exists()
    T.limpar()
    assert not b.exists() and b not in T.criadas()


def test_prefixo_fora_dos_usuarios_recusado():
    with pytest.raises(ValueError):
        T.nova("outra_coisa_")


def test_antigas_so_usim_e_paradas(tmp_path):
    velha, nova, alheia = tmp_path / "usim_proj_abc", tmp_path / "usim_arq_xyz", tmp_path / "meu_projeto"
    arquivo = tmp_path / "usim_proj_arquivo.txt"
    for p in (velha, nova, alheia):
        p.mkdir()
    arquivo.write_text("nao e pasta")
    t = time.time() - 7200
    for p in (velha, alheia, arquivo):
        os.utime(p, (t, t))
    assert T.antigas(3600, raiz=tmp_path, processos=lambda: []) == [velha]     # nome antigo, sem processo vivo


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtWidgets
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_janela_do_usuario_simulado_nao_deixa_projeto(app, tmp_path):
    from testes.usuarios.executar import nova_janela
    antes = set(T.criadas())
    j = nova_janela()
    proj = [p for p in T.criadas() if p not in antes]
    assert len(proj) == 1 and proj[0].name.startswith("usim_proj_") and proj[0].exists()
    j.modificado = False
    j.close()
    j.deleteLater()
    app.processEvents()
    T.limpar()
    assert not proj[0].exists()
    j2 = nova_janela(pasta_projeto=tmp_path / "saida")          # com --pasta o projeto fica na saída
    assert j2.proj.pasta_trabalho.parent == (tmp_path / "saida").resolve()
    j2.modificado = False
    j2.close()
    j2.deleteLater()
    app.processEvents()
    assert j2.proj.pasta_trabalho.exists() and j2.proj.pasta_trabalho not in T.criadas()
