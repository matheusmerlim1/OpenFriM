"""O detalhamento feito como o usuário faz (testes/cenario_usuario_detalhe + roteiro_detalhe): na janela real,
fora da tela, pelos botões da faixa, cliques na folha, arrastar, Delete e Ctrl+Z — o galpão sintético sai com os
detalhes A/B já cotados e soldados, a folha de Detalhes de ligação, notas gerais, sem nada sobreposto, PDF e DXF;
o Filme grava os quadros (cursor, clique, legenda) e salva GIF."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from testes import cenario_usuario_detalhe as CU  # noqa: E402
from testes import test_interface_solidworks as _TIS  # noqa: E402

app = _TIS.app


@pytest.fixture()
def jan(app, tmp_path):
    j = CU.janela(1400, 860)
    yield j
    j.modificado = False
    j.close()


def _abrir(j, m, tmp_path):
    from nucleo.modelador import escrever_s2k
    from nucleo.projeto import Projeto
    tmp_path.mkdir(parents=True, exist_ok=True)
    j.modificado = False
    j._carregar(Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "trab"))


def test_galpao_detalhado_pela_interface(jan, tmp_path):
    fitz = pytest.importorskip("fitz")
    from nucleo.detalhe import ocupacao as OC
    from testes.detalhe_modelos_tipicos import galpao
    from testes.roteiro_detalhe import roteiro_completo
    _abrir(jan, galpao(), tmp_path)
    c = CU.Cenario(jan)
    r = roteiro_completo(c, str(tmp_path))
    ed = c.ed
    est = ed.estado
    assert [ch["numero"] for ch in est["chamadas"] if ch["tipo"] == "detalhe"] == ["A", "B"]
    assert any(n.get("gerais") for n in est["notas"])
    assert est["cotas_usuario"] and est["opcoes"].get("ligacoes") and est["opcoes"].get("ocultas") == "tracejadas"
    assert any(ch["tipo"] == "solda" and ch.get("texto") == "3" for ch in est["chamadas"])
    dets = [v for fo in ed.des.folhas for v in fo.vistas if getattr(v, "circulo", None)]
    assert "DETALHE A" in {v.titulo for v in dets}
    tre = [v for fo in ed.des.folhas if fo.tipo == "detalhes" for v in fo.vistas
           if v.id.startswith("tre:")]   # B no nó da treliça: a treliça
    assert any(v.titulo.startswith("DETALHE B — ") for v in tre)                     # inteira (trelicas_tipo)
    dets += tre
    for v in dets:
        assert {"dsolda", "drot"} <= {x["tipo"] for x in v.cotas}, v.titulo
    assert "detalhes" in r["folhas"]
    for k in range(len(ed.des.folhas)):
        assert OC.sobreposicoes(ed.des, k) == [], (k, ed.des.folhas[k].tipo, OC.sobreposicoes(ed.des, k))
    assert ed.pilha.count() > 0 and not est["vistas"].get("d:1", {}).get("pos")      # o arrasto foi desfeito
    txt = "".join(p.get_text() for p in fitz.open(r["pdf"]))
    assert "DETALHE A" in txt and "TÍPICO" in txt and "NOTAS GERAIS" in txt
    assert os.path.getsize(r["dxf"]) > 1000


def test_filme_grava_quadros_e_gif(jan, tmp_path):
    from testes.detalhe_modelos_tipicos import escada
    _abrir(jan, escada(), tmp_path)
    f = CU.Filme(jan, fps=6, passos_mov=2)
    c = CU.Cenario(jan, f)
    c.legenda("Aba 9 Detalhamento", segurar=1)
    c.aba()
    c.botao("Balão", "Autobalão")
    assert len(f.quadros) >= 8 and f.quadros[0].width() <= CU.LARG_FILME
    assert f.quadros[-1] != f.quadros[0]                                   # a tela mudou
    gif = f.salvar_gif(str(tmp_path / "f.gif"), max_lado=400)
    assert os.path.getsize(gif) > 1000


def test_correcoes_da_rodada_pela_interface(jan, tmp_path):
    """Erros 1-7 vistos como o usuário vê: elementos de cálculo fora da lista, isométrica não degenerada, vista
    interrompida dos conjuntos afastados, chamada perto da borda dentro da moldura, nada sobreposto."""
    from nucleo.detalhe import chamadas as CH, formatos as F, ocupacao as OC, projecao as P
    from testes import detalhe_modelos_tipicos as MT
    from testes.roteiro_detalhe import _frontal, _no_perto
    _abrir(jan, MT.guarda_corpo(), tmp_path / "gc")
    c = CU.Cenario(jan)
    c.aba()
    assert {mt for _t, _q, mt in c.ed.des.lista.auxiliares} == {"rigido", "sem_peso", "cabo"}
    c.aba(jan.cm.abas.tabText(0))                             # volta ao modelo, abre outro e entra de novo
    _abrir(jan, MT.escada(), tmp_path / "esc")
    c.aba()
    assert P.iso_atual() != P.ISO_SW[0]                       # a padrão deixava a escada de topo
    c.aba(jan.cm.abas.tabText(0))
    _abrir(jan, MT.dois_patamares(), tmp_path / "dp")
    c.aba()
    assert any(getattr(v.geo, "quebras", None) for fo in c.ed.des.folhas for v in fo.vistas)
    k, v = _frontal(c.ed)
    c.folha(k)
    c.botao("Chamada de detalhe")
    c.clicar_papel(*_no_perto(c.ed, v, (1.0, 1.0)))           # canto de cima: o símbolo não pode sair
    fo = c.ed.des.folhas[c.ed.k]
    ch = c.ed.estado["chamadas"][-1]
    x0, y0, x1, y1 = CH._area(ch, ch["pos"])
    assert F.moldura(fo.formato, fo.modelo).contem(F.Ret(x0, y0, x1 - x0, y1 - y0))
    for kk in range(len(c.ed.des.folhas)):
        assert OC.sobreposicoes(c.ed.des, kk) == []


def test_abrir_outro_modelo_com_a_aba_aberta(jan, tmp_path):
    """Achado do cenário: abrir outro projeto com a aba Detalhamento aberta deixava as folhas do anterior."""
    from testes import detalhe_modelos_tipicos as MT
    _abrir(jan, MT.guarda_corpo(), tmp_path / "a")
    c = CU.Cenario(jan)
    c.aba()
    _abrir(jan, MT.escada(), tmp_path / "b")
    assert c.ed.m is jan.proj.sap and c.ed.pilha.count() == 0
    assert len(c.ed.des.lista.auxiliares) == 0
