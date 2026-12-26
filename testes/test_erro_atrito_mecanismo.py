"""Erros-23: regressão do erros-22 (819166b, mecanismo como o SAP2000) — o atrito que não segura a estrutura deixou de
dar o erro claro ("DID NOT RAISE" em test_atrito_que_nao_segura_a_estrutura_da_erro_claro): o solver passou a
resolver o mecanismo carregado com aviso (GDL em .empurrados) em vez de parar, e o rodar_seguro do atrito só olhava
exceção e deslocamento absurdo. Agora GDL empurrados com algum apoio deslizando/levantando = atrito que não segura."""
import pytest

from nucleo import modelador as M
from nucleo.idioma import _ler
from testes.test_atrito import _viga


@pytest.mark.parametrize("E", [200000.0, 199947.9788])
def test_atrito_que_nao_segura_cita_o_mecanismo_carregado(tmp_path, E):
    p, (a, _, c) = _viga(tmp_path, Fx=3000.0)
    p.sap.materiais["A36"]["E"] = E
    M.definir_atrito(p.sap, a, 0.2)
    with pytest.raises(ValueError, match="não seguram a estrutura") as e:
        p.rodar(p.combos[0], "1a", "interno")
    msg = str(e.value)
    assert "mecanismo carregado em" in msg or "deslocamento de" in msg, msg
    assert "loaded mechanism" in _ler("en").t(msg) or "displacement of" in _ler("en").t(msg)


def test_atrito_que_segura_continua_sem_erro(tmp_path):
    p, (a, _, c) = _viga(tmp_path, Fx=1000.0)                 # 1 kN < μ·ΣN = 2 kN
    M.definir_atrito(p.sap, a, 0.2)
    r = p.rodar(p.combos[0], "1a", "interno")
    assert all(v[0] != "levanta" for v in r.atrito.values())
