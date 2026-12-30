"""Leitura do .$2k mais rápida (17/dez): as tabelas lidas são iguais às do leitor antigo (cópia abaixo)."""
from __future__ import annotations

import math
from pathlib import Path

import pytest

from nucleo import leitor_s2k as L
from nucleo.modelador import escrever_s2k
from testes.modelos_grandes import andaime_solto, portico_misto


def _antigo(caminho):
    """ler_tabelas antes da otimização (finditer + _valor em todo campo)."""
    texto = Path(caminho).read_text(encoding="utf-8", errors="replace")
    tabelas, atual, pendente = {}, None, ""
    for linha in texto.splitlines():
        if linha.startswith("TABLE:"):
            atual = linha.split('"')[1]
            tabelas.setdefault(atual, [])
            continue
        if atual is None:
            continue
        s = linha.rstrip()
        if s.endswith(" _"):
            pendente += s[:-2] + " "
            continue
        s = pendente + s
        pendente = ""
        if not s.strip():
            continue
        reg = {m.group(1): L._valor(m.group(2)) for m in L._PAR.finditer(s)}
        if reg:
            tabelas[atual].append(reg)
    return tabelas


def _iguais(a, b):
    if a.keys() != b.keys():
        return False
    for k in a:
        if len(a[k]) != len(b[k]):
            return False
        for ra, rb in zip(a[k], b[k]):
            if ra.keys() != rb.keys():
                return False
            for c in ra:
                x, y = ra[c], rb[c]
                if type(x) is not type(y):
                    return False
                if isinstance(x, float) and math.isnan(x) and math.isnan(y):
                    continue
                if x != y:
                    return False
    return True


CASOS = '''Arquivo de teste
TABLE:  "X"
   A=1   B=1,5   C="texto com espaço"   D=""   E=Yes   F=-2.5E-3   G=nan   H=inf   I=1_0   J="   K=1,2,3
   A=2   B=3.25 _
     C="continua"   D=-0   E="1,5"   F=1e400   G=.5   H=5.   I=+7   J=0x10   K=,
TABLE:  "Y"

   Nome="a=b"   Valor=12   Outro=abc"def
'''


def test_mesmas_tabelas_que_o_leitor_antigo(tmp_path):
    arq = tmp_path / "casos.$2k"
    arq.write_text(CASOS, encoding="utf-8")
    assert _iguais(L.ler_tabelas(arq, conferir=False), _antigo(arq))     # G=nan, H=inf: só o parser (tempo-64)
    from nucleo.sap.entrada_valida import ArquivoInvalido
    with pytest.raises(ArquivoInvalido):
        L.ler_tabelas(arq)                                                # na abertura normal: recusado
    for k, m in enumerate((andaime_solto(2, 1, 2, n_combos=3), portico_misto(True))):
        p = escrever_s2k(m, tmp_path / f"m{k}.$2k")
        assert _iguais(L.ler_tabelas(p), _antigo(p))


def test_numero_sem_virgula_nao_passa_pelo_valor_lento(tmp_path, monkeypatch):
    """Contagem de chamadas (não tempo): o caminho lento (_valor) só para texto e vírgula decimal."""
    n = {"lento": 0}
    orig = L._valor

    def lento(t):
        n["lento"] += 1
        return orig(t)
    monkeypatch.setattr(L, "_valor", lento)
    arq = tmp_path / "n.$2k"
    arq.write_text('TABLE:  "N"\n' + "".join(f"   A={k}   B={k}.5   C=\"x\"\n" for k in range(500)), encoding="utf-8")
    T = L.ler_tabelas(arq)
    assert len(T["N"]) == 500 and T["N"][3] == {"A": 3.0, "B": 3.5, "C": "x"}
    assert n["lento"] == 1                               # só o C (texto), e uma vez (mesmo texto nas 500 linhas)


def test_cada_texto_distinto_convertido_uma_vez(tmp_path, monkeypatch):
    """Memória dos campos (rodada 2 de tempo): nº de conversões = nº de textos distintos, não de campos."""
    n = {"conv": 0}
    orig = L._valor_rapido

    def conta(t):
        n["conv"] += 1
        return orig(t)
    monkeypatch.setattr(L, "_valor_rapido", conta)
    arq = tmp_path / "r.$2k"
    arq.write_text('TABLE:  "R"\n' + "".join(f"   J={k % 7}   S=\"W8\"   Z=0\n" for k in range(300)), encoding="utf-8")
    T = L.ler_tabelas(arq)
    assert len(T["R"]) == 300 and T["R"][9] == {"J": 2.0, "S": "W8", "Z": 0.0}
    assert n["conv"] == 7 + 1                              # J=0..6 (o "0" do Z é o mesmo texto) e "W8"
    assert _iguais(T, _antigo(arq))
