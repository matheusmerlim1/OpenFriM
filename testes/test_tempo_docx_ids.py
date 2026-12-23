"""Rodada 11 de tempo (23/dez): id das figuras do Word sem varrer o documento inteiro a cada imagem (memoria_calculo.
documento.ids_rapidos; ~0,17 s por figura no andaime grande, centenas de figuras) — o .docx sai com os MESMOS ids
(document.xml igual byte a byte ao do python-docx sem o atalho)."""
import zipfile

from nucleo.memoria_calculo import documento as DOC
from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401


def _xml(arq):
    with zipfile.ZipFile(arq) as z:
        return z.read("word/document.xml")


def test_mesmos_ids_das_figuras(j, tmp_path, monkeypatch):  # noqa: F811
    _, combos = portico(j, "NBR 8800:2008")
    vistas = ["Deformada", "Esforço M3"]
    dados = {"titulo": "T", "verificar": True, "data": "23/12/2026"}
    novo = j.gerar_relatorio({"word": tmp_path / "a" / "mc.docx"}, combos, vistas, dict(dados))["word"]
    monkeypatch.setattr(DOC, "ids_rapidos", lambda doc: None)           # o python-docx de sempre
    antes = j.gerar_relatorio({"word": tmp_path / "b" / "mc.docx"}, combos, vistas, dict(dados))["word"]
    a, b = _xml(novo), _xml(antes)
    assert a.count(b"<wp:docPr ") >= 10 and a == b
