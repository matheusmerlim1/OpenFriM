"""Erros-37: momentos de barra (FRAME LOADS - POINT/DISTRIBUTED com Type=Moment) eram IGNORADOS na leitura (com
aviso) — o modelo de testes/bateria_sap_erros37 "momento" dava 100 % de diferença nos giros e reações.

1. Momento concentrado (eixos locais 1/2/3 e globais Y/Z, várias posições) → Padrao.momentos: o corte da barra no
   ponto e o momento no nó dele (nucleo/sap/mastan_cargas, malha_leve). Reações, deslocamentos e esforços nas pontas
   = SAP2000 26 a 3e-4. O exportador grava (Type=Moment) e a edição (partir, remover, emendar) leva junto.
2. Momento distribuído → forças de mesmo trabalho (flexão) e momentos concentrados de torção (nucleo/sap/
   momento_distribuido): reações, deslocamentos, P, T, M2 e M3 a 1,2 %; o cortante dentro do trecho carregado
   difere pelo próprio momento por comprimento (aviso na leitura).
3. Sem mudança (cobertura nova): mola parcial em barra inclinada e caso com vários padrões e fatores = SAP2000.
Valores em erros37_sap.json."""
import json
import tempfile
from pathlib import Path

import numpy as np

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros37_sap.json").read_text(encoding="utf-8"))


def _of(arq, pasta, c="C1"):
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(str(arq), Path(pasta) / "of")
    r = pj.rodar(c, "1a", "interno")
    mp, res = pj.mapa(c), r.final
    nj, nb = pj.sap.nome_junta, pj.sap.nome_barra
    out = {"avisos": list(pj.sap.avisos), "pontas": {},
           "reacoes": {nj(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                       for x in tabela_reacoes(pj.sap, mp, res, c)},
           "desloc": {nj(x["Joint"]): [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
                      for x in tabela_deslocamentos(pj.sap, mp, res, c)}}
    for x in tabela_esforcos(pj.sap, mp, res, c):
        v = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
        e = out["pontas"].setdefault(nb(x["Frame"]), [v, v])
        e[1] = v
    return out


def test_momento_concentrado_igual_ao_sap():
    from testes.bateria_sap_erros37 import momento_s2k
    with tempfile.TemporaryDirectory() as t:
        of = _of(momento_s2k(t, SAP["momento"]), t)
    assert not any("momento" in a for a in of["avisos"]), of["avisos"]
    d = diferencas(of, SAP["momento"])
    assert d and max(v for v, _ in d.values()) < 1e-3, d


def test_momento_distribuido_flexao_e_torcao():
    from testes.bateria_sap_erros37 import momento_s2k
    with tempfile.TemporaryDirectory() as t:
        of = _of(momento_s2k(t, SAP["momento_dist"]), t)
    assert any("momento distribuído" in a for a in of["avisos"])
    d = diferencas(of, SAP["momento_dist"])
    fora = {k: v for k, v in d.items() if k not in ("pontas.V2", "pontas.V3")}
    assert max(v for v, _ in fora.values()) < 1.5e-2, fora
    assert max(v for k, (v, _) in d.items() if not k.startswith("desloc.R")) < 1.5, d   # V2: m(x) = 1 kN


def test_momento_concentrado_exporta_e_edicao():
    from nucleo.conversor_sap import CargaPonto
    from nucleo.edicao import nos_barras as NB
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros37 import momento_base
    m = momento_base()
    m.padroes["P"].momentos.append(CargaPonto(2, np.array([0.0, 1.0, 0.0]), 1500.0, 4.0e6))
    with tempfile.TemporaryDirectory() as t:
        m2 = ler_sap(escrever_s2k(m, Path(t) / "m.$2k", limpo=True))
    c = m2.padroes["P"].momentos
    assert len(c) == 1 and c[0].barra == 2 and abs(c[0].dist - 1500.0) < 1e-6 and abs(c[0].P - 4.0e6) < 1e-3
    assert np.allclose(c[0].direcao, [0, 1, 0]) and not m2.padroes["P"].pontos
    novas = NB.dividir_barra(m2, 2, 4)               # 4 × 1500 mm: o momento a 1500 mm vai à ponta da 2ª
    assert [(x.barra, x.dist) for x in m2.padroes["P"].momentos] == [(novas[1], 0.0)]
    NB.remover_barra(m2, m2.padroes["P"].momentos[0].barra)
    assert m2.padroes["P"].momentos == []


def test_mola_parcial_inclinada_igual_ao_sap():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import mola_incl
    with tempfile.TemporaryDirectory() as t:
        d = diferencas(_of(escrever_s2k(mola_incl(), Path(t) / "m.$2k", limpo=True), t), SAP["mola_incl"])
    assert d and max(v for v, _ in d.values()) < 1e-4, d


def test_caso_com_varios_padroes_igual_ao_sap():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import casos
    with tempfile.TemporaryDirectory() as t:
        d = diferencas(_of(escrever_s2k(casos(), Path(t) / "m.$2k", limpo=True), t), SAP["casos"]["C1"])
    assert d and max(v for v, _ in d.values()) < 1e-4, d
