"""Organização r17: cópias iguais unidas — o resumo {papel: nº de tubos} do andaime envolvendo objeto, da plataforma
e da mão francesa é o do guarda-corpo; o texto dos pontos (x; y; z) do guarda-corpo é o dos tubos; o rótulo lido do
.$2k (1.0 → "1") da cinta é o do chumbador. Mesmos resultados de antes."""
import pytest


def _resumo_antes(segs):
    out: dict = {}
    for _, _, p in segs:
        out[p] = out.get(p, 0) + 1
    return out


def test_resumo_dos_tubos_e_um_so():
    from nucleo import andaime_envolve, andaime_plataforma, guarda_corpo, mao_francesa
    assert andaime_envolve.resumo is andaime_plataforma.resumo is mao_francesa.resumo is guarda_corpo.resumo
    segs = [(0, 1, "poste"), (1, 2, "corrimao"), (2, 3, "poste"), (3, 4, "diagonal")]
    assert guarda_corpo.resumo(segs) == _resumo_antes(segs) == {"poste": 2, "corrimao": 1, "diagonal": 1}
    assert list(guarda_corpo.resumo(segs)) == ["poste", "corrimao", "diagonal"]        # mesma ordem
    assert guarda_corpo.resumo([]) == {}


def test_rotulo_do_s2k_e_um_so():
    from nucleo import chumbadores_s2k
    rot = chumbadores_s2k.rotulo
    assert not hasattr(chumbadores_s2k, "_diam")
    for v, txt in ((1.0, "1"), (2.5, "2.5"), (" L3 ", "L3"), (7, "7"), ("12", "12")):
        assert rot(v) == txt


def test_cintas_le_o_nome_do_link_pelo_rotulo():
    """ler_s2k acha o link pelo nome mesmo quando o leitor devolveu o nome como 1.0."""
    import inspect

    from nucleo import cintas
    fonte = inspect.getsource(cintas.ler_s2k)
    assert "from nucleo.chumbadores_s2k import rotulo as nome" in fonte and "is_integer" not in fonte


def test_texto_dos_pontos_e_um_so():
    pytest.importorskip("PySide6")
    from interface.esboco import acoes_guarda_corpo, acoes_tubos
    assert acoes_guarda_corpo._fmt is acoes_tubos._fmt


def test_tubo_a_tubo_fora_da_trelica3d_mesmos_nomes():
    """nucleo/trelica3d.py (390 linhas) dividido: a edição tubo a tubo em nucleo/trelica_tubos; T3.<nome> é a mesma
    função, e qualquer um dos dois módulos pode ser importado primeiro (subprocesso limpo)."""
    import subprocess
    import sys
    from pathlib import Path

    from nucleo import trelica3d as T3, trelica_tubos as TT
    for n in ("da_barra", "chave_da_barra", "remover_tubos", "ajustar_tubos", "remover_tubo", "ajustar_tubo",
              "incluir_tubo"):
        assert getattr(T3, n) is getattr(TT, n) and n not in T3.__dict__.get("__annotations__", {})
    raiz = Path(__file__).resolve().parents[1]
    for prim in ("trelica_tubos", "trelica3d"):
        cod = (f"import sys; sys.path.insert(0, {str(raiz)!r}); import nucleo.{prim}; "
               "from nucleo import trelica3d as T3, trelica_tubos as TT; assert T3.incluir_tubo is TT.incluir_tubo")
        assert subprocess.run([sys.executable, "-P", "-c", cod]).returncode == 0, prim


def test_incluir_e_remover_tubo_pela_trelica3d():
    """Os mesmos passos de antes pelos nomes de T3: tubo incluído numa feature Tubos-N nova e depois tirado."""
    from nucleo import modelador as M
    from nucleo import trelica3d as T3
    m = M.novo_modelo()
    nome = T3.incluir_tubo(m, (0, 0, 0), (1000, 0, 0), nova_feature=True)
    t = next(x for x in T3.lista(T3._e(m)) if x["nome"] == nome)
    assert t["tipo"] == T3.TUBOS and len(t["barras"]) == 1
    f = t["barras"][0]
    assert T3.da_barra(m, f) is t and T3.chave_da_barra(m, t, f) is not None
    assert T3.remover_tubos(m, [f]) == 1
    assert not any(x["nome"] == nome for x in T3.lista(T3._e(m)))          # Tubos-N sem tubo: a feature sai


def test_codigo_morto_removido():
    """Sem uso no programa (só nos próprios testes, que passam a fazer a conta ali): cores_modelo.cor_da_barra,
    trelica_perfis.raio_min, tubos_en12811.piores_por_papel e icamento_criterios.nota_referencia."""
    from nucleo import cores_modelo, icamento_criterios, trelica_perfis, tubos_en12811
    assert not hasattr(cores_modelo, "cor_da_barra") and not hasattr(trelica_perfis, "raio_min")
    assert not hasattr(tubos_en12811, "piores_por_papel") and not hasattr(icamento_criterios, "nota_referencia")
