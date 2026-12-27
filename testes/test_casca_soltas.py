"""Verificação de casca solta (27/dez, nucleo/casca_soltas): corpo livre, quase encostada na barra (fora da
tolerância de união), e nada a acusar na laje unida às vigas apoiadas nem no modelo só de barras."""
from nucleo import casca_config as CC
from nucleo import casca_soltas as CS
from nucleo import modelador as MD
from nucleo import verificar_modelo as VM
from nucleo.edicao.secoes import secao_para


def _quadro(z_laje=0.0, apoiar=True, laje=True):
    m = MD.novo_modelo()
    sec = secao_para(m, "W200X26.6", "A36")
    c = [MD.adicionar_no(m, x, y, 0.0) for x, y in ((0, 0), (2000, 0), (2000, 2000), (0, 2000))]
    for a, b in zip(c, c[1:] + c[:1]):
        MD.adicionar_barra(m, a, b, sec)
    if apoiar:
        for k in c:
            MD.definir_apoio(m, k, (True,) * 6)
    if laje:
        MD.definir_secao_area(m, "CH", "casca", "A36", 8.0)
        m.malha_area = 500.0
        n = c if z_laje == 0 else [MD.adicionar_no(m, x, y, z_laje) for x, y in
                                   ((0, 0), (2000, 0), (2000, 2000), (0, 2000))]
        MD.adicionar_area(m, n, "CH")
    return m


def test_laje_unida_as_vigas_nao_acusa():
    assert CS.verificar(_quadro()) == []


def test_so_barras_nao_monta_nada():
    assert CS.verificar(_quadro(laje=False)) == []


def test_laje_acima_das_vigas_e_corpo_livre():
    m = _quadro(z_laje=5.0)
    itens = CS.verificar(m)
    erro = [x for x in itens if x["nivel"] == "erro"]
    assert len(erro) == 1 and erro[0]["areas"] == list(m.areas) and erro[0]["alvo"] == "cascas"
    assert "Casca solta" in erro[0]["texto"] and "5.0 mm" in erro[0]["texto"]
    v = VM.verificar(m)                                     # no Verificar modelo, no lugar da "parte sem apoio"
    assert sum("Casca solta" in x["texto"] for x in v) == 1
    assert not any(x["tipo"] == "apoio" and set(x["nos"]) <= set(erro[0]["nos"]) and not x["barras"] for x in v)
    CC.definir_modelo(m, "cascas")
    CC.definir_geral(m, tol=6.0)                            # tolerância de união maior: passa a unir
    assert not [x for x in CS.verificar(m) if x["nivel"] == "erro"]


def test_laje_apoiada_mas_longe_das_barras_avisa_perto():
    m = _quadro(z_laje=20.0)
    for j in m.areas[min(m.areas)]["nos"]:
        MD.definir_apoio(m, j, (True,) * 6)
    itens = CS.verificar(m)
    assert [x["nivel"] for x in itens] == ["aviso"] and "20.0 mm" in itens[0]["texto"]
    assert itens[0]["barras"]


def test_em_cascas_barra_convertida_apoiada_nao_acusa_e_laje_solta_acusa():
    m = _quadro(z_laje=5.0)
    CC.definir_modelo(m, "cascas")                          # as vigas viram cascas; a laje a 5 mm continua solta
    itens = CS.verificar(m)
    erro = [x for x in itens if x["nivel"] == "erro"]
    assert len(erro) == 1 and "Casca solta" in erro[0]["texto"]
    assert erro[0]["areas"] == list(m.areas)
    m2 = _quadro(laje=False)
    CC.definir_modelo(m2, "cascas")
    assert CS.verificar(m2) == []
