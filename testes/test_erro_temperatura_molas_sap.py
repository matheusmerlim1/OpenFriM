"""Erros 16 (1): gradiente de temperatura, mola na ponta da barra no solver interno, deformação imposta no OpenSees e
recalque em GDL com mola — como o SAP2000 26. Antes:
- o gradiente (FRAME LOADS - TEMPERATURE, Type = Gradient2/Gradient3) era ignorado com aviso;
- o solver interno recusava a ligação semirrígida (Partial Fixity: "troque o motor para OpenSees");
- o OpenSees recusava qualquer deformação imposta ("use o solver interno") — com mola + temperatura, nenhum motor;
- o recalque num GDL com mola era ignorado com aviso (o SAP2000 o aplica pela mola).

Pórtico 6 × 4 m de test_erro_molas_temperatura_sap (W200X35.9/W200X26.6, α = 1,17·10⁻⁵); valores do SAP2000 26
(instância própria oculta, barras inteiras; cargas pela OAPI) em erro_temperatura_molas_sap.json. Aqui o modelo leva
as cargas pelo próprio programa (Padrao.curvaturas, deformacoes, recalques) e passa pelo .$2k gravado e relido."""
import json
from pathlib import Path

import pytest

from testes.bateria_sap_util import diferencas
from testes.test_erro_molas_temperatura_sap import portico

SAP = json.loads(Path(__file__).with_name("erro_temperatura_molas_sap.json").read_text(encoding="utf-8"))
ALFA = 1.17e-5


def _modelo(nome):
    m, b, v = portico()
    if nome == "gradiente":
        m.padroes["TEMP"].curvaturas = [(v, ALFA * 0.2, 0.0), (1, 0.0, ALFA * 0.1), (2, ALFA * -0.15, 0.0)]
    elif nome == "mola_ext_temp":
        m.barras[v]["rel_j"] = ["M3J"]
        m.barras[v]["mola"] = {"M3J": 2e9}
        m.padroes["TEMP"].deformacoes = [(v, ALFA * 40.0)]
        m.padroes["TEMP"].curvaturas = [(v, ALFA * 0.2, 0.0)]
    else:
        m.restricoes[b] = (True, True, False, True, False, True)
        m.molas_no[b] = [0.0, 0.0, 5000.0, 0.0, 5e9, 0.0]
        m.padroes["REC"].recalques[0] = (b, m.padroes["REC"].recalques[0][1] + [0, 0, 0, 0, 0.002, 0])
    return m


def _of(nome, pasta, combo, motor) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(str(escrever_s2k(_modelo(nome), Path(pasta) / f"{nome}.$2k", limpo=True)), Path(pasta) / "t")
    r = pj.rodar(combo, "1a", motor)
    mp, res, nj, nb = pj.mapa(combo), r.final, pj.sap.nome_junta, pj.sap.nome_barra
    out = {"reacoes": {nj(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                       for x in tabela_reacoes(pj.sap, mp, res, combo)},
           "desloc": {nj(x["Joint"]): [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
                      for x in tabela_deslocamentos(pj.sap, mp, res, combo)}, "pontas": {}, "avisos": pj.sap.avisos}
    for x in tabela_esforcos(pj.sap, mp, res, combo):
        e = out["pontas"].setdefault(nb(x["Frame"]), [None, None])
        e[1] = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
        e[0] = e[0] or e[1]
    return out


CASOS = [("gradiente", "C3"), ("mola_ext_temp", "C1"), ("mola_ext_temp", "C2"), ("mola_ext_temp", "C3"),
         ("recalque_mola", "C1"), ("recalque_mola", "C2")]


@pytest.mark.parametrize("nome,combo", CASOS)
def test_interno_igual_ao_sap(tmp_path, nome, combo):
    of = _of(nome, tmp_path, combo, "interno")
    assert not of["avisos"], of["avisos"]
    d = diferencas(of, SAP[nome][combo])
    assert {"reacoes.F1", "desloc.U3", "pontas.M3"} <= set(d)
    assert max(v[0] for v in d.values()) <= 1e-3, d


@pytest.mark.parametrize("nome,combo", [("gradiente", "C3"), ("mola_ext_temp", "C1"), ("mola_ext_temp", "C2"),
                                        ("recalque_mola", "C2")])
def test_opensees_igual_ao_sap(tmp_path, nome, combo):
    from nucleo import opensees as O
    if not O.OPENSEES.exists():
        pytest.skip("OpenSees.exe não instalado")
    d = diferencas(_of(nome, tmp_path, combo, "opensees"), SAP[nome][combo])
    assert max(v[0] for v in d.values()) <= 1e-3, d


def test_opensees_recusa_temperatura_na_barra_com_mola(tmp_path):
    """A carga equivalente iria no nó da estrutura, não no nó auxiliar da mola: recusa e indica o interno."""
    from nucleo import opensees as O
    if not O.OPENSEES.exists():
        pytest.skip("OpenSees.exe não instalado")
    with pytest.raises(ValueError, match="solver interno"):
        _of("mola_ext_temp", tmp_path, "C3", "opensees")


def test_gradiente_lido_e_gravado(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    arq = escrever_s2k(_modelo("gradiente"), tmp_path / "g.$2k", limpo=True)
    txt = arq.read_text(encoding="utf-8")
    assert "Type=Gradient2" in txt and "TempGrad3=0.1" in txt
    m = ler_sap(arq)
    assert sorted(m.padroes["TEMP"].curvaturas) == [(1, 0.0, pytest.approx(ALFA * 0.1)), (2, pytest.approx(ALFA * -0.15), 0.0),
                                            (3, pytest.approx(ALFA * 0.2), 0.0)]
    assert not m.avisos


def test_recalque_na_mola_lido_sem_aviso(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = ler_sap(escrever_s2k(_modelo("recalque_mola"), tmp_path / "r.$2k", limpo=True))
    (j, U), = m.padroes["REC"].recalques
    assert j == 2 and list(U) == [0.0, 0.0, -10.0, 0.0, 0.002, 0.0]
    assert not any("recalque" in a for a in m.avisos)


def test_mola_na_ponta_2a_ordem_e_flambagem_iguais_ao_opensees(tmp_path):
    """A rigidez geométrica da barra com mola (q = T·u da condensação) — interno × OpenSees (zeroLength)."""
    import numpy as np
    from nucleo import opensees as O
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    if not O.OPENSEES.exists():
        pytest.skip("OpenSees.exe não instalado")
    arq = escrever_s2k(_modelo("mola_ext_temp"), tmp_path / "m.$2k", limpo=True)
    r = {}
    for mo in ("interno", "opensees"):
        pj = Projeto.abrir(str(arq), tmp_path / mo)
        r[mo] = (pj.rodar("C1", "2a", mo).final.desloc, [x for x, _ in pj.rodar("C1", "flamb", mo).modos][:3])
    assert np.abs(r["interno"][0] - r["opensees"][0]).max() <= 1e-4 * np.abs(r["opensees"][0]).max()
    assert r["interno"][1] == pytest.approx(r["opensees"][1], rel=1e-4)
    assert r["interno"][1][0] == pytest.approx(59.27, rel=1e-3)
