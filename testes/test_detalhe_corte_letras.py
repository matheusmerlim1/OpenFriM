"""Rodada 7 (29/dez, folhas do galpão): dois "CORTE A-A" na mesma folha (do detalhe A e do detalhe C), a marca do
corte "A" do detalhe C em cima do símbolo de solda "TÍP. 5" e a planta empurrada para longe pelo rótulo comprido do
chumbador. Agora cada corte tem letra única (fora das letras dos detalhes), a marca fica onde não há texto/solda e o
rótulo comprido quebra em 2 linhas."""
from nucleo.detalhe import bases_anotar as BAN, conferir_textos as CTX, estado as E
from testes.detalhe_completo import detalhar
from testes.detalhe_modelos_tipicos import galpao
from testes.test_detalhe_base_tipica import _com_chumbadores


def _dois_tipos():
    m = _com_chumbadores(galpao(), "ressalto")
    for k, j in enumerate(sorted(m.chumbadores, key=str)):
        if k % 2:
            m.chumbadores[j] = dict(m.chumbadores[j], bx=300.0, by=300.0, n=4, sx=150.0, sy=150.0)
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    d, _e = detalhar(m, est)
    return d


def test_cada_corte_com_letra_unica_e_marca_livre():
    d = _dois_tipos()
    vs = [v for fo in d.folhas for v in fo.vistas]
    bases = [v for v in vs if v.id.split("/")[-1].startswith("base:")]
    assert len(bases) >= 2
    dets = {v.titulo.split()[1] for v in vs if v.titulo.startswith("DETALHE")}
    cortes = []
    for v in bases:
        tit = [c["texto"] for c in v.cotas if c["id"].endswith(":pa:tit")][0]
        L = tit.split()[-1].split("-")[0]
        cortes.append(L)
        marca = [p[4] for c in v.cotas if c["id"].endswith(":pa:marca") for p in c["prims"] if p[0] == "t"]
        assert set(marca) == {L}
    assert len(set(cortes)) == len(cortes)
    assert not set(cortes) & dets
    assert CTX.texto_sobre_texto(d) == []


def test_rotulo_comprido_quebra_em_duas_linhas():
    t = "CH: 4× Chumbador 5/8\" F1554-36 — hef 400 — soldado L 100"
    q = BAN.quebrar(t)
    assert q.count("\n") == 1 and max(len(s) for s in q.split("\n")) < len(t) * 0.7
    assert BAN.quebrar("Laje de concreto e = 150") == "Laje de concreto e = 150"
