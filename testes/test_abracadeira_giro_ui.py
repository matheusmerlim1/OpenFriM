"""Abraçadeiras que giram na interface e nas memórias (decisão do usuário de 16/dez): diálogo sem texto cortado e
dizendo que a verificação é de escorregamento, tabela sem MB/MT nem 'Razão sem MT' (Fp só informativo), memória
de referência, quadro-resumo e memória SMath com o escorregamento."""
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QLabel, QTableWidget

from nucleo import abracadeiras as AB
from nucleo import memoria_andaime as MA
from nucleo import memoria_andaime_sm as MS
from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes.test_andaime_afastado import _andaime
from testes.test_simulacoes import app, j  # noqa: F401


def _projeto(tmp_path):
    m = M.novo_modelo()
    _andaime(m)
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    for n, c in m.juntas.items():
        if abs(c[2] - 4000) < 1:
            M.carga_nodal(m, "LIVE", n, (300, 0, -3000, 0, 0, 0))
    M.definir_combinacao(m, "D+L", [("DEAD", 1.0), ("LIVE", 1.0)])
    return Projeto(tmp_path / "a.$2k", tmp_path / "t", m)


def test_dialogo_diz_escorregamento_e_nao_corta_texto(j):
    from interface.abracadeiras_ui import DialogoAbracadeiras
    d = DialogoAbracadeiras(j, ["D+L"], 60)
    d.show()
    QApplication.processEvents()
    ajuda = d.findChildren(QLabel)[0].text()
    assert "giram" in ajuda and "escorregamento" in ajuda and "informação" in ajuda and "(10)" not in ajuda
    for w in d.findChildren(QLabel):
        if w.text() and w.isVisible():
            fm = QFontMetrics(w.font())
            if w.wordWrap():
                assert fm.boundingRect(0, 0, w.width(), 10000, 0x1000, w.text()).height() <= w.height() + 1, w.text()
            else:
                assert fm.horizontalAdvance(w.text()) <= w.width(), w.text()
    d.close()


def test_botao_tabela_e_log_com_abracadeira_que_gira(j, tmp_path):
    p = _projeto(tmp_path)
    p.salvar(tmp_path / "a.$2k")
    j.abrir(str(tmp_path / "a.$2k"))
    j._em_segundo_plano = lambda func, fim, *a, **k: fim(func(*a, **k))
    logs = []
    j.log = lambda t, *a, **k: logs.append(str(t))

    def escolher(d):
        d.marcar(["D+L"])
        return True
    j.abracadeiras(escolher)
    res = j.abrac_res
    assert res["giro"] and all(x["governa"] in ("Fs1", "Fs2", "Fs") for x in res["abracadeiras"])
    assert any("só escorregamento" in t for t in logs) and not any("sem o MT" in t for t in logs)
    nome, cols, lin = next(t for t in j.tabelas_fadiga_icamento() if t[0].startswith("Couplers"))
    assert "Fp/Fp,d (info)" in cols and "Razão sem MT" not in cols and "MT (kN·m)" not in cols
    assert lin[0][11] == max(r[11] for r in lin)                          # razão na coluna 11, maior primeiro
    tab = next(t for t in j._dlg_tabelas.findChildren(QTableWidget) if t.columnCount() == len(cols))
    QApplication.processEvents()
    for c in range(tab.columnCount()):                                    # cabeçalho inteiro (sem corte)
        h = tab.horizontalHeaderItem(c).text()
        assert QFontMetrics(tab.horizontalHeader().font()).horizontalAdvance(h) <= tab.columnWidth(c), h
    j._dlg_tabelas.close()
    j.cb_combo.setCurrentText("D+L")
    j.desenhar()
    assert "abrac_maior" in j.vista.actors                                # o marcador do pior caso continua
    pior, _ = AB.mais_carregada(res)
    assert pior["razao"] == max(x["razao"] for x in res["abracadeiras"])


def test_memorias_com_escorregamento(tmp_path):
    from nucleo import referencia_en12811 as RE
    from nucleo.referencia import DocHtml
    doc = DocHtml()
    RE.conteudo(doc)
    txt = doc.html("EN 12811-1")
    assert "não passa momento" in txt and "Fs,d ≤ Fs,k/γM" in txt and "Fp/Fp,d" in txt and "informação" in txt
    assert "abraçadeiras que giram, que só passam força" in txt
    p = _projeto(tmp_path)
    a = p.verificar_aisc("1a", True, "interno")
    ab = AB.verificar(p, ["D+L"])
    d = MA.dados(p, a, ab)
    linhas = [q for q in d["quadro"] if q["verificacao"].startswith("Abraçadeira")]
    assert linhas and all("escorregamento (abraçadeira que gira)" in q["verificacao"] for q in linhas)
    assert all("sem MT" not in q["verificacao"] and q["solicitante"].endswith(" kN") for q in linhas)
    sm = MS.gerar(p, tmp_path / "m.sm", d, a, None, {}).read_text(encoding="utf-8")
    assert "Escorregamento (abraçadeira que gira" in sm and "Expressão (10)" not in sm
    assert "Arrancamento — só informação" in sm
