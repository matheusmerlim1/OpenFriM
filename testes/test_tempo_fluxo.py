"""Tempo do fluxo completo (18/dez: abrir → analisar → verificar → abraçadeiras → diagnóstico → conferir entradas →
memória Word), com os resultados IDÊNTICOS aos de antes:

- estações por barra (nucleo.detalhes_barra.estacoes_por_barra): o índice {barra: estações} é montado UMA vez por
  rodada — antes cada barra filtrava a tabela inteira e o diagnóstico (cortante de todas as barras) era quadrático;
- tabelas do Word (nucleo.docx_tabela.preencher): o mesmo XML de `t.cell(i, j).paragraphs[0].add_run(...)`, sem o
  O(n²) de t.cell (a memória do andaime de 4 391 barras não terminava em 10 min).
"""
import pytest

from nucleo import detalhes_barra as DB
from nucleo import diagnostico as D
from nucleo import modelador as M
from nucleo import saida_sap as SS
from nucleo.projeto import Projeto


def _portico(tmp_path):
    """Pórtico de 2 pilares e 1 viga (3 barras), 2 combinações, com carga que faz a viga falhar."""
    p = Projeto.novo(tmp_path)
    m = p.sap
    m.secoes["S"] = M.secao_catalogo("W150X13", "A36")
    n = [M.adicionar_no(m, *q) for q in ((0, 0, 0), (0, 0, 3000), (5000, 0, 3000), (5000, 0, 0))]
    for k in (0, 3):
        M.definir_apoio(m, n[k], M.APOIOS["Engaste"])
    for i, j in ((0, 1), (1, 2), (2, 3)):
        M.adicionar_barra(m, n[i], n[j], "S")
    m.padroes["CARGA"] = M.Padrao("CARGA", 0.0)
    M.carga_nodal(m, "CARGA", n[1], (8000, 0, -60000, 0, 0, 0))
    M.carga_nodal(m, "CARGA", n[2], (0, 0, -60000, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("CARGA", 1.0)])
    M.definir_combinacao(m, "C2", [("CARGA", 1.4)])
    return p


def _rodar(p):
    for c in ("C1", "C2"):
        p.rodar(c, "1a", "interno")
    return p.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1", "C2"])


def test_estacoes_por_barra_iguais_ao_filtro_da_tabela_e_montadas_uma_vez(tmp_path):
    p = _portico(tmp_path)
    _rodar(p)
    rod = p.rodadas[("C1", "1a")]
    for f in p.sap.barras:                                    # o mesmo que o filtro de antes, na mesma ordem
        antes = [{"x": r["Station"], "P": r["P"] * 1e3, "V2": r["V2"] * 1e3, "V3": r["V3"] * 1e3,
                  "T": r["T"] * 1e6, "M2": r["M2"] * 1e6, "M3": r["M3"] * 1e6}
                 for r in p.esforcos(rod) if r["Frame"] == f]
        assert antes and DB.estacoes_barra(p, f, rod) == antes
    idx = DB.estacoes_por_barra(p, rod)
    assert DB.estacoes_por_barra(p, rod) is idx               # guardado na rodada
    pts = DB.estacoes_barra(p, 1, rod)
    pts[0]["P"] = 1e99                                        # cópia: quem chama pode mexer
    assert DB.estacoes_barra(p, 1, rod)[0]["P"] != 1e99
    p.rodar("C1", "1a", "interno")                            # rodada nova: índice novo
    assert DB.estacoes_por_barra(p, p.rodadas[("C1", "1a")]) is not idx


def test_diagnostico_monta_a_tabela_de_esforcos_uma_vez_por_rodada(tmp_path, monkeypatch):
    p = _portico(tmp_path)
    a = _rodar(p)
    ref = D.diagnosticar(p, a)
    for rod in p.rodadas.values():                            # sem nada guardado: conta as montagens
        rod.__dict__.pop("_esforcos", None)
        rod.__dict__.pop("_estacoes", None)
    n = {"k": 0}
    orig = SS.tabela_esforcos

    def contar(*a_, **k):
        n["k"] += 1
        return orig(*a_, **k)
    monkeypatch.setattr(SS, "tabela_esforcos", contar)
    monkeypatch.setattr("nucleo.projeto_resultados.tabela_esforcos", contar)
    assert D.diagnosticar(p, a) == ref                        # mesmo resultado
    assert n["k"] <= 2 * len(p.rodadas)                       # antes: uma por barra × combinação


def _xml_antigo(linhas, fonte, larg=None):
    import docx
    from docx.shared import Cm, Pt
    d = docx.Document()
    t = d.add_table(rows=len(linhas), cols=len(linhas[0]))
    for i, lin in enumerate(linhas):
        for j, v in enumerate(lin):
            c = t.cell(i, j)
            if larg:
                c.width = Cm(larg[j])
            r = c.paragraphs[0].add_run(str(v))
            r.font.size = Pt(fonte)
            r.bold = i == 0
    return t._tbl.xml


@pytest.mark.parametrize("larg", [None, [2.0, 3.5, 1.0, 2.5]])
def test_tabela_word_rapida_gera_o_mesmo_xml(larg):
    import docx
    from nucleo.docx_tabela import preencher
    linhas = [["Barra", "Seção", " L (mm)", "Razão"],
              [1, "W150X13", "1.234,5", 0.98],
              ["", "a\tb", "linha\nnova", " espaço "],
              ["Ç ã é", "–", "≤ 1,00", "x" * 40]] + [[k, f"S{k}", k * 1.5, "OK"] for k in range(30)]
    d = docx.Document()
    t = d.add_table(rows=len(linhas), cols=4)
    preencher(t, linhas, 7.5, larg)
    assert t._tbl.xml == _xml_antigo(linhas, 7.5, larg)


def test_memoria_usa_a_tabela_rapida():
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1] / "nucleo"
    for arq in (raiz / "memoria.py", raiz / "memoria_calculo" / "documento.py"):
        txt = arq.read_text(encoding="utf-8")
        assert "preencher(t, [cab] + linhas" in txt and "t.cell(i, j)" not in txt


def _tensao_antiga(proj, rod, tipo):
    """O laço por elemento de antes (referência)."""
    import numpy as np
    from nucleo.projeto_rodadas import _props_tensao
    F = rod.passos[-1].esforcos
    g = proj.geometria(rod.combo)
    out = np.zeros(len(F))
    for e, f in enumerate(g["barra"]):
        b = proj.sap.barras.get(int(f))
        if b is None or e >= len(F):
            continue
        A, S33, S22, Av2, Av3, J, t = _props_tensao(proj.sap.secoes[b["secao"]])
        val = 0.0
        for o in (0, 6):
            P, V2, V3, T, M2, M3 = np.abs(F[e, o:o + 6])
            ax = P / A if A else 0.0
            fl = (M3 / S33 if S33 else 0.0) + (M2 / S22 if S22 else 0.0)
            v = {"axial": ax, "flexao": fl, "normal": ax + fl}.get(tipo)
            if v is None:
                tau = max(V2 / Av2 if Av2 else 0.0, V3 / Av3 if Av3 else 0.0) + (T * t / J if J else 0.0)
                v = float(np.sqrt((ax + fl) ** 2 + 3 * tau ** 2))
            val = max(val, v)
        out[e] = val
    return out


def test_tensao_em_lote_da_os_mesmos_numeros_do_laco(tmp_path):
    import numpy as np
    from nucleo.projeto_rodadas import _quadrado
    p = _portico(tmp_path)
    _rodar(p)
    for rod in p.rodadas.values():
        for tp in ("normal", "axial", "flexao", "von_mises"):
            assert np.array_equal(p.tensao_elementos(rod, tp), _tensao_antiga(p, rod, tp)), tp
    xs = np.random.default_rng(1).uniform(0, 500, 20000)          # o x**2 do número numpy (pow), bit a bit
    assert np.array_equal(_quadrado(xs), np.array([np.float64(x) ** 2 for x in xs]))
