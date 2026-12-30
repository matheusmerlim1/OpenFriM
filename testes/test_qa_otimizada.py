"""Regressões de QA da Análise otimizada (22/dez)."""
import pytest

from nucleo import idioma as I


@pytest.fixture()
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_secao_de_concreto_nao_finge_que_varia(app):
    """Bug: seções de concreto (sem família no catálogo) apareciam com caixa e barra de faixa ativas, mas sempre
    rodavam só o valor atual (1 valor) — controle morto e enganoso. Agora a caixa fica desligada e diz por quê."""
    from interface.otimizada_faixa import LinhaVariavel
    var = {"chave": "secao:P30X50", "tipo": "perfil", "rotulo": "Seção P30X50 (4 barras)", "grupo": "Seções",
           "atual": "P30X50", "unidade": "", "alvo": ("secao", "P30X50"), "barras": [1]}
    ln = LinhaVariavel(var)
    assert not ln.ck.isEnabled() and "concreto" in ln.ck.toolTip() and "sem perfis vizinhos" in ln.lb.text()
    aco = dict(var, chave="secao:W", atual="W310X38.7")
    assert LinhaVariavel(aco).ck.isEnabled()


@pytest.mark.parametrize("cod", ["en", "es"])
def test_fica_traduzido(cod):
    tr = I._ler(cod)
    assert not tr.t("fica 500 mm").startswith("fica ") and "fica" not in tr.t("fica P30X50 (sem perfis vizinhos)")


def test_salvar_como_cada_formato_tem_dica_traduzida(app):
    """Bug: as caixas do Salvar como (Word, SMath, PowerPoint, Excel, SAP2000, andaime) não tinham dica nem balão."""
    from interface.janela.salvar_como import FORMATOS, DialogoSalvarComo
    d = DialogoSalvarComo(None, ["word"])
    for k in FORMATOS:
        dica = d.ck[k].toolTip()
        assert dica, k
        for cod in ("en", "es"):
            assert I._ler(cod).t(dica) != dica, (cod, k)
    d.close()


def test_relatorio_e_excel_sem_analise_dao_um_aviso_so(app, tmp_path, monkeypatch):
    """Bug: Relatório (últimos formatos = Word + Excel) sem ter rodado mostrava 'Rode a análise primeiro' duas
    vezes seguidas (uma do relatório, outra do Excel)."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("pyvistaqt")
    from interface.app import Janela
    from interface.janela import relatorio as R
    from interface.janela import salvar_como as S
    from nucleo.projeto import Projeto
    avisos = []
    for mod in (R, S):
        monkeypatch.setattr(mod.QMessageBox, "information", lambda *a: avisos.append(a[-1]))
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(Projeto.novo(tmp_path))
        out = S.salvar(j, ["word", "excel"])
        assert len(avisos) == 1 and "Rode a análise" in avisos[0] and out["excel"] is None
        avisos.clear()
        S.salvar(j, ["excel"])                       # só o Excel: o aviso continua
        assert len(avisos) == 1
    finally:
        j.modificado = False
        j.close()


def test_variantes_rodam_numa_copia_tirada_ao_clicar_rodar(app, tmp_path):
    """Bug: a janela não é modal e a linha de fundo copiava proj.sap a cada variante — editar/desfazer o modelo
    durante a rodada mudava o dicionário no meio do deepcopy (erro na variante) ou misturava modelos na tabela.
    Agora a cópia é tirada ao clicar Rodar; mexer no modelo depois não muda o que roda."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("pyvistaqt")
    from interface.app import Janela
    from interface.janela.otimizada import abrir
    from testes.test_otimizacao_nucleo import H0, trelica_pequena
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(trelica_pequena(tmp_path))
        d = abrir(j)
        for n, ck in d.ck_normas.items():
            ck.setChecked(n == "AISC 360-16")
        next(x for x in d.linhas if x.var["chave"] == H0).ck.setChecked(False)
        d.cb_motor.setCurrentIndex(max(0, d.cb_motor.findData("interno")))
        d.rodar(sincrono=True)
        foto = d._rod.args[0]
        assert foto.sap is not j.proj.sap and foto.arquivo == j.proj.arquivo
        massa = d.resultados[0]["massa"]
        j.proj.sap.esboco["trelicas"][0]["h0"] = 900.0          # mexer no modelo depois do clique
        assert foto.sap.esboco["trelicas"][0]["h0"] == 600.0 and d.resultados[0]["massa"] == massa
        d.close()
    finally:
        j.modificado = False
        j.close()


_FECHAR = r'''
import os, sys, time, tempfile
from pathlib import Path
sys.path.insert(0, os.getcwd())
from PySide6.QtWidgets import QApplication
app = QApplication([])
from interface.app import Janela
from interface.janela.otimizada import abrir
from testes.test_otimizacao_nucleo import H0, trelica_pequena
j = Janela(fora_da_tela=True)
j._carregar(trelica_pequena(Path(tempfile.mkdtemp())))
d = abrir(j)
for n, ck in d.ck_normas.items():
    ck.setChecked(n in ("AISC 360-16", "NBR 8800:2008"))
ln = next(x for x in d.linhas if x.var["chave"] == H0)
ln.ck.setChecked(True)
ln.barra.definir(5, 5)
d.rodar()
t = time.time()
while not d.resultados and time.time() - t < 60:
    app.processEvents()
    time.sleep(0.02)
j.modificado = False
j.close()
import shiboken6
shiboken6.delete(j)
print("OK", flush=True)
'''


def test_fechar_o_programa_com_variantes_rodando_nao_cai(tmp_path):
    """Bug: fechar a janela principal (ou reiniciar para trocar o idioma) com a Análise otimizada rodando deixava a
    janela dela aberta e, ao sair, o QThread era destruído rodando — o programa caía (código 127). Agora a
    janela principal fecha a da otimizada, que cancela e espera a linha de fundo."""
    import os
    import subprocess
    import sys
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent
    # r50: instável na suíte grande — o filho fica no mesmo teto de memória do pytest (Job Object do limitado) e,
    # com pouca sobra, o OpenBLAS de 8 threads travava na LU (dgetrf) sem nunca terminar: 1 thread basta aqui
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8", OPENBLAS_NUM_THREADS="1")
    r = subprocess.run([sys.executable, "-P", "-c", _FECHAR], cwd=raiz, env=env, capture_output=True, text=True,
                       timeout=240)
    assert r.returncode == 0 and "OK" in r.stdout, (r.returncode, r.stderr[-800:])


def test_cancelar_avisa_que_a_otima_e_so_entre_as_rodadas(app, tmp_path):
    """Bug: depois de Cancelar, o resumo dizia 'Ótima: V1' como se todas as variantes tivessem rodado — nada dizia
    que só 2 de 18 rodaram. Agora a linha de baixo avisa (traduzida)."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("pyvistaqt")
    from interface.app import Janela
    from interface.janela.otimizada import abrir
    from testes.test_otimizacao_nucleo import H0, trelica_pequena
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(trelica_pequena(tmp_path))
        d = abrir(j)
        for n, ck in d.ck_normas.items():
            ck.setChecked(n == "AISC 360-16")
        ln = next(x for x in d.linhas if x.var["chave"] == H0)
        ln.ck.setChecked(True)
        ln.barra.definir(2, 2)
        d.cb_motor.setCurrentIndex(max(0, d.cb_motor.findData("interno")))
        original = d._variante
        d._variante = lambda k, r: (original(k, r), d.cancelar())   # cancela logo na 1ª variante
        res = d.rodar(sincrono=True)
        assert 0 < len(res) < 5
        assert d.lb_eta.text().startswith(f"cancelado: {len(res)} de 5")
        assert I._ler("en").t(d.lb_eta.text()).startswith("cancelled:")
        d._variante = original
        assert len(d.rodar(sincrono=True)) == 5 and d.lb_eta.text() == ""
        d.close()
    finally:
        j.modificado = False
        j.close()
