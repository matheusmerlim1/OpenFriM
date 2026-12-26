"""Erros-10 (25/dez): barra redonda MACIÇA no .$2k para o SAP2000.

O degrau da escada marinheiro (RD22), o cabo e a linga são barras maciças guardadas como Pipe com tw = Ø/2. O .$2k
levava "Shape=Pipe t3=22 tw=11": o SAP2000 recusa ("For pipes t3 must be greater than 2 * tw; record skipped"), abre o
log de importação (janela modal) e põe as barras na seção padrão dele ("Frame section RD22 is not defined; default
section assumed") — toda comparação com esse modelo saía errada. Agora vai como Circle (t3 = Ø) com os modificadores
que levam o círculo do SAP2000 às propriedades do programa; o .$2k do próprio programa volta igual.
Aqui também: nenhum modelo pronto gera seção que o SAP2000 recusa (as regras de dimensão do log de importação)."""
import re

import pytest

from nucleo import modelos_prontos as MP
from nucleo.edicao.exportar_sap import escrever_s2k, secao_para_sap


def _secoes_s2k(arq):
    txt = arq.read_text(encoding="utf-8")
    bloco = txt.split('TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"')[1].split("TABLE:")[0]
    out = {}
    for ln in bloco.strip().splitlines():
        d = dict(re.findall(r"(\w+)=(\S+)", ln))
        out[d["SectionName"]] = d
    return out


def recusadas(secs: dict) -> list[str]:
    """Seções que o SAP2000 26 recusa na importação (regras de dimensão do Access Database Import Log)."""
    ruins = []
    for nome, d in secs.items():
        f = {k: float(v) for k, v in d.items() if re.fullmatch(r"-?[\d.]+(e[-+]?\d+)?", v)}
        forma, t3, t2, tf, tw = d.get("Shape"), f.get("t3", 0), f.get("t2", 0), f.get("tf", 0), f.get("tw", 0)
        if (forma == "Pipe" and not t3 > 2 * tw) or (forma == "Box/Tube" and not (t3 > 2 * tf and t2 > 2 * tw)) or \
                (forma in ("Channel", "I/Wide Flange") and not (t3 > 2 * tf and t2 > tw)):
            ruins.append(nome)
    return ruins


def _marinheiro():
    m = MP.gerar("marinheiro", {"altura": 6.0, "passo": 0.3, "largura": 0.45, "suportes": 2.0})
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [(p, 1.0) for p in m.padroes]}
    return m


def test_degrau_de_marinheiro_vai_como_circulo(tmp_path):
    m = _marinheiro()
    rd = next(k for k, s in m.secoes.items() if s.get("Shape") == "Pipe" and 2 * s["tw"] >= s["t3"])
    secs = _secoes_s2k(escrever_s2k(m, tmp_path / "m.$2k", limpo=True))
    assert secs[rd]["Shape"] == "Circle" and "tw" not in secs[rd] and float(secs[rd]["t3"]) == m.secoes[rd]["t3"]
    assert recusadas(secs) == []
    x = secao_para_sap(rd, m.secoes[rd])                     # círculo do SAP2000 × modificadores = o do programa
    for mod, k in (("AMod", "Area"), ("I3Mod", "I33"), ("JMod", "TorsConst"), ("A2Mod", "AS2")):
        assert float(x[k]) * float(x.get(mod, 1.0)) == pytest.approx(m.secoes[rd][k], rel=1e-9), k


def test_ida_e_volta_pelo_programa_igual(tmp_path):
    from nucleo.projeto import Projeto
    from testes import bateria_sap_util as BU
    m = _marinheiro()
    escrever_s2k(m, tmp_path / "p.$2k")
    lido = Projeto.abrir(str(tmp_path / "p.$2k"), tmp_path / "t").sap
    for k, s in m.secoes.items():
        assert lido.secoes[k]["Shape"] == s["Shape"]
        for q in ("Area", "I33", "I22", "TorsConst", "AS2", "AS3"):
            assert float(lido.secoes[k][q]) == pytest.approx(float(s[q]), rel=1e-9), (k, q)
    a = BU.resultados_of(m, tmp_path / "a")
    b = BU.resultados_of(lido, tmp_path / "b")
    chave, dif, onde = BU.pior(a, b)
    assert dif < 1e-9, f"{chave} {dif} em {onde}"


@pytest.mark.parametrize("chave", [mo.chave for mo in MP.MODELOS])
def test_modelos_prontos_sem_secao_recusada(tmp_path, chave):
    m = MP.gerar(chave)
    if m is None:                                            # "em branco": sem modelo
        return
    assert recusadas(_secoes_s2k(escrever_s2k(m, tmp_path / "m.$2k", limpo=True))) == []
