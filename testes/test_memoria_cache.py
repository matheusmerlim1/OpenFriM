"""Memória de cálculo incremental pela janela (20/dez, pedido: "ao gerar o memorial, não gere do zero"): o botão
Relatório guarda as figuras (e a verificação que ele roda) na pasta local do programa; gerar de novo com o mesmo modelo só
reescreve o .docx — mudou só o texto da capa: nenhuma figura é desenhada; mudou o modelo: desenha e verifica de novo."""
from interface.janela import plotter_lote as PL
from nucleo import cache_disco as CD
from testes.test_memoria_mc import portico, texto_docx
from testes.test_simulacoes import analisar, app, j  # noqa: F401


def _contar_desenhos(monkeypatch):
    """Figuras desenhadas = plotters pedidos (plotter_lote.novo: reaproveitado dentro do lote, rodada 12)."""
    n = []
    orig = PL.novo

    def novo(*a, **k):
        n.append(1)
        return orig(*a, **k)
    monkeypatch.setattr(PL, "novo", novo)
    return n


def test_memoria_de_novo_reaproveita_figuras_e_refaz_quando_o_modelo_muda(j, tmp_path, monkeypatch):
    m, combos = portico(j, "AISC 360-16")
    saida = tmp_path / "mc.docx"
    vistas = ["Deformada", "Esforço M3"]
    n = _contar_desenhos(monkeypatch)
    f1 = j.gerar_relatorio({"word": saida}, combos, vistas, {"titulo": "Primeira", "verificar": True})
    feitas = len(n)
    assert feitas >= 10 and (CD.pasta_padrao(saida) / "figuras").is_dir()
    assert sorted(x.name for x in tmp_path.iterdir()) == ["imagens", "mc.docx"]      # nada novo ao lado da saída
    assert CD.pasta(j.proj) is None                               # o cache só fica ligado durante a memória
    png = tmp_path / "imagens" / "iso.png"
    antes = png.read_bytes()
    png.unlink()
    # só a capa mudou: nenhuma figura desenhada, o .docx sai com o texto novo e as mesmas imagens
    f2 = j.gerar_relatorio({"word": saida}, combos, vistas, {"titulo": "Segunda versão", "verificar": True})
    assert len(n) == feitas
    assert "Segunda versão" in texto_docx(f2["word"]) and "Primeira" not in texto_docx(f2["word"])
    assert png.read_bytes() == antes and f1["word"] == f2["word"]
    assert "reaproveitado do cache" in j.txt_log.toPlainText().splitlines()[-2]
    # o modelo mudou (perfil mais rígido): análise e verificação de novo, figuras desenhadas de novo
    for s in m.secoes.values():
        s["I33"] *= 2
    j.proj.atualizar()
    j.aisc = None
    analisar(j, combos + ["DEAD", "SC", "VENTO"])
    j.gerar_relatorio({"word": saida}, combos, vistas, {"titulo": "Terceira", "verificar": True})
    assert len(n) >= 2 * feitas - 2 and j.aisc


def test_figura_guardada_repoe_o_estado_da_imagem(j, tmp_path):
    portico(j, "AISC 360-16")
    CD.ativar(j.proj, tmp_path / "c")
    try:
        a = j.imagem_analise(tmp_path / "a.png", "DEAD", "Cargas", (400, 300), "iso", marcar={"valores": True})
        info = dict(j.ultima_imagem)
        b = j.imagem_analise(tmp_path / "b.png", "DEAD", "Cargas", (400, 300), "iso", marcar={"valores": True})
        assert open(a, "rb").read() == open(b, "rb").read()
        assert j.ultima_imagem == {**info, "arquivo": str(tmp_path / "b.png")}
        assert CD.uso(j.proj)["figuras"] == 1
        j.imagem_analise(tmp_path / "c.png", "DEAD", "Cargas", (400, 300), "iso", marcar={"valores": False})
        assert CD.uso(j.proj)["figuras"] == 1                    # outra marca: outra figura
        j.ck_rotulos.setChecked(not j.ck_rotulos.isChecked())  # estado da tela mudou: desenha de novo
        j.imagem_analise(tmp_path / "d.png", "DEAD", "Cargas", (400, 300), "iso", marcar={"valores": True})
        assert CD.uso(j.proj)["figuras"] == 1
        j.imagem_analise(tmp_path / "e.png", "DEAD", "Cargas", (400, 300), None)   # câmera da tela: não guarda
        assert CD.uso(j.proj)["figuras"] == 1
    finally:
        CD.desativar(j.proj)
