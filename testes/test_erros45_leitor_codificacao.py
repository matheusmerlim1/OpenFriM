"""Erros 45 (1): .$2k com marca BOM, em ANSI (Windows-1252) ou com 'TABLE:' sem aspas.

Antes: o arquivo era lido como UTF-8 com erros substituídos — em ANSI os acentos viravam "\ufffd" (seção "Seção"
→ "Se\ufffd\ufffdo", e assim iam para o arquivo salvo); com BOM a 1ª linha "\ufeffTABLE:" não era reconhecida e a
1ª tabela sumia; 'TABLE:  NOME' sem aspas dava IndexError."""
from __future__ import annotations

from nucleo.leitor_s2k import ler_tabelas

TEXTO = ('TABLE:  "FRAME SECTION ASSIGNMENTS"\r\n'
         '   Frame=1   AnalSect="Seção Ú"   MatProp=Default\r\n'
         '\r\nTABLE:  "GROUPS 1 - DEFINITIONS"\r\n'
         '   GroupName="Cobertura ação"\r\n')


def test_ansi_windows_1252(tmp_path):
    arq = tmp_path / "ansi.$2k"
    arq.write_bytes(TEXTO.encode("cp1252"))
    T = ler_tabelas(arq)
    assert T["FRAME SECTION ASSIGNMENTS"][0]["AnalSect"] == "Seção Ú"
    assert T["GROUPS 1 - DEFINITIONS"][0]["GroupName"] == "Cobertura ação"


def test_utf8_com_bom_primeira_tabela(tmp_path):
    arq = tmp_path / "bom.$2k"
    arq.write_bytes(TEXTO.encode("utf-8-sig"))
    T = ler_tabelas(arq)
    assert list(T) == ["FRAME SECTION ASSIGNMENTS", "GROUPS 1 - DEFINITIONS"]
    assert T["FRAME SECTION ASSIGNMENTS"][0]["AnalSect"] == "Seção Ú"


def test_utf8_sem_bom_igual(tmp_path):
    a, b = tmp_path / "u.$2k", tmp_path / "b.$2k"
    a.write_bytes(TEXTO.encode("utf-8"))
    b.write_bytes(TEXTO.encode("utf-8-sig"))
    assert ler_tabelas(a) == ler_tabelas(b)


def test_table_sem_aspas(tmp_path):
    arq = tmp_path / "sem.$2k"
    arq.write_text("TABLE:  JOINT COORDINATES\n   Joint=1   XorR=0   Y=0   Z=0\n", encoding="utf-8")
    assert ler_tabelas(arq)["JOINT COORDINATES"][0]["Joint"] == 1.0
