"""Tempo r58 (2): escrita do relatório (Word, SMath e PowerPoint) — os mesmos arquivos.

- figura do Word com o XML de um molde (docx_rapido.figuras_rapidas): o mesmo document.xml do python-docx;
- png_fundo: soma dos bytes guardados em dia (sem a soma O(n²)) e pasta criada 1× por processo (gravar de novo numa
  pasta apagada a recria);
- estado_arquivo.existe = Path.exists, sem abrir o arquivo;
- escala de cores de outra análise com a mesma escala gravada por uma thread durante as figuras
  (legenda_processo._copiar): legenda_png acha o arquivo gravado com os mesmos bytes e não regrava."""
import io
import zipfile

import pytest

from nucleo import png_fundo as PF


def _png(cor=(200, 30, 30), tam=(60, 40)) -> bytes:
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", tam, cor).save(b, format="PNG")
    return b.getvalue()


def _docx(tmp_path, rapido: bool) -> dict:
    import docx
    from docx.shared import Cm
    from nucleo.memoria_calculo import docx_rapido as DR
    fs = []
    for k in range(6):
        p = tmp_path / f"f{k}.png"
        p.write_bytes(_png((40 * k, 90, 200 - 30 * k), (50 + 7 * k, 30 + 3 * k)))
        fs.append(p)
    d = docx.Document()
    DR.ids_rapidos(d)
    DR.imagens_rapidas(d)
    DR.rels_rapidas(d)
    if rapido:
        DR.figuras_rapidas(d)
    for k, f in enumerate(fs + fs[:2]):                   # repetidas: a mesma parte
        d.add_paragraph(f"figura {k}")
        d.add_paragraph().add_run().add_picture(str(f), width=Cm(3 + k))
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 1).paragraphs[0].add_run().add_picture(str(fs[3]), height=Cm(2))
    saida = tmp_path / f"d{int(rapido)}.docx"
    d.save(str(saida))
    with zipfile.ZipFile(saida) as z:
        return {n: z.read(n) for n in z.namelist() if n != "docProps/core.xml"}


def test_figura_do_molde_igual_ao_python_docx(tmp_path):
    a, b = _docx(tmp_path, False), _docx(tmp_path, True)
    assert a.keys() == b.keys() and all(a[n] == b[n] for n in a)


def test_bytes_guardados_soma_em_dia(tmp_path):
    PF.soltar_bytes()
    ps = []
    for k in range(5):
        p = tmp_path / f"a{k}.png"
        d = _png((k, k, k), (20 + k, 20))
        p.write_bytes(d)
        PF.guardar_bytes(p, d)
        ps.append((p, d))
    assert PF._bytes.total == sum(len(v[0]) for v in PF._bytes.values())
    PF.guardar_bytes(ps[0][0], ps[0][1])                  # o mesmo de novo: não soma 2×
    assert PF._bytes.total == sum(len(d) for _, d in ps)
    assert PF.tomar(ps[1][0]) == ps[1][1]
    assert PF._bytes.total == sum(len(v[0]) for v in PF._bytes.values())
    PF.soltar_bytes()
    assert PF._bytes == {} and PF._bytes.total == 0


def test_escrever_recria_pasta_apagada(tmp_path):
    import shutil
    p = tmp_path / "sub" / "x.png"
    PF._escrever(b"abc", p)
    shutil.rmtree(tmp_path / "sub")
    PF._escrever(b"def", p)                               # pasta guardada como criada, mas apagada: recria
    assert p.read_bytes() == b"def"


def test_existe_igual_ao_exists(tmp_path):
    from pathlib import Path
    from nucleo.estado_arquivo import existe
    (tmp_path / "a.png").write_bytes(b"x")
    for c in (tmp_path / "a.png", tmp_path / "nao.png", tmp_path, tmp_path / "nao" / "b.png"):
        assert existe(c) == Path(c).exists()


@pytest.fixture
def _lp(monkeypatch):
    from nucleo import legenda_cache as LC, legenda_processo as LP
    LC._memo.clear()
    monkeypatch.setattr(LP, "MIN_ANALISES", 1)
    monkeypatch.setattr(LP, "ESPERA_S", 60.0)
    monkeypatch.delenv("OPENFRIM_SEM_PARALELO", raising=False)   # r50: a suíte com essa variável (pouca RAM) não
    yield LP                                                     # abria o processo e o teste falhava (assert ok)
    LC._memo.clear()
    PF.soltar_bytes()


def test_escala_repetida_gravada_pela_copia(tmp_path, _lp, monkeypatch):
    from nucleo import pptx_analises as PA
    import threading
    from testes.test_tempo_legenda_processo import LEGS
    LP = _lp
    if not LP.vale(4):
        pytest.skip("sem memória para o processo das escalas (o relatório desenha aqui, sem cópia)")
    leg = LEGS[0]
    certo = PA.bytes_legenda(leg)
    destinos = [tmp_path / f"analise {k} - escala de cores.png" for k in range(4)]
    escritas = []
    orig = PF._escrever

    def conta(d, p):
        if threading.current_thread() is threading.main_thread():
            escritas.append(str(p))
        return orig(d, p)
    with PF.manter(), LP.antecipadas(4) as ok:
        assert ok
        for d in destinos:
            LP.antecipar(leg, destino=d)                      # 1ª: trabalhador; as outras: cópias
        monkeypatch.setattr(PF, "_escrever", conta)       # o que a linha do Word gravaria
        for d in destinos:
            assert PA.legenda_png(leg, d) == str(d)
            assert d.read_bytes() == certo
        assert not [e for e in escritas if "escala de cores" in e]


def test_copia_sem_bloco_nao_faz_nada(tmp_path, _lp):
    _lp._copiar("x", tmp_path / "a.png", None)
    _lp.esperar_copia(tmp_path / "a.png")
    assert not (tmp_path / "a.png").exists()
