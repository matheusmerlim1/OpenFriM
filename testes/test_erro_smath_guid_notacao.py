"""Erros 16 (2): test_relatorio_analise::test_word_smath_pptx falhava de vez em quando com "e-0" no XML do SMath —
não era número em notação científica: o <id> do documento SMath é um uuid4 novo a cada relatório
(nucleo/smath/relatorio.py) e "…e-0…" aparece nele em ~0,8 % das vezes (1º e 4º hífen: hexadecimal aleatório antes e
depois). Não dependia da ordem dos testes. A conferência agora tira os GUID antes de procurar a notação científica."""
import uuid

import pytest

from testes.test_relatorio_analise import sem_notacao_cientifica
from testes.test_resultados_tensao import _balanco


def test_guid_com_e_menos_zero_nao_conta(tmp_path, monkeypatch):
    from nucleo import relatorio_analise as R
    from nucleo.smath import relatorio as SR
    pytest.importorskip("docx")
    monkeypatch.setattr(SR.uuid, "uuid4", lambda: uuid.UUID("1234567e-0abc-4def-8123-456789abcdef"))
    pj, _ = _balanco(tmp_path)
    xml = R.gerar_smath(pj, tmp_path / "r.sm", R.resumos(pj)).read_text(encoding="utf-8")
    assert "1234567e-0abc" in xml                       # o caso que derrubava o teste antigo
    assert sem_notacao_cientifica(xml)


def test_numero_em_notacao_cientifica_ainda_e_pego():
    assert not sem_notacao_cientifica("<e><n>1e-05</n></e>")
    assert not sem_notacao_cientifica("<n>2.5e+07</n>")
    assert sem_notacao_cientifica("<id>1234567e-0abc-4def-8123-456789abcdef</id><n>0.00001</n>")
