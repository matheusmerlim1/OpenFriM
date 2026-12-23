"""Cache em disco da memória de cálculo (nucleo/cache_disco, 20/dez): gerar a memória de novo não refaz rodadas nem
a verificação pela norma quando o modelo e o programa são os mesmos; qualquer mudança no modelo (ou no código de
cálculo) refaz; mudar só o texto do relatório não muda a chave."""
import copy

import numpy as np
import pytest

from nucleo import cache_disco as CD
from nucleo import hash_estavel as HE
from nucleo import projeto as PJ
from nucleo.projeto import Projeto
from testes.test_diagnostico import _balanco


def _contar(monkeypatch, alvo, nome):
    n = []
    orig = getattr(alvo, nome)
    monkeypatch.setattr(alvo, nome, lambda *a, **k: (n.append(1), orig(*a, **k))[1])
    return n


def _reaberto(p, tmp_path):
    """O mesmo modelo em outro projeto (outra sessão do programa: outros objetos, mesmo conteúdo)."""
    return Projeto(p.arquivo, tmp_path / "trab", copy.deepcopy(p.sap))


def test_hash_de_conteudo_estavel():
    a = {"x": np.arange(6.0).reshape(2, 3), "s": {"b", "a", "c"}, "t": (1, 2.5, None), "n": np.float64(1.5)}
    b = {"x": np.arange(6.0).reshape(2, 3), "s": {"c", "a", "b"}, "t": (1, 2.5, None), "n": 1.5}
    assert CD.hash_conteudo(a) == CD.hash_conteudo(b)
    b["x"][1, 2] += 1e-12                                     # qualquer número diferente: outra chave
    assert CD.hash_conteudo(a) != CD.hash_conteudo(b)
    assert CD.hash_conteudo([1, 2]) != CD.hash_conteudo((1, 2)) != CD.hash_conteudo([1.0, 2])
    with pytest.raises(CD.NaoHashavel):
        CD.hash_conteudo({"f": lambda: 1})


def test_chave_de_codigo_ignora_so_o_texto_do_relatorio(tmp_path):
    for rel in ("normas/aisc.py", "memoria_calculo/gerar.py", "memoria_calculo/razao_rotulos.py", "memoria_mc.py"):
        (tmp_path / "nucleo" / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "nucleo" / rel).write_text("x = 1\n", encoding="utf-8")

    def chave(rel, txt):
        (tmp_path / "nucleo" / rel).write_text(txt, encoding="utf-8")
        CD._codigo.clear()
        return CD.chave_codigo("nucleo", raiz=tmp_path)
    k0 = chave("memoria_mc.py", "x = 1\n")
    assert chave("memoria_calculo/gerar.py", "x = 2  # redação nova\n") == k0       # só texto: mesma chave
    assert chave("memoria_mc.py", "x = 3\n") == k0
    assert chave("memoria_calculo/razao_rotulos.py", "x = 2\n") != k0               # muda a figura da razão
    assert chave("normas/aisc.py", "x = 2\n") != chave("normas/aisc.py", "x = 3\n")  # cálculo: refaz
    CD._codigo.clear()


def test_sem_cache_ativo_nao_grava_nada(tmp_path):
    p = _balanco(tmp_path)
    p.rodar("C1", "1a", "interno")
    assert CD.pasta(p) is None and not list(tmp_path.rglob("*.pkl"))


def test_rodada_volta_do_disco_e_modelo_mudado_refaz(tmp_path, monkeypatch):
    monkeypatch.setattr(CD, "PEQUENO_BARRAS", 0)                 # modelo pequeno também vai ao disco
    p = _balanco(tmp_path)
    CD.ativar(p, tmp_path / "cache")
    r1 = p.rodar("C1", "1a", "interno")
    q = _reaberto(p, tmp_path)
    CD.ativar(q, tmp_path / "cache")
    n = _contar(monkeypatch, Projeto, "_executar")
    r2 = q.rodar("C1", "1a", "interno")
    assert not n and q.rodadas[("C1", "1a")] is r2
    assert np.array_equal(r1.final.desloc, r2.final.desloc) and np.array_equal(r1.final.esforcos, r2.final.esforcos)
    assert q.reacoes(r2) == p.reacoes(r1) and CD.uso(q)["rodadas"] == 1
    q.sap.secoes["S"]["I33"] *= 2                             # mudou o modelo: outra chave, roda de novo
    q.atualizar()
    r3 = q.rodar("C1", "1a", "interno")
    assert len(n) == 1 and not np.allclose(r3.final.desloc, r1.final.desloc)


def test_rodar_varias_so_manda_ao_motor_as_que_faltam(tmp_path, monkeypatch):
    monkeypatch.setattr(CD, "PEQUENO_BARRAS", 0)                 # modelo pequeno também vai ao disco
    p = _balanco(tmp_path)
    from nucleo import modelador as M
    M.definir_combinacao(p.sap, "C2", [("CARGA", 2.0)])
    CD.ativar(p, tmp_path / "cache")
    p.rodar("C1", "1a", "interno")
    q = _reaberto(p, tmp_path)
    CD.ativar(q, tmp_path / "cache")
    n = _contar(monkeypatch, Projeto, "_executar")
    r1, r2 = q.rodar_varias(["C1", "C2"], "1a", "interno")
    assert len(n) == 1 and r1.combo == "C1" and r2.combo == "C2"
    assert np.allclose(r2.final.desloc, 2 * r1.final.desloc)


def test_verificacao_volta_do_disco_com_as_rodadas(tmp_path, monkeypatch):
    monkeypatch.setattr(CD, "PEQUENO_BARRAS", 0)                 # modelo pequeno também vai ao disco
    p = _balanco(tmp_path)
    CD.ativar(p, tmp_path / "cache")
    args = dict(analise="1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])
    a1 = p.verificar_aisc(**args)
    q = _reaberto(p, tmp_path)
    CD.ativar(q, tmp_path / "cache")
    n = _contar(monkeypatch, PJ, "verificar_modelo")
    e = _contar(monkeypatch, Projeto, "_executar")
    a2 = q.verificar_aisc(**args)
    assert not n and not e and a2 == a1 and ("C1", "1a") in q.rodadas       # rodadas usadas voltaram também
    assert CD.uso(q)["verificacao"] == 1
    q.verificar_aisc(**{**args, "metodo": "LRFD"})            # outro método: outra chave
    assert len(n) == 1
    q.sap.secoes["S"]["I33"] *= 2
    q.atualizar()
    a3 = q.verificar_aisc(**args)
    assert len(n) == 2 and a3[next(iter(a3))]["razao"] != a1[next(iter(a1))]["razao"]


def test_formato_diferente_apaga_o_cache_antigo(tmp_path):
    pasta = tmp_path / "c"
    (pasta / "rodadas").mkdir(parents=True)
    (pasta / "rodadas" / "velha.pkl").write_bytes(b"x")
    (pasta / "formato.txt").write_text("0", encoding="utf-8")
    p = _balanco(tmp_path)
    CD.ativar(p, pasta)
    assert not (pasta / "rodadas" / "velha.pkl").exists()
    assert (pasta / "formato.txt").read_text(encoding="utf-8") == str(CD.FORMATO)
    pp = CD.pasta_padrao(tmp_path / "MC-001.docx")
    assert pp.name.startswith("MC-001 - ") and tmp_path not in pp.parents        # nada ao lado da saída
    assert pp == CD.pasta_padrao(tmp_path / "MC-001.docx") != CD.pasta_padrao(tmp_path / "b" / "MC-001.docx")


def test_arquivo_ilegivel_recalcula(tmp_path):
    p = _balanco(tmp_path)
    CD.ativar(p, tmp_path / "cache")
    p.rodar("C1", "1a", "interno")
    for a in (tmp_path / "cache" / "rodadas").glob("*.pkl"):
        a.write_bytes(b"lixo")
    q = _reaberto(p, tmp_path)
    CD.ativar(q, tmp_path / "cache")
    assert q.rodar("C1", "1a", "interno").final.desloc is not None and not CD.uso(q).get("rodadas")


def test_hash_com_atalho_igual_ao_caminho_geral(monkeypatch):
    """Rodada 7: itens comuns (número, texto, None, vetor, lista, tupla, dict) direto em _itens — os mesmos bytes do
    caminho geral (_alimentar item a item, como antes)."""
    import numpy as np
    dados = [np.float64(1.5), np.int32(3), True, 1, None, "á\udcff", (1, [2.0, {3: np.arange(3), "x": (None,)}]),
             {1, 2}, np.array([1, "a"], object), b"x", 2j, -0.0, float("nan"), [np.zeros((2, 3))[:, 1]], {(1, 2): [3]},
             CD.Path("a/b")]
    rapido = CD.hash_conteudo(dados)

    def geral(h, seq, pilha):
        for v in seq:
            HE._alimentar(h, v, pilha)
    monkeypatch.setattr(HE, "_itens", geral)
    assert CD.hash_conteudo(dados) == rapido
    lista = [1, 2]
    lista.append(lista)
    monkeypatch.undo()
    with pytest.raises(CD.NaoHashavel):
        CD.hash_conteudo(lista)
