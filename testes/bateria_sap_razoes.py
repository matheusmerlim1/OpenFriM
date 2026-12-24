"""Modelos da bateria de RAZÕES OpenFriM × SAP2000 (r24; valores do SAP2000 26 em razoes_sap_valores.json):

- viga W200X26.6 biapoiada de 6 m (uma barra) com carga distribuída, momentos de extremidade e força axial de tração
  ou compressão — Cb com o pico entre os quartos, H1.2 (Cb × √(1 + 1,5·Pr/Pey)) e H1.3 (a/b) como o SAP2000;
- os pórticos da bateria (testes/bateria_sap_modelos.py) com o nome da seção = o do perfil: AISC (W200X26.6 → o
  SAP2000 lê da biblioteca AISC16M) e Gerdau (W200X26.6-GERDAU → o SAP2000 recalcula pelas dimensões e dimensiona
  com essas propriedades)."""
from __future__ import annotations

import numpy as np

from nucleo.edicao import nos_barras as NB
from nucleo.edicao.secoes import secao_catalogo
from testes import bateria_sap_modelos as BM
from testes.bateria_sap_modelos import Padrao, _combo, _dist


def viga(P: float = 0.0, Mj: float = 0.0, q: float = 5.0, Mi: float = 0.0):
    """Viga W200X26.6 de 6 m, apoio fixo em 1 e móvel em 2; P axial (N, + tração) e momento M2 nodal Mj na ponta 2 e
    Mi na ponta 1 (N·mm); q (N/mm) para baixo; sem peso próprio."""
    def f():
        m = BM._base(0.0)
        m.secoes["W200X26.6"] = dict(secao_catalogo("W200X26.6", "A36"), SectionName="W200X26.6")
        a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 6000, 0, 0)
        v = NB.adicionar_barra(m, a, b, "W200X26.6")
        m.restricoes[a] = (True, True, True, True, False, False)
        m.restricoes[b] = (False, True, True, False, False, False)
        p = Padrao("P", 0.0)
        p.barras.append(_dist(v, q, L=6000.0))
        p.nos.append((b, np.array([P, 0, 0, 0, Mj, 0])))
        if Mi:
            p.nos.append((a, np.array([0, 0, 0, 0, Mi, 0])))
        m.padroes["P"] = p
        _combo(m, [("P", 1.0)])
        return m
    return f


def com_perfis(fn, sufixo: str = ""):
    """O caso fn da bateria com cada seção chamada pelo perfil do catálogo (+ sufixo: "-GERDAU")."""
    def f():
        orig, nomes = BM._sec, {}

        def sec(m, nome, perfil):
            m.secoes[nome] = dict(secao_catalogo(perfil + sufixo, "A36"), SectionName=nome)
            nomes[nome] = perfil + sufixo
        BM._sec = sec
        try:
            m = fn()
        finally:
            BM._sec = orig
        for k, p in nomes.items():
            m.secoes[p] = dict(m.secoes.pop(k), SectionName=p)
        for b in m.barras.values():
            b["secao"] = nomes.get(b["secao"], b["secao"])
        return m
    return f


PP = dict(Mj=17.8193e6, q=8.2609, Mi=1.3082e6)        # diagrama do pórtico plano: pico entre os quartos
CASOS = {"q": viga(), "q_t20": viga(20000.0), "q_t60": viga(60000.0), "q_c20": viga(-20000.0),
         "q_c5": viga(-5000.0), "qm": viga(0, 20e6), "qm_t20": viga(20000.0, 20e6), "qm_c20": viga(-20000.0, 20e6),
         "mm": viga(0, 20e6, 0.0, 10e6), "mm_t20": viga(20000.0, 20e6, 0.0, 10e6),
         "pp": viga(0.0, **PP), "pp_c": viga(-4454.82, **PP), "pp_t": viga(4454.82, **PP)}
for _n in ("viga", "portico_plano", "portico_espacial", "combinacao", "inclinada"):
    CASOS[_n + "_aisc"] = com_perfis(BM.CASOS[_n])
    CASOS[_n + "_gerdau"] = com_perfis(BM.CASOS[_n], "-GERDAU")
