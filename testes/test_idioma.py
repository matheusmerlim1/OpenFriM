"""Idioma do que é exibido (nucleo/idioma): tradução exata, modelos de f-string (com reordenação), pedaços,
separador decimal por idioma, glossário de nomes do modelo, documentos (Word/SMath) e o português sem custo."""
import pytest

from nucleo import idioma as I
from nucleo.idioma.motor import Tradutor
from testes.cronometro import minimo


@pytest.fixture
def lingua(monkeypatch):
    """Troca o idioma só no teste e volta ao português no fim."""
    def trocar(cod):
        monkeypatch.setenv("OPENFRIM_IDIOMA", cod)
        return I.carregar()
    yield trocar
    monkeypatch.delenv("OPENFRIM_IDIOMA", raising=False)
    I.definir("pt")


def _tr(cod="en", exato=None, modelos=None, nomes=None):
    return Tradutor(cod, exato or {}, modelos or {}, nomes)


def test_portugues_e_identidade(lingua):
    lingua("pt")
    assert I.atual() == "pt" and not I.ativo()
    for s in ("Salvar", "Barra 1 = 0,85", "", None, "TUBO RET. 250 x 150 x 6,4"):
        assert I.t(s) is s and I.nome(s) is s and I.texto(s) is s
    assert I.decimal() == ","


def test_exato_pontas_atalho_e_numeracao():
    tr = _tr(exato={"Salvar": "Save", "&Arquivo": "&File", "INTRODUÇÃO": "INTRODUCTION", "Vista": "View"})
    assert tr.t("Salvar") == "Save"
    assert tr.t("  Salvar…") == "  Save…" and tr.t("Salvar:") == "Save:"
    assert tr.t("&Arquivo") == "&File" and tr.t("&Vista") == "View"        # sem entrada com &: tira o atalho
    assert tr.t("1. INTRODUÇÃO") == "1. INTRODUCTION" and tr.t("2.3. INTRODUÇÃO") == "2.3. INTRODUCTION"
    assert tr.t("Sem tradução") == "Sem tradução"
    assert tr.original("Save") == "Salvar" and tr.original("outro") == "outro"


def test_modelo_reordena_e_recursao():
    tr = _tr(exato={"ATENDE": "OK", "Tensões": "Stresses"},
             modelos={"Razão {} na barra {}": "Ratio {0} at frame {1}", "{} da barra {}": "frame {1} {0}",
                      "Chave {{literal}} {}": "Key {{literal}} {0}"})
    assert tr.t("Razão 0,85 na barra 12") == "Ratio 0.85 at frame 12"
    assert tr.t("Tensões da barra 3") == "frame 3 Stresses"                # reordenação + valor traduzido (exato)
    assert tr.t("Chave {literal} x") == "Key {literal} x"
    assert tr.t("Razão 1,2 na barra 4 — ATENDE") == "Ratio 1.2 at frame 4 — OK"   # pedaços separados por " — "
    assert tr.t("Tensões\nATENDE") == "Stresses\nOK"                             # por linha
    assert tr.t("<b>Tensões</b>: 1,5") == "<b>Stresses</b>: 1.5"                  # texto rico do Qt


def test_modelo_mais_especifico_ganha():
    tr = _tr(modelos={"Barra {}": "Frame {0}", "Barra {} (rotulada)": "Frame {0} (pinned)"})
    assert tr.t("Barra 7 (rotulada)") == "Frame 7 (pinned)" and tr.t("Barra 7") == "Frame 7"


def test_decimal_por_idioma_sem_estragar_listas_e_milhar():
    en, es = _tr("en"), _tr("es")
    assert en.t("L = 3,25 m; razão 0,85") == "L = 3.25 m; razão 0.85"
    assert en.t("nós 1, 2, 3") == "nós 1, 2, 3"                      # lista com ", " fica
    assert en.t("(1,2,3)") == "(1,2,3)"                              # vários números colados: não é decimal
    assert en.t("12 345,6 kN") == "12 345.6 kN"                      # milhar com espaço: só a vírgula decimal
    assert en.t("0,00–0,50") == "0.00–0.50" and en.t("-1,5") == "-1.5"
    assert en.t("W150X29,8") == "W150X29,8"                          # dentro de nome (letra antes): não mexe
    assert es.t("L = 3,25 m") == "L = 3,25 m"                        # espanhol: vírgula decimal


def test_nome_do_modelo_por_glossario(lingua):
    lingua("en")
    casos = {"TUBO RET. 250 x 150 x 6,4": "RECT. TUBE 250 x 150 x 6.4",
             "PERFIL L LAM. 50,80 x 4,76": "ROLLED ANGLE L 50.80 x 4.76", "OLHAL PL 25x200": "PADEYE PL 25x200",
             "LINGA_ICAMENTO": "LIFTING_SLING", "TUBO MEC. 153 x 137 x 12,00": "MECH. TUBE 153 x 137 x 12.00",
             "PORTA TUBO 156x12": "PIPE HOLDER 156x12", "TRINCO PL 60x6": "LATCH PL 60x6", "W200X15": "W200X15"}
    for pt, en in casos.items():
        assert I.nome(pt) == en and I.texto(pt) == en
    assert I.nome("TUBOS") == "TUBOS"                                # palavra inteira só
    assert I.original("RECT. TUBE 250 x 150 x 6.4") == "TUBO RET. 250 x 150 x 6,4"
    lingua("es")
    assert I.nome("TUBO RET. 250 x 150 x 6,4") == "TUBO RECT. 250 x 150 x 6,4"
    assert I.nome("OLHAL PL 25x200") == "OREJA DE IZAJE PL 25x200" and I.nome("LINGA_ICAMENTO") == "ESLINGA_IZAJE"


@pytest.mark.parametrize("cod, figura, salvar, sec", [("en", "Figure", "Save as…", "1. INTRODUCTION"),
                                                       ("es", "Figura", "Guardar como…", "1. INTRODUCCIÓN")])
def test_dicionarios_semente(lingua, cod, figura, salvar, sec):
    lingua(cod)
    assert I.atual() == cod and I.t("Figura") == figura and I.t("Salvar como…") == salvar
    assert I.t("1. INTRODUÇÃO") == sec and I.t("Configurações") != "Configurações"


def test_variavel_de_ambiente_manda(lingua, monkeypatch):
    lingua("en")
    I.definir("es")                                                  # a configuração perde para OPENFRIM_IDIOMA
    assert I.atual() == "en"
    monkeypatch.delenv("OPENFRIM_IDIOMA")
    assert I.definir("es").cod == "es" and I.definir("xx").cod == "pt"


def test_tempo_de_carga_e_cache(lingua):
    """~10 mil entradas + modelos indexados: carregar < 0,3 s; texto repetido vem do cache. r66: vale o menor de 3
    tempos (testes/cronometro.minimo) — uma medida só estourava sob carga (outros testes e agentes na máquina)."""
    exato = {f"Texto número {k} do programa": f"Program text {k}" for k in range(8000)}
    modelos = {f"Mensagem {k} com {{}} e {{}}": f"Message {k} with {{0}} and {{1}}" for k in range(3000)}
    assert minimo(lambda: Tradutor("en", exato, modelos, {"CHAPA": "PLATE"}), 3) < 0.3
    novos = [Tradutor("en", exato, modelos, {"CHAPA": "PLATE"}) for _ in range(3)]   # 1ª tradução de cada um
    assert minimo(lambda: novos.pop().t("Mensagem 2999 com 1,5 e CHAPA 10"), 3) < 0.05   # índice por prefixo
    tr = Tradutor("en", exato, modelos, {"CHAPA": "PLATE"})
    assert tr.t("Mensagem 2999 com 1,5 e CHAPA 10") == "Message 2999 with 1.5 and PLATE 10"

    def repetir():
        for _ in range(10000):
            tr.t("Mensagem 2999 com 1,5 e CHAPA 10")
    assert minimo(repetir, 3) < 0.05
    assert minimo(lambda: lingua("en"), 3) < 0.3                  # dicionários reais da pasta


def test_word_traduzido_ao_gravar(lingua, tmp_path):
    from nucleo.memoria_calculo.documento import _Doc
    from nucleo.idioma.documentos import traduzir_docx
    lingua("en")
    doc = _Doc("Pórtico", "MC-001")
    doc.cabecalho()
    doc.titulo("1. INTRODUÇÃO")
    doc.par("Seção TUBO RET. 250 x 150 x 6,4")
    doc.legenda("Figura", "Modelo — seções (cores) e perfis em 3D")
    doc.tabela("Reações de apoio", ["Nó", "Seção"], [["1", "TUBO RET. 100 x 50 x 3,2"]])
    assert traduzir_docx(doc.d) > 0
    corpo = "\n".join(p.text for p in doc.d.paragraphs)
    assert "1. INTRODUCTION" in corpo and f"Figure 1 – {I.t('Modelo — seções (cores) e perfis em 3D')}" in corpo
    assert "Table 1 – Support reactions" in corpo
    celulas = [c.text for c in doc.d.tables[0].rows[0].cells] + [c.text for c in doc.d.tables[0].rows[1].cells]
    assert celulas == ["Joint", "Section", "1", "RECT. TUBE 100 x 50 x 3.2"]
    cab = "\n".join(p.text for p in doc.d.sections[0].header.paragraphs)
    rod = "".join(p.text for p in doc.d.sections[0].footer.paragraphs)
    assert "CALCULATION REPORT" in cab and rod.startswith("Sheet ")
    lingua("pt")
    assert traduzir_docx(doc.d) == 0                                 # português: não toca


def test_smath_traduz_texto_e_nao_formula(lingua):
    from nucleo.smath.relatorio import _paragrafos
    lingua("en")
    assert "<p>Support reactions</p>" in _paragrafos("Reações de apoio")
    lingua("pt")
    assert "<p>Reações de apoio</p>" in _paragrafos("Reações de apoio")


def test_figura_matplotlib(lingua):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.figure import Figure
    from nucleo.idioma.documentos import traduzir_figura
    lingua("en")
    fig = Figure()
    ax = fig.add_subplot()
    ax.set_title("Razão de utilização")
    ax.plot([0, 1], [0, 1], label="TUBO RET. 100 x 50 x 3,2")
    ax.legend()
    assert traduzir_figura(fig) >= 2
    assert ax.get_title() == "Utilization ratio"
    assert ax.get_legend().get_texts()[0].get_text() == "RECT. TUBE 100 x 50 x 3.2"


def test_numeros_do_grafico_seguem_o_idioma(lingua):
    from nucleo.grafico import OpcoesGrafico
    og = OpcoesGrafico()
    lingua("pt")
    pt = og.texto(1.5)
    lingua("en")
    assert "," in pt and og.texto(1.5) == pt.replace(",", ".")


def test_ferramenta_de_cobertura_acha_o_que_falta(tmp_path):
    """ferramentas/idioma_cobertura.py: textos fixos e modelos de f-string do código sem tradução."""
    import importlib.util
    from pathlib import Path
    arq = Path(__file__).resolve().parent.parent / "ferramentas" / "idioma_cobertura.py"
    spec = importlib.util.spec_from_file_location("idioma_cobertura", arq)
    cob = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cob)
    (tmp_path / "interface").mkdir()
    (tmp_path / "interface" / "tela.py").write_text(
        '"""Docstring fica de fora."""\nA = "Salvar como…"\nB = "Texto inédito do teste"\nC = "nome_interno"\n'
        'def f(n):\n    return f"Barra {n}", f"Outra mensagem {n} nova"\n', encoding="utf-8")
    ex, mo = cob.textos(tmp_path)
    assert ex == ["Salvar como…", "Texto inédito do teste"] and mo == ["Barra {}", "Outra mensagem {} nova"]
    f = cob.faltando("en", tmp_path)
    assert f["exato"] == ["Texto inédito do teste"] and f["modelos"] == ["Outra mensagem {} nova"]
