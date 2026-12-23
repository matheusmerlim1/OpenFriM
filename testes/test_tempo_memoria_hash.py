"""Rodada 11 de tempo (23/dez): na memória de cálculo o hash do modelo (chave de cada figura e de cada rodada do cache
em disco, ~1 s no andaime grande) era refeito a CADA figura e a cada rodada de serviço — centenas de vezes. Agora o
modelo fica "congelado" depois que as combinações de serviço entram: o hash é feito poucas vezes, não uma por figura,
e o .docx sai igual."""
from nucleo import cache_disco as CD
from testes.test_memoria_mc import portico, texto_docx
from testes.test_simulacoes import app, j  # noqa: F401


def test_hash_do_modelo_poucas_vezes_na_memoria(j, tmp_path, monkeypatch):  # noqa: F811
    m, combos = portico(j, "NBR 8800:2008")
    feitas = []
    orig = CD.chave_modelo

    def contar(proj):
        if "_cache_modelo" not in proj.__dict__:
            feitas.append(1)                                  # conta só o hash calculado de verdade
        return orig(proj)
    monkeypatch.setattr(CD, "chave_modelo", contar)
    saida = tmp_path / "mc.docx"
    vistas = ["Deformada", "Esforço M3"]
    f = j.gerar_relatorio({"word": saida}, combos, vistas, {"titulo": "T", "verificar": True})
    figuras = sum(1 for _ in (tmp_path / "imagens").iterdir())
    assert figuras >= 10 and len(feitas) <= 6, (figuras, len(feitas))
    assert "5.5.1.2" in texto_docx(f["word"])
    assert CD.pasta(j.proj) is None and "_cache_modelo" not in j.proj.__dict__   # nada fica congelado depois
