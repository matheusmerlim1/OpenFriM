"""Rodada 26 de tempo: o Word lia de novo do disco cada PNG que as figuras tinham acabado de gravar — a 1ª leitura de um
arquivo novo passa pelo antivírus (~3 ms; 720 figuras ≈ 2 s). Agora os bytes gravados ficam guardados
(png_fundo.guardar_bytes) e o Word os pega (tomar, uma vez) com o mesmo nome de arquivo: o .docx sai igual."""
import io
import zipfile

import docx
import numpy as np

from nucleo import png_fundo as PF
from nucleo.memoria_calculo.documento import ids_rapidos, imagens_rapidas


def _png(tmp_path, k):
    a = np.full((30, 40 + k, 3), k * 20, np.uint8)
    p = tmp_path / f"f{k}.png"
    PF.gravar(a, p)                                              # fora do lote: grava e guarda os bytes
    return p


def _docx(arqs, guardados: bool) -> dict:
    d = docx.Document()
    ids_rapidos(d)
    imagens_rapidas(d)
    for a in arqs:
        if guardados:
            PF.guardar_bytes(a, a.read_bytes())
        d.add_picture(str(a))
    b = io.BytesIO()
    d.save(b)
    with zipfile.ZipFile(b) as z:
        return {n: z.read(n) for n in z.namelist() if not n.startswith("docProps")}


def test_word_igual_lendo_da_memoria(tmp_path, monkeypatch):
    PF.soltar_bytes()
    arqs = [_png(tmp_path, k) for k in range(5)] + [tmp_path / "f2.png"]       # repetida: a mesma parte
    PF.soltar_bytes()
    antes = _docx(arqs, False)
    abertos = []
    import builtins
    orig = builtins.open
    monkeypatch.setattr(builtins, "open", lambda f, *a, **k: (abertos.append(str(f)), orig(f, *a, **k))[1])
    depois = _docx(arqs, True)
    monkeypatch.setattr(builtins, "open", orig)
    assert depois == antes
    assert not set(abertos) & set(map(str, arqs))                  # nenhum PNG lido do disco
    assert PF._bytes == {}                                         # cada um tomado 1×


def test_limite_de_bytes(tmp_path, monkeypatch):
    PF.soltar_bytes()
    monkeypatch.setattr(PF, "MAX_BYTES", 10)
    for n in ("a.png", "b.png"):                                   # os bytes que acabaram de ir para o arquivo
        (tmp_path / n).write_bytes(b"12345678")
    PF.guardar_bytes(tmp_path / "a.png", b"12345678")
    PF.guardar_bytes(tmp_path / "b.png", b"12345678")              # passou do limite: não guarda
    assert PF.tomar(tmp_path / "a.png") == b"12345678" and PF.tomar(tmp_path / "b.png") is None
