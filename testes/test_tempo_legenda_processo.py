"""Rodada 39 de tempo — escalas de cores do relatório desenhadas antes, num processo à parte
(nucleo/legenda_processo): os bytes do trabalhador são os do desenho aqui (formas diferentes, acentos, inglês), o
PNG gravado por legenda_png é o mesmo com e sem o processo, a escala pronta não é desenhada de novo aqui, e tudo
volta ao desenho local fora do bloco, com poucas análises ou com o trabalhador falhando."""
from concurrent.futures import Future

import pytest

from nucleo import idioma as I, legenda_cache as LC, legenda_processo as LP, pptx_analises as PA


def _leg(k: int, acima: bool = False, n: int = 16, notas: int = 2) -> dict:
    lo, hi = -10.0 * k, 37.5 + k
    return {"titulo": f"Esforço N{k}\n(kN)", "lo": lo, "hi": hi, "mapa": "jet" if k % 2 else "viridis",
            "n_cores": n, "notas": {lo + (hi - lo) * (i + 1) / (notas + 1): f"limite {i} = {i * 1.5:.2f}"
                                    for i in range(notas)},
            "minmax": (lo, hi), "acima": acima, "maxmin_txt": f"Máx.: {hi:.2f}\nMín.: {lo:.2f}"}


LEGS = [_leg(1), _leg(2, acima=True), _leg(3, n=8, notas=0), _leg(4, n=24, notas=5), _leg(5, acima=True, n=12)]


@pytest.fixture(autouse=True)
def _limpo(monkeypatch):
    LC._memo.clear()
    monkeypatch.setattr(LP, "MIN_ANALISES", 1)
    monkeypatch.setattr(LP, "ESPERA_S", 60.0)          # máquina carregada: o teste espera o trabalhador
    yield
    LC._memo.clear()


def _esperar_todas():
    import time
    for ch, f in list(LP._estado.get("fut", {}).items()):
        f.result(timeout=120)
        t = time.perf_counter()
        while ch not in LC._memo and time.perf_counter() - t < 10:   # a volta (_pronta) roda logo depois
            time.sleep(0.005)


def test_bytes_do_trabalhador_iguais_aos_daqui():
    locais = [PA.bytes_legenda(g) for g in LEGS]
    with LP.antecipadas(len(LEGS)) as ok:
        assert ok and LP.ativo()
        for g in LEGS:
            LP.antecipar(g)
        _esperar_todas()
        de_la = [LP.tomar(LC.chave(g, LP.ALTURA_PX))[0] for g in LEGS]
    assert de_la == locais
    assert not LP.ativo()


def test_no_idioma_do_programa():
    antes = I.atual()
    I.definir("en")
    try:
        locais = [PA.bytes_legenda(g) for g in LEGS[:2]]
        with LP.antecipadas(2):
            for g in LEGS[:2]:
                LP.antecipar(g)
            _esperar_todas()
            de_la = [LP.tomar(LC.chave(g, LP.ALTURA_PX))[0] for g in LEGS[:2]]
    finally:
        I.definir(antes)
    assert de_la == locais


def test_legenda_png_igual_e_sem_desenhar_aqui(tmp_path, monkeypatch):
    sem = []
    for k, g in enumerate(LEGS):
        sem.append(open(PA.legenda_png(g, tmp_path / f"a{k}.png"), "rb").read())
    LC._memo.clear()
    desenhos = []
    orig = PA._desenhar_legenda
    monkeypatch.setattr(PA, "_desenhar_legenda", lambda *a, **k: (desenhos.append(1), orig(*a, **k))[1])
    with LP.antecipadas(len(LEGS)):
        for g in LEGS:
            LP.antecipar(g)
        _esperar_todas()
        com = [open(PA.legenda_png(g, tmp_path / f"b{k}.png"), "rb").read() for k, g in enumerate(LEGS)]
    assert com == sem
    assert not desenhos                                # todas vieram do trabalhador
    assert all(LC.ler(LC.chave(g, LP.ALTURA_PX)) == b for g, b in zip(LEGS, sem))   # e foram ao cache


def test_fora_do_bloco_e_poucas_analises(monkeypatch):
    LP.antecipar(LEGS[0])                              # fora do bloco: nada
    assert LP.tomar(LC.chave(LEGS[0], LP.ALTURA_PX)) == (None, [])
    monkeypatch.setattr(LP, "MIN_ANALISES", 16)
    assert not LP.vale(15)
    with LP.antecipadas(3) as ok:
        assert not ok and not LP.ativo()
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    assert not LP.vale(1000)


def test_trabalhador_que_falha_desenha_aqui(tmp_path):
    ch = LC.chave(LEGS[0], LP.ALTURA_PX)
    esperado = PA.bytes_legenda(LEGS[0])
    with LP.antecipadas(1):
        f = Future()
        f.set_exception(RuntimeError("processo caiu"))
        LP._estado["fut"][ch] = f
        assert LP.tomar(ch) == (None, [])
        LP._estado["fut"][ch] = f
        assert open(PA.legenda_png(LEGS[0], tmp_path / "x.png"), "rb").read() == esperado
        pendente = Future()                            # ainda na fila do trabalhador: cancelada, desenhada aqui
        LP._estado["fut"][ch] = pendente
        assert LP.tomar(ch) == (None, []) and pendente.cancelled()


def test_gravada_no_destino_e_no_cache_sem_regravar(tmp_path, monkeypatch):
    from nucleo import png_fundo as PF
    esperado = [PA.bytes_legenda(g) for g in LEGS[:3]]
    an = [{"titulo": f"C{k} — Esforço N", "vistas": [("Superior", str(tmp_path / f"f{k}.png"))], "legenda": g}
          for k, g in enumerate(LEGS[:3])]
    with LC.ativa(tmp_path / "cache"), LP.antecipadas(3):
        for a in an:
            LP.antecipar_analise(a)
        _esperar_todas()
        gravacoes = []
        monkeypatch.setattr(PF, "_escrever", lambda d, p: gravacoes.append(p))
        with PF.manter():
            for a, b in zip(an, esperado):
                arq = PA.legenda_da_analise(a)
                assert arq == str(PA.arquivo_legenda(a)) and open(arq, "rb").read() == b
                assert PF.tomar(arq) == b                  # o Word pega os bytes sem abrir o arquivo
        assert not gravacoes                               # nada regravado aqui
    from nucleo import pacote_cache as PK                  # tempo-59: no cache, num pacote
    PK.esquecer()
    for a, b in zip(an, esperado):
        assert PK.ler(tmp_path / "cache" / "legendas", LC.chave(a["legenda"], LP.ALTURA_PX)) == (b,)
    PK.esquecer()
