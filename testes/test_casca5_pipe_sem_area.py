"""Casca-5: seção Pipe no .$2k só com t3/tw (sem Area, I, S…) quebrava a análise (KeyError 'Area' no peso próprio,
nucleo/sap/mastan_cargas._pesos_barras). O SAP2000 calcula as propriedades pelas dimensões: a leitura também."""
import re

import pytest


def test_pipe_so_com_diametro_e_parede(tmp_path):
    from nucleo import modelador as MD
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.edicao.secoes import secao_parametrica, tubo_exato
    from nucleo.projeto import Projeto
    m = MD.novo_modelo()
    m.secoes["TUBO"] = secao_parametrica("TUBO", "Pipe", "A36", 88.9, tw=5.49)
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 0, 0, 3000)
    MD.adicionar_barra(m, a, b, "TUBO")
    MD.definir_apoio(m, a, (True,) * 6)
    p = escrever_s2k(m, tmp_path / "t.$2k")
    txt = p.read_text(encoding="utf-8", errors="replace")
    linhas = []
    for ln in txt.splitlines():
        if "SectionName=TUBO" in ln and "Shape=Pipe" in ln:
            ln = re.sub(r"\s+(Area|I33|I22|I23|TorsConst|AS2|AS3|S33\w*|S22\w*|Z33|Z22|R33|R22)=\S+", "", ln)
        linhas.append(ln)
    p.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    sec = [ln for ln in linhas if "SectionName=TUBO" in ln and "Shape=Pipe" in ln]
    assert sec and all("Area=" not in ln for ln in sec)
    pj = Projeto.abrir(p, tmp_path / "t")
    e = tubo_exato(88.9, 5.49)
    assert pj.sap.secoes["TUBO"]["Area"] == pytest.approx(e["A"])
    r = pj.rodar("DEAD", "1a", "interno")                  # antes: KeyError 'Area'
    assert r.final is not None
