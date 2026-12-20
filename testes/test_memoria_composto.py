"""Memória de cálculo do perfil composto (20/dez, achado na memória do galpão): figura com o contorno real das partes
(U + cantoneira com o vértice para fora) e as propriedades desenvolvidas (A, centro e I de cada parte, Steiner até G,
J de Bredt); passo a passo da NBR 8800 / NBR 14762 com os números substituídos e a legenda "onde:"; combinações
legíveis (só os padrões com fator ≠ 0) e a introdução em parágrafos. Caso: banzo U 3"×1/8" + L 1½"×1/8"."""
import re
import zipfile

import pytest

from nucleo import perfil_composto as PC
from nucleo import perfil_composto_modelos as PM
from nucleo.equacao_word import omml
from nucleo.memoria_calculo import blocos
from nucleo.memoria_calculo import secao_memoria as SM
from nucleo.memoria_calculo import secao_props as SP
from nucleo.memoria_calculo.simbolos import descricao, tokens
from nucleo.normas import composto as C
from nucleo.normas.aisc360_16 import Secao

MODELO = "U + cantoneira por cima (vértice para cima)"
BASE = 'U 3"x1/8" + L 1.1/2"x1/8"'


def _banzo(solda=True, frio=False):
    return PC.secao("BANZO", "A36", PM.aplicar(MODELO, BASE), opcoes={"solda_continua": solda, "formado_frio": frio})


@pytest.mark.parametrize("solda", [True, False])
def test_composto_desenvolvido_bate_com_o_modelo(solda):
    s = _banzo(solda)
    dv = SP.desenvolver(s)
    assert dv is not None and dv.forma == "General" and len(dv.poligonos) == 2
    mo = SP.valores_modelo(s)
    for k in ("Area", "I33", "I22", "S33", "S22", "Z33", "Z22", "TorsConst", "Cw", "r33", "r22"):
        assert dv.valores[k] == pytest.approx(mo[k], rel=1e-6, abs=1e-9), k
    eqs = [t for k, t in dv.passos if k == "eq"]
    assert any(t.startswith("I.33 = (") and t.count("+") >= 3 for t in eqs)        # próprio + Steiner por parte
    assert len(dv.linhas) == 2 and all(len(ln) == 9 for ln in dv.linhas)
    assert any(t.startswith("J.B = 4*A.m^2/s.t") for t in eqs) == solda             # Bredt só com solda contínua
    assert any(t.startswith("J = J.1 + J.2") for t in eqs) != solda
    for t in eqs:
        assert "<m:" in omml(t), t


def test_general_sem_partes_continua_sem_desenvolvimento():
    assert SP.desenvolver({"Shape": "General", "Area": 1.0}) is None
    assert SP.desenvolver({"Shape": "General", "Composto": [{"perfil": "NÃO EXISTE"}]}) is None


def test_figura_do_composto_com_vertice_para_fora(tmp_path):
    s = _banzo()
    dv = SP.desenvolver(s)
    topo = max(a[:, 1].max() for a in dv.poligonos[1])
    assert topo == pytest.approx(dv.cotas["t3"]) and topo > max(a[:, 1].max() for a in dv.poligonos[0]) + 25
    arq = SM.figura("BANZO", s, dv, tmp_path / "b.png")
    assert arq.stat().st_size > 5000


def _eqs_e_simbolos(dv_ou_textos):
    return sorted({t for e in dv_ou_textos for t in tokens(e) if descricao(t) is None
                   and not re.fullmatch(r"k?N|m|mm|MPa", t)})


def test_toda_variavel_da_secao_tem_legenda():
    eqs = []
    for s in (_banzo(), _banzo(False), {"Shape": "Channel", "t3": 76.2, "t2": 38.1, "tf": 3.175, "tw": 3.175},
              {"Shape": "Pipe", "t3": 101.6, "tw": 2.0}, {"Shape": "Angle", "t3": 38.1, "t2": 38.1, "tf": 3.2,
                                                         "tw": 3.2},
              {"Shape": "I/Wide Flange", "t3": 200.0, "t2": 100.0, "tf": 8.0, "tw": 5.0},
              {"Shape": "Box/Tube", "t3": 100.0, "t2": 60.0, "tf": 4.0, "tw": 4.0}):
        eqs += [t for k, t in SP.desenvolver(s).passos if k == "eq"]
    assert not _eqs_e_simbolos(eqs)


class _Doc:
    def __init__(self):
        self.itens = []

    def par(self, t, negrito=False, italico=False):
        self.itens.append(("par", t))

    def eq(self, t, s=""):
        self.itens.append(("eq", t))

    def tabela(self, titulo, cab, linhas, **k):
        self.itens.append(("tab", titulo))


def _passo(frio, sec=None):
    from nucleo.passo.composto import flambagem_composto
    if sec is None:
        sec = Secao.do_sap(_banzo(frio=frio))
        sec.kx, sec.ky, sec.kz = 500 / 1830, 1.0, 1.0
    doc = _Doc()
    out = flambagem_composto(doc, sec, 200000, 0.3, 250, 1830, 1.0)
    return doc, out, sec


@pytest.mark.parametrize("frio", [False, True])
def test_passo_composto_com_numeros_e_onde(frio):
    doc, out, sec = _passo(frio)
    eqs = [t for k, t in doc.itens if k == "eq"]
    pars = [t for k, t in doc.itens if k == "par"]
    txt = "\n".join(eqs)
    assert re.search(r"r\.0 = sqrt\(\(I\.33 \+ I\.22\)/A \+ x\.0\^2 \+ y\.0\^2\) = sqrt\(\([\d.]+ \+", txt)
    assert re.search(r"\(N\.e - [\d.]+\)\*\(N\.e - [\d.]+\)\*\(N\.e - [\d.]+\) - N\.e\^2", txt)   # cúbica com números
    assert re.search(r"lambda\.0 = sqrt\(.*\) = sqrt\([\d.]+\*", txt)
    assert re.search(r"chi = 0\.658\^\(lambda\.0\^2\) = 0\.658\^\([\d.]+\^2\)", txt)
    if frio:
        assert any(k == "tab" and "Larguras efetivas" in t for k, t in doc.itens)
        assert "b.ef = b*(1 - 0.22/lambda.p)/lambda.p" in txt and "A.ef = " in txt
        assert re.search(r"M\.e = C\.b\*pi/L\.b\*sqrt\(E\*I\.33\*G\*J\) = [\d.]+\*pi/", txt)     # FLT em M22
    else:
        assert any(k == "tab" and "Tabela F.1" in t for k, t in doc.itens)
        assert re.search(r"lambda\.pFLT = 0\.13\*E\*sqrt\(J\*A\)/M\.pl = 0\.13\*", txt)
    assert pars.count("onde:") >= 10
    assert not _eqs_e_simbolos(eqs)
    assert len([p for p in pars if p.endswith(";")]) == len(set(p for p in pars if p.endswith(";")))  # não repete
    # o passo devolve as mesmas resistências da verificação
    G = 200000 / 2.6
    assert out["Pc_c"] == pytest.approx(C.compressao(sec, 200000, G, 250, 1830, frio)[0])
    assert out["Mcx"] == pytest.approx(C.flexao(sec, 200000, G, 250, 1830, 1.0, "3", frio)[0])
    assert out["Mcy"] == pytest.approx(C.flexao(sec, 200000, G, 250, 1830, 1.0, "2", frio)[0])


def test_passo_14762_da_u_e_da_cantoneira_simples():
    """U e L simples pela NBR 14762 passam pelo mesmo passo (secao_frio): Cw da U, eixos girados da L."""
    from nucleo.normas.nbr14762 import secao_frio
    U = {"SectionName": "U", "Material": "A36", "Shape": "Channel", "t3": 76.2, "t2": 38.1, "tf": 3.175, "tw": 3.175, "Area": 463.7, "I33": 412912.0,
         "I22": 64736.0, "TorsConst": 1494.0, "S33Top": 10838.0, "S33Bot": 10838.0, "Z33": 12706.0, "Z22": 4255.0,
         "Cw": 60095005.0, "S22Left": 6051.0, "S22Right": 2362.5}
    L = PC.secao_parte(PC.normalizar({"perfil": 'L 1.1/2"x1/8"'}))
    for s in (U, L):
        sec = secao_frio(Secao.do_sap(s))
        doc, out, _ = _passo(True, sec)
        txt = "\n".join(t for k, t in doc.itens if k == "eq")
        assert "N.ez = (pi^2*E*C.w/L.z^2 + G*J)/r.0^2" in txt and out["Pc_c"] > 0
        assert not _eqs_e_simbolos([t for k, t in doc.itens if k == "eq"])
    assert "I.1 = (I.33 + I.22)/2 + sqrt(" in txt                                    # cantoneira: eixos girados


def test_expressao_da_combinacao():
    f = [("DEAD", 1.25), ("PISO", 1.5), ("Q_T02_50", 1.725), ("VENTO", 0.0), ("PASS", 1.05)]
    assert blocos.expressao_combinacao(f) == "1,25 DEAD + 1,5 PISO + 1,725 Q_T02_50 + 1,05 PASS"
    assert blocos.expressao_combinacao([("DEAD", 1.0), ("VENTO", -0.9), ("DEAD", 0.4)]) == "1,4 DEAD − 0,9 VENTO"
    assert blocos.expressao_combinacao([("VENTO", -1.0)]) == "−1 VENTO"
    assert blocos.expressao_combinacao([("X", 0.0)]) == "—"


def test_paragrafos_da_introducao():
    t = "  Primeiro   parágrafo.  \n\n\n   Segundo.\nTerceiro, quebra simples.  \r\n  \n"
    assert blocos.paragrafos(t) == ["Primeiro parágrafo.", "Segundo.", "Terceiro, quebra simples."]
    assert blocos.paragrafos("") == [] and blocos.paragrafos(None) == []


def _projeto(tmp_path):
    from nucleo import modelador as M
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.secoes["BANZO"] = _banzo()
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 1830, 0, 0)
    M.adicionar_barra(m, a, b, "BANZO")
    M.definir_apoio(m, a, M.APOIOS["Engaste"])
    for p in ("PISO", "Q_T02_50", "PASS"):
        m.padroes[p] = M.Padrao(p)
        M.carga_nodal(m, p, b, [-5e3, 0, -30.0, 0, 0, 0])
    combos = {f"ELU{k:02d}": [("DEAD", 1.25), ("PISO", 1.5), ("Q_T02_50", 1.725), ("PASS", 1.05 * (k % 2))]
              for k in range(1, 13)}
    for c, casos in combos.items():
        m.combos[c] = {"tipo": "Linear Add", "aco": "Strength", "casos": casos}
    m.verificacao = {"Norma": "NBR 8800 + NBR 14762"}
    pj = Projeto.abrir(M.escrever_s2k(m, tmp_path / "b.$2k"), tmp_path / "trab")
    for c in combos:
        pj.rodar(c, "1a", "interno")
    return pj, list(combos)


def test_memoria_curta_com_composto(tmp_path):
    docx = pytest.importorskip("docx")
    from nucleo import memoria_mc
    from nucleo import relatorio_analise as R
    pj, combos = _projeto(tmp_path)
    aisc = pj.verificar_aisc("1a", motor="interno")
    intro = "Primeiro parágrafo.   \n\n  Segundo parágrafo.\nTerceiro.  "
    arq = memoria_mc.gerar(pj, tmp_path / "mc.docx", R.resumos(pj, combos, "1a"), {}, aisc,
                           {"numero": "MC-T", "titulo": "T", "introducao": intro, "verificar": True}, "1a")
    d = docx.Document(str(arq))
    ps = [p.text for p in d.paragraphs]
    i = ps.index("1. INTRODUÇÃO")
    assert ps[i + 1:i + 4] == ["Primeiro parágrafo.", "Segundo parágrafo.", "Terceiro."]
    assert not any("\n" in p for p in ps[i + 1:i + 4])
    cel = [c.text for t in d.tables for c in t._cells]
    assert "1,25 DEAD + 1,5 PISO + 1,725 Q_T02_50 + 1,05 PASS" in cel and "1,25 DEAD + 1,5 PISO + 1,725 Q_T02_50" in cel
    tc = [t for t in d.tables if any(c.text.startswith("1,25 DEAD") for c in t._cells)]
    assert tc and all(len(t.columns) == 2 for t in tc)                              # nada de matriz de padrões
    xml = zipfile.ZipFile(arq).read("word/document.xml").decode("utf-8")
    for t in ("partes e Steiner até G", "BANZO — calculado × modelo", "onde:", "Larguras efetivas"):
        assert t in xml, t
    assert sum("Seção BANZO" in p for p in ps) == 1                                 # figura do composto
    assert len([p for p in ps if p == "onde:"]) > 20
