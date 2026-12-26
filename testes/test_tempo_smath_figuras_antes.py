"""Rodada 39 de tempo — fotos das análises do SMath reduzidas e comprimidas durante o Word
(nucleo/smath/figuras_antes): o XML é o mesmo com e sem a conta antecipada (feita, em andamento ou ainda na fila);
a largura prevista é a que Relatorio.imagens usa (com e sem a escala de cores ao lado); bytes diferentes, outra
largura ou foto sem bytes guardados → a conta de agora; soltar() fecha tudo."""
from __future__ import annotations

import re

import numpy as np
from PIL import Image

from nucleo import png_fundo as PF
from nucleo.smath import figuras_antes as FA, relatorio as SR


def _pngs(pasta, n: int) -> list[str]:
    rng = np.random.default_rng(39)
    out = []
    for k in range(n):
        a = np.full((720, 1400, 3), 255, np.uint8)
        a[50:650, 100 + 7 * k:1300] = rng.integers(0, 255, (600, 1200 - 7 * k, 3), dtype=np.uint8) // 8 * 8
        p = pasta / f"a{k}.png"
        PF.gravar(a, p)                                    # fora de um lote: grava e guarda os bytes (tomar)
        out.append(str(p))
    return out


def _analises(arqs: list[str], legenda=True) -> list[dict]:
    return [{"titulo": f"C{k}", "vistas": [(n, a) for n, a in zip("ABCD", arqs[4 * k:4 * k + 4])],
             "legenda": {"x": 1} if legenda else None} for k in range(len(arqs) // 4)]


def _xml(analises: list[dict], leg_arq: str | None) -> str:
    r = SR.Relatorio("Fotos")
    for a in analises:
        r.titulo(a["titulo"], nivel=2)
        r.imagens([(arq, n) for n, arq in a["vistas"]], colunas=2,
                  lateral=(leg_arq, 130) if a.get("legenda") and leg_arq else None)
    return re.sub(r"<id>[^<]*</id>", "", r.xml())


def test_largura_prevista_igual_a_de_imagens():
    assert FA.largura_vista(True) == (SR.LARGURA_PAGINA - (130 + 9) - 9) // 2
    assert FA.largura_vista(False) == (SR.LARGURA_PAGINA - 9) // 2


def test_xml_igual_com_e_sem_antecipar(tmp_path):
    for legenda in (True, False):
        (tmp_path / str(legenda)).mkdir()
        arqs = _pngs(tmp_path / str(legenda), 12)          # os bytes guardados saem no fim de cada manter()
        an = _analises(arqs, legenda)
        with PF.manter():
            antes = _xml(an, arqs[0])
            assert FA.antecipar(an) == 12
            try:
                for f in [e[3] for e in FA._estado["fut"].values()][:6]:
                    f.result()                             # metade pronta, o resto em andamento ou na fila
                depois = _xml(an, arqs[0])
                assert not FA._estado["fut"]               # todas pedidas pelo SMath
            finally:
                FA.soltar()
        assert depois == antes
    assert not FA._estado


def test_bytes_ou_largura_diferentes_fazem_agora(tmp_path):
    arqs = _pngs(tmp_path, 4)
    an = _analises(arqs)
    larg = FA.largura_vista(True)
    with PF.manter():
        FA.antecipar(an)
        try:
            outros = bytearray(PF.tomar(arqs[0]))
            outros[-20] ^= 1
            assert FA.tomar(arqs[0], larg, bytes(outros)) is None
            assert FA.tomar(arqs[1], larg + 9, PF.tomar(arqs[1])) is None
            assert FA.tomar(tmp_path / "nenhum.png", larg, b"x") is None
            w, h, txt = FA.tomar(arqs[2], larg, PF.tomar(arqs[2]))
            txt = txt if isinstance(txt, str) else txt.result()
            assert (w, h) == FA.medidas(PF.tomar(arqs[2]), larg)
            assert txt == SR._figura_b64(PF.tomar(arqs[2]), w, h)
        finally:
            FA.soltar()
    assert FA.tomar(arqs[3], larg, b"") is None            # fechado: nada


def test_sem_bytes_guardados_nada_e_mandado(tmp_path):
    p = tmp_path / "solta.png"
    Image.new("RGB", (800, 400), "white").save(p)          # gravada por fora do png_fundo
    with PF.manter():
        try:
            assert FA.antecipar([{"titulo": "x", "vistas": [("A", str(p))], "legenda": None}]) == 0
        finally:
            FA.soltar()
    assert FA.antecipar([]) == 0 and not FA._estado
