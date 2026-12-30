"""Casca 4 (6): verificação em CASCAS no galpão b (28 tubos de 2 mm → 35 mil cascas) parava em MemoryError mesmo com
3,9 GB. Três causas, cada uma com o seu teste aqui (pórtico simples, mesmas contas, só o que mudou):

1. casca_esforcos: cada combinação guardava a sua cópia das K dos elementos (+164 MB por combinação) → agora a K
   fica NA MALHA e o mapa de todas as combinações aponta para o MESMO array;
2. KL pela flambagem global (normas/kl_global): rodava a flambagem das CASCAS (modos locais das paredes, 210 mil
   GDL) → o λ do KL é o da flambagem do modelo em BARRAS (Projeto sombra), igual ao do modo Barras; o fundo
   (flambagem_fundo.faltam) não roda flambagem em cascas;
3. rodar_varias: as threads montavam a K das cascas ao mesmo tempo → a 1ª combinação roda sozinha antes delas."""
import threading
import time

import numpy as np

from testes.test_casca_esforcos_norma import _portico, _proj


def _modelo(modo, kl=False):
    from nucleo import casca_config as CC
    from nucleo.edicao.combinacoes import definir_combinacao
    m, fs = _portico()
    definir_combinacao(m, "C2", [("DEAD", 1.4)])
    if kl:
        m.verificacao["KLGlobal"] = "Yes"
    CC.definir_modelo(m, modo)
    return m, fs


def test_k_dos_elementos_compartilhada_entre_combinacoes(tmp_path):
    from nucleo.saida_sap import esforcos_colunas
    m, fs = _modelo("cascas")
    pj = _proj(m, tmp_path, "k")
    for c in ("DEAD", "C2"):
        esforcos_colunas(pj.sap, pj.mapa(c), pj.rodar(c, "1a", "interno").final)
    a, b = pj.mapa("DEAD")["casca_barras"], pj.mapa("C2")["casca_barras"]
    for f in fs:
        assert a[f]["_K"] is b[f]["_K"], f


def test_sem_memoria_para_guardar_as_k_mesmos_esforcos(tmp_path, monkeypatch):
    """Galpão b em cascas no teto de 1,5 GB: a LU da 1ª ordem ainda ocupava a memória e guardar as K de todas as
    barras (_k_todas) dava MemoryError na verificação. Agora as que não cabem saem barra a barra, sem guardar."""
    from nucleo import areas_lote
    from nucleo.saida_sap import esforcos_colunas
    m, fs = _modelo("cascas")
    pj = _proj(m, tmp_path, "ref")
    ref = esforcos_colunas(pj.sap, pj.mapa("DEAD"), pj.rodar("DEAD", "1a", "interno").final)[1]
    pj2 = _proj(m, tmp_path, "sem")
    r = pj2.rodar("DEAD", "1a", "interno")
    cb = pj2.mapa("DEAD")["casca_barras"]
    um = max(len(cb[f]["el"]) for f in fs)
    original = areas_lote.k_cascas_modelo

    def k(geo, cascas, *a, **kw):                            # só cabe uma barra por vez
        if len(cascas) > um:
            raise MemoryError
        return original(geo, cascas, *a, **kw)
    monkeypatch.setattr(areas_lote, "k_cascas_modelo", k)
    out = esforcos_colunas(pj2.sap, pj2.mapa("DEAD"), r.final)[1]
    for c in ref:
        assert np.allclose(np.asarray(out[c], float), np.asarray(ref[c], float), rtol=1e-9, atol=1e-9), c
    assert not any("_K" in cb[f] for f in fs)                # nada guardado


def test_kl_global_em_cascas_usa_a_flambagem_das_barras(tmp_path):
    from nucleo.normas.kl_global import lambdas
    pb = _proj(_modelo("barras", kl=True)[0], tmp_path, "kb")
    pc = _proj(_modelo("cascas", kl=True)[0], tmp_path, "kc")
    lb, _ = lambdas(pb, ["DEAD"])
    lc, _ = lambdas(pc, ["DEAD"])
    def num(v):                                              # λ (float) ou Partes (λ por parte)
        return np.asarray(getattr(v, "lambdas", v), float)
    assert np.allclose(num(lc["DEAD"]), num(lb["DEAD"]), rtol=1e-9), (lc, lb)
    assert ("DEAD", "flamb") not in pc.rodadas               # nada de flambagem das cascas no projeto


def test_flambagem_de_fundo_nao_roda_em_cascas(tmp_path):
    from nucleo.flambagem_fundo import faltam
    pb = _proj(_modelo("barras", kl=True)[0], tmp_path, "fb")
    pc = _proj(_modelo("cascas", kl=True)[0], tmp_path, "fc")
    assert faltam(pb)                                        # em barras continua pedindo
    assert faltam(pc) == []


def test_primeira_combinacao_roda_sozinha_em_cascas(tmp_path, monkeypatch):
    from nucleo import paralelo as PA
    from nucleo import projeto_rodadas as PR
    from nucleo import superposicao
    pj = _proj(_modelo("cascas")[0], tmp_path, "p")
    monkeypatch.setattr(superposicao, "rodar", lambda *a, **k: {})
    monkeypatch.setattr(PA, "trabalhadores", lambda *a, **k: 2)
    monkeypatch.setattr(PR, "em_paralelo", lambda *a: True)
    ev, trava = [], threading.Lock()

    def rodar(c, analise, motor):
        with trava:
            ev.append(("ini", c))
        time.sleep(0.05)
        with trava:
            ev.append(("fim", c))
        return c
    monkeypatch.setattr(pj, "rodar", rodar)
    monkeypatch.setattr(pj, "_seguro", lambda c: c)
    out = PR._rodar_varias(pj, ["DEAD", "C2", "C3"], "1a", "interno", None)
    assert out == ["DEAD", "C2", "C3"]
    assert ev[:2] == [("ini", "DEAD"), ("fim", "DEAD")], ev  # a 1ª sozinha; as outras depois, nas threads
    assert {c for _, c in ev[2:]} == {"C2", "C3"}


def test_em_barras_as_threads_comecam_juntas(tmp_path):
    from nucleo import projeto_rodadas as PR
    pj = _proj(_modelo("barras")[0], tmp_path, "pb")
    assert not PR._primeira_sozinha(pj, "interno", "1a")      # modo Barras: nada muda
    pc = _proj(_modelo("cascas")[0], tmp_path, "pc")
    assert PR._primeira_sozinha(pc, "interno", "1a")
    assert not PR._primeira_sozinha(pc, "interno", "flamb")
