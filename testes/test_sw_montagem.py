"""Montagem do SOLIDWORKS (pedido de 15/dez: pegar os tubos do conjunto do andaime): transformação de cada componente
para o sistema da montagem e junção das peças — sem SOLIDWORKS (dados como os de sw_com.ler_doc)."""
import numpy as np
import pytest

from nucleo import sw_montagem as SM
from testes.test_interface_solidworks import app, j  # noqa: F401


def _peca():
    return {"arquivo": "tubos.sldprt", "material": "ASTM A36", "corpos": [
        {"tipo": "chapa", "nome": "Placa", "normal": [0, 0, 1], "origem": [0, 0, 0], "centro": [10, 0, 0],
         "anel": [[0, 0, 0], [100, 0, 0], [100, 100, 0]], "furos": [], "espessura": 6.0}],
        "membros": [{"recurso": "Tubo1", "perfil": "48,3 x 3,2", "segs": [[1, 2]], "material": "",
                     "barras": [{"a": [0, 0, 0], "b": [1000, 0, 0], "corte": [[500, 10, 0]],
                                 "cortes": [[[300, 10, 0]], [[700, 10, 0]]]}]}]}


def test_transformacao_do_componente_gira_e_desloca():
    gira_z = [0, 1, 0, -1, 0, 0, 0, 0, 1]                  # linhas de R: x da peça → y da montagem
    arr = gira_z + [1.0, 2.0, 3.0, 1.0, 0, 0, 0]          # translação em metros
    R, t, s = SM.matriz(arr)
    assert np.allclose(t, (1000, 2000, 3000)) and s == 1.0
    d = SM.transformar(_peca(), arr)
    br = d["membros"][0]["barras"][0]
    assert np.allclose(br["a"], (1000, 2000, 3000)) and np.allclose(br["b"], (1000, 3000, 3000))
    assert np.allclose(br["corte"][0], (990, 2500, 3000)) and np.allclose(br["cortes"][1][0], (990, 2700, 3000))
    c = d["corpos"][0]
    assert np.allclose(c["normal"], (0, 0, 1)) and np.allclose(c["anel"][1], (1000, 2100, 3000))
    assert d["membros"][0]["segs"] == [[1, 2]]              # perfil 2D não muda
    assert _peca()["membros"][0]["barras"][0]["a"] == [0, 0, 0]   # original intacto


def test_juntar_componentes_com_nomes_e_material():
    ident = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1]
    d = SM.juntar([("TUBOS-1", _peca(), ident), ("TUBOS-2", _peca(), ident[:9] + [0, 0, 2.0, 1])], "x.sldasm")
    assert [mb["recurso"] for mb in d["membros"]] == ["TUBOS-1/Tubo1", "TUBOS-2/Tubo1"]
    assert d["membros"][0]["material"] == "ASTM A36"       # material da peça quando o membro não tem
    assert d["membros"][1]["barras"][0]["a"] == pytest.approx([0, 0, 2000])
    assert d["componentes"] == [{"nome": "TUBOS-1", "membros": 1, "corpos": 1},
                                {"nome": "TUBOS-2", "membros": 1, "corpos": 1}]
    assert d["corpos"][1]["nome"] == "TUBOS-2/Placa"


def test_montagem_entra_pelo_importar_da_janela(monkeypatch, tmp_path):
    """Abrir/Importar com .sldasm chama ler_montagem (o resto é o mesmo caminho da peça)."""
    from interface.janela import arquivo as A
    chamado = {}

    from interface.janela.origem import OrigemMixin
    from interface.janela.sem_solidworks import SemSolidworksMixin

    class J(A.ArquivoMixin, OrigemMixin, SemSolidworksMixin):     # abrir do SOLIDWORKS: sem_solidworks (16/dez)
        cfg = type("C", (), {"setValue": lambda *a: None, "value": lambda *a: ""})()

        def log(self, t):
            pass

        def _em_segundo_plano(self, f, ok, *a):
            chamado["f"] = f.__name__
    monkeypatch.setattr("nucleo.sw_com.disponivel", lambda: True)
    J().importar_sw(str(tmp_path / "Conjunto.SLDASM"))
    assert chamado["f"] == "ler_montagem"


def test_documento_com_y_para_cima_vira_z_vertical():
    """Pedido de 15/dez ("a gravidade está na direção errada é no -Y"): o SOLIDWORKS tem Y para cima por padrão;
    o programa tem Z para cima (gravidade em −Z) → (x, y, z) → (x, −z, y)."""
    d = SM.vertical_y(_peca())
    br = d["membros"][0]["barras"][0]
    assert np.allclose(br["a"], (0, 0, 0)) and np.allclose(br["b"], (1000, 0, 0))
    assert np.allclose(br["corte"][0], (500, 0, 10))         # y da peça (para cima) → z
    assert np.allclose(d["corpos"][0]["normal"], (0, -1, 0))  # normal z da peça → −y
    pilar = {"membros": [{"barras": [{"a": [0, 0, 0], "b": [0, 3000, 0], "corte": [[10, 0, 0]]}]}], "corpos": []}
    assert np.allclose(SM.vertical_y(pilar)["membros"][0]["barras"][0]["b"], (0, 0, 3000))


def test_importar_com_y_vertical_poe_o_pilar_em_z(j, tmp_path):
    from testes.test_leitor_sw import I, _corte
    from nucleo import origem as O
    doc = tmp_path / "Pilar.SLDPRT"
    doc.write_bytes(b"x")
    pts = [([0, 0, 0], [0, 3000, 0]), ([0, 3000, 0], [2000, 3000, 0])]     # pilar ao longo de Y (SOLIDWORKS)
    dados = {"arquivo": str(doc), "material": "", "membros": [
        {"recurso": "M1", "perfil": "I200", "segs": I,
         "barras": [{"a": a, "b": b, "corte": _corte(I, a, b, 0.0)} for a, b in pts]}]}
    j.importar_sw(str(doc), novo=True, dados=dados, vertical="Y")
    m = j.proj.sap
    assert max(c[2] for c in m.juntas.values()) == pytest.approx(3000)
    assert max(abs(c[1]) for c in m.juntas.values()) == pytest.approx(0, abs=1e-6)
    assert m.origem["opcoes"]["vertical_y"] and O.principal(m) == str(doc.resolve())
