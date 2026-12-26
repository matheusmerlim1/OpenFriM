"""Erros 17 (1): barra com mola na ponta (Partial Fixity) e deformação imposta / carga linear no OpenSees.

No OpenSees a barra com mola termina num nó auxiliar ligado ao nó da estrutura por um zeroLength
(nucleo/opensees_molas). As forças nodais equivalentes da temperatura (ΔT e gradiente) e da parte Δw da carga linear
iam para o nó da ESTRUTURA — o momento de engaste não passava pela mola. Por isso a temperatura numa barra com mola era
recusada ("use o solver interno"), também no lote (nucleo/opensees_lote), e a carga trapezoidal ficava com um erro
pequeno (1,6·10⁻⁵ com a malha de 500 mm). Agora a parte da ponta com mola vai no nó auxiliar (opensees.linhas_aux;
opensees.tcl(info=…) dá os nós ao lote).

Valores do SAP2000 26 (instância própria oculta) em erro_mola_temperatura_opensees_sap.json: pórtico de
test_erro_molas_temperatura_sap com mola M3J = 3·10⁸ N·mm/rad na viga; C1 = trapezoidal + carga concentrada,
C3 = ΔT 30 °C + Gradient2 0,15 °C/mm."""
import json
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erro_mola_temperatura_opensees_sap.json").read_text(encoding="utf-8"))
ALFA = 1.17e-5


def _sem_opensees():
    from nucleo import opensees as O
    if not O.OPENSEES.exists():
        pytest.skip("OpenSees.exe não instalado")


def modelo():
    from nucleo.conversor_sap import CargaBarra, CargaPonto
    from testes import bateria_sap_modelos as M
    from testes.test_erro_molas_temperatura_sap import portico
    m, _, v = portico()
    m.barras[v]["rel_j"] = ["M3J"]
    m.barras[v]["mola"] = {"M3J": 3e8}
    p = m.padroes["P"]
    p.barras.clear()
    p.nos.clear()
    p.barras.append(CargaBarra(v, np.asarray(M.BAIXO, float), [(0.0, 6000.0, 2.0, 12.0)]))
    p.pontos.append(CargaPonto(v, M.BAIXO, 1500.0, 20000.0))
    m.padroes["TEMP"].deformacoes = [(v, ALFA * 30.0)]
    m.padroes["TEMP"].curvaturas = [(v, ALFA * 0.15, 0.0)]
    m.combos["C4"] = {"tipo": "Linear Add", "casos": [("TEMP", -2.0)]}    # = −2·C3 (lote: mesma malha do C3)
    return m


def _projeto(pasta):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    return Projeto.abrir(str(escrever_s2k(modelo(), Path(pasta) / "mt.$2k", limpo=True)), Path(pasta) / "t")


def _tabelas(pj, combo, r) -> dict:
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    mp, res, nj, nb = pj.mapa(combo), r.final, pj.sap.nome_junta, pj.sap.nome_barra
    out = {"reacoes": {nj(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                       for x in tabela_reacoes(pj.sap, mp, res, combo)},
           "desloc": {nj(x["Joint"]): [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
                      for x in tabela_deslocamentos(pj.sap, mp, res, combo)}, "pontas": {}}
    for x in tabela_esforcos(pj.sap, mp, res, combo):
        e = out["pontas"].setdefault(nb(x["Frame"]), [None, None])
        e[1] = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
        e[0] = e[0] or e[1]
    return out


@pytest.mark.parametrize("motor", ["interno", "opensees"])
@pytest.mark.parametrize("combo", ["C1", "C3"])
def test_igual_ao_sap(tmp_path, combo, motor):
    if motor == "opensees":
        _sem_opensees()
    pj = _projeto(tmp_path)
    assert not pj.sap.avisos, pj.sap.avisos
    d = diferencas(_tabelas(pj, combo, pj.rodar(combo, "1a", motor)), SAP[combo])
    assert {"reacoes.F1", "desloc.U3", "pontas.M3"} <= set(d)
    assert max(v[0] for v in d.values()) <= 1e-5, d


def test_lote_com_mola_e_temperatura(tmp_path, monkeypatch):
    """As combinações vão juntas num processo (nucleo/opensees_lote) e saem como as do SAP2000 (C4 = −2·C3)."""
    _sem_opensees()
    from nucleo import opensees_lote as OL
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    grupos = []
    orig = OL.rodar_grupo
    monkeypatch.setattr(OL, "rodar_grupo", lambda g, *x, **k: grupos.append(len(g)) or orig(g, *x, **k))
    pj = _projeto(tmp_path)
    rs = pj.rodar_varias(["C3", "C4"], "1a", "opensees")
    assert grupos == [2]
    for c, r, f in zip(["C3", "C4"], rs, (1.0, -2.0)):
        assert not isinstance(r, Exception), r
        sap = {k: {j: (np.asarray(v, float) * f).tolist() for j, v in SAP["C3"][k].items()} for k in SAP["C3"]}
        d = diferencas(_tabelas(pj, c, r), sap)
        assert max(v[0] for v in d.values()) <= 1e-5, (c, d)


def test_carga_no_no_auxiliar_da_mola(tmp_path):
    """No script, a ponta j da viga (mola) recebe a carga equivalente no nó auxiliar, e o padrão do lote é o mesmo."""
    from nucleo import opensees as O, opensees_lote as OL
    from nucleo.opensees_molas import BASE
    pj = _projeto(tmp_path)
    leve, _ = pj._entrada("C3")
    info: dict = {}
    _, pad, _ = OL.partes(O.tcl(leve.modelo(), "1a", tmp_path / "x.out", info=info))
    assert len(info["aux"]) == 1
    aux = [x for x in pad if x.startswith("  load ") and int(x.split()[1]) > BASE]
    assert len(aux) == 1 and int(aux[0].split()[1]) == next(iter(info["aux"].values()))
    assert OL.leve_padrao(leve, info["aux"]) == pad
    assert OL.leve_padrao(leve) == pad                   # sem os nós: os mesmos que o script dá


def test_sem_nos_auxiliares_continua_recusando(tmp_path):
    """Quem chama sem o mapa dos nós auxiliares (aux = None) não pode pôr a carga no nó da estrutura."""
    from nucleo import temperatura_barra as TB
    mod = _projeto(tmp_path)._entrada("C3")[0].modelo()
    with pytest.raises(ValueError, match="solver interno"):
        TB.nodais_equivalentes(mod)
    F, f = TB.nodais_equivalentes(mod, aux=(paux := {}))
    assert len(paux) == 1 and f.any()
