"""Renomear pela árvore — núcleo (pedido de 16/dez): renomear plano, esboço, chapa, treliça/torre, acessório e furo por
esboço atualiza todas as referências; nome vazio, repetido, reservado ou que o .$2k leria errado é recusado sem mudar
nada; os planos da origem e o Esboço 3D têm nome fixo; gravar e abrir mantém o nome novo e as ligações."""
import numpy as np
import pytest

from nucleo import acessorios as ACC
from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo import furos_esboco as FE
from nucleo import modelador as M
from nucleo import renomear as R
from nucleo import trelica3d as T3
from nucleo.esboco_modelo import esbocos as ES

XY = "Plano XY (Z = 0)"


def _modelo():
    """Plano 1 (XY + 500) com o Esboço1 (retângulo), Chapa1 nele com o Furo1, Esboço2 no XY, Torre-1 e Tampa1."""
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    p1 = S.plano_deslocado(S.plano_base("XY"), 500.0, "Plano 1")
    e["planos"].append(p1)
    nome = ES.novo(e, "Plano 1")
    P = [(0, 0), (1000, 0), (1000, 600), (0, 600)]
    for k in range(4):
        S.adicionar_linha(m, p1.para_3d(P[k]), p1.para_3d(P[(k + 1) % 4]), "Plano 1")
    S.esboco_do_modelo(m)["pontos"].append({"id": 900, "plano": "Plano 1", "p": p1.para_3d((500, 300))})
    ES.marcar(e, nome, "Plano 1")
    c = CH.nova(e, nome, 10.0, "A36")
    CH.reconstruir(m)
    FE.definir(c, CH.lista(e), nome, 22.0)
    e2 = ES.novo(e, XY)
    ids = [S.nova_linha(e, a, b, plano=XY)["id"] for a, b in (((0, 0, 0), (2000, 0, 0)), ((2000, 0, 0), (2000, 2000, 0)),
                                                              ((2000, 2000, 0), (0, 2000, 0)), ((0, 2000, 0), (0, 0, 0)))]
    ES.marcar(e, e2, XY)
    T3.nova(m, "torre", [ids[2]], altura=4000.0, painel=2000.0, planta="extremos", apoio="engaste")
    f = next(iter(m.barras))
    ACC.tampa(m, e, f, "j", 8.0)
    return m


def test_renomear_plano_atualiza_linhas_pontos_e_esbocos():
    m = _modelo()
    e = S.esboco_do_modelo(m)
    msg = R.renomear(m, ("plano", "Plano 1"), "  Nível do piso ")
    assert "Nível do piso" in msg
    assert [p.nome for p in e["planos"]] == ["Nível do piso"]
    assert {o["plano"] for t in ("linhas", "pontos") for o in e[t] if o.get("esboco") == "Esboço1"} == {"Nível do piso"}
    assert ES.plano_de(e, "Esboço1") == "Nível do piso"
    assert CH.plano_da(m, CH.lista(e)[0]).nome == "Nível do piso"          # a chapa acha o plano pelo esboço
    assert not any(o.get("plano") == "Plano 1" for t in ("linhas", "arcos", "pontos") for o in e[t])


def test_renomear_esboco_atualiza_entidades_chapa_e_furo():
    m = _modelo()
    e = S.esboco_do_modelo(m)
    R.renomear(m, ("esboco", "Esboço1"), "Contorno da chapa")
    assert ES.nomes(e) == ["Contorno da chapa", "Esboço2"]
    assert len(ES.entidades(e, "Contorno da chapa")["linhas"]) == 4 and ES.vazio(e, "Esboço1")
    c = CH.lista(e)[0]
    assert c["esboco"] == "Contorno da chapa" and c["furos_esboco"][0]["esboco"] == "Contorno da chapa"
    assert CH.reconstruir(m)[c["nome"]]                                    # a chapa ainda acha o contorno
    assert len(FE.pontos(e, c["furos_esboco"][0])) == 1                    # o furo ainda acha o centro


def test_renomear_chapa_trelica_acessorio_e_furo():
    m = _modelo()
    e = S.esboco_do_modelo(m)
    R.renomear(m, ("chapa", "Chapa1"), "Chapa de base")
    assert CH.lista(e)[0]["nome"] == "Chapa de base"
    assert {a["chapa"] for a in m.areas.values() if a.get("chapa")} == {"Chapa de base"}
    R.renomear(m, ("trelica", "Torre-1"), "Torre do guindaste")
    t = T3.lista(e)[0]
    assert t["nome"] == "Torre do guindaste" and T3.da_barra(m, t["barras"][0]) is t
    T3.editar(m, "Torre do guindaste", altura=6000.0)                     # editar pelo nome novo refaz as barras
    R.renomear(m, ("acessorio", "Tampa1"), "Tampa do pilar")
    assert [a["nome"] for a in ACC.lista(e)] == ["Tampa do pilar"]
    R.renomear(m, ("recurso_chapa", "Chapa de base", "furos_esboco", 0), "Furo do chumbador")
    assert CH.lista(e)[0]["furos_esboco"][0]["nome"] == "Furo do chumbador"


def test_reforco_renomeado_leva_as_areas_e_nome_novo_nao_e_reusado():
    m = _modelo()
    e = S.esboco_do_modelo(m)
    m.areas[99] = {"nos": [], "secao": "x", "reforco": "Tampa1"}          # área de casca marcada com o acessório
    R.renomear(m, ("acessorio", "Tampa1"), "Tampa2")
    assert m.areas[99]["reforco"] == "Tampa2"
    f = next(iter(m.barras))
    assert ACC.tampa(m, e, f, "i", 6.0)["nome"] == "Tampa3"               # regressão: não sobrescreve a "Tampa2"
    R.renomear(m, ("plano", "Plano 1"), "Esboço3")                        # plano com nome de esboço
    assert ES.novo(e, XY) == "Esboço4"                                    # regressão: o esboço novo não repete


@pytest.mark.parametrize("novo, trecho", [
    ("", "vazio"), ("   ", "vazio"), ("Esboço2", "Já existe"), (XY, "reservado"), ("Esboço 3D", "reservado"),
    ("-", "reservado"), ("12", "número"), ("1,5", "número"), ('a"b', "aspas"), ("a;b", "aspas"), ("a|b", "aspas"),
    ("x" * 81, "80"), ("Plano XY (Z = 900)", "automático")])
def test_nome_recusado_nao_muda_nada(novo, trecho):
    m = _modelo()
    e = S.esboco_do_modelo(m)
    antes = ([p.nome for p in e["planos"]], ES.lista(e)[:], [ln.get("esboco") for ln in e["linhas"]])
    chave = ("plano", "Plano 1") if "Plano XY" in novo else ("esboco", "Esboço1")
    with pytest.raises(ValueError, match=trecho):
        R.renomear(m, chave, novo)
    assert ([p.nome for p in e["planos"]], ES.lista(e), [ln.get("esboco") for ln in e["linhas"]]) == antes


def test_repetido_so_no_mesmo_tipo_e_nome_automatico_do_proprio_plano():
    m = _modelo()
    with pytest.raises(ValueError, match="Já existe"):                    # esboço com nome de plano (e vice-versa)
        R.renomear(m, ("esboco", "Esboço2"), "Plano 1")
    with pytest.raises(ValueError, match="Já existe"):
        R.renomear(m, ("plano", "Plano 1"), "Esboço2")
    assert R.renomear(m, ("chapa", "Chapa1"), "Torre-1")                  # chapa e treliça: tipos diferentes
    f = next(iter(m.barras))
    ACC.tampa(m, S.esboco_do_modelo(m), f, "i", 6.0)                      # Tampa2
    with pytest.raises(ValueError, match="Já existe"):                    # mesmo tipo: recusado
        R.renomear(m, ("acessorio", "Tampa2"), "Tampa1")
    assert R.renomear(m, ("esboco", "Esboço1"), "Esboço1") == ""         # mesmo nome: nada muda, sem erro
    assert R.renomear(m, ("plano", "Plano 1"), "Plano XY (Z = 500)")      # é o nome automático DESTE plano


def test_planos_da_origem_e_esboco_3d_tem_nome_fixo():
    m = _modelo()
    for nome in (XY, "Plano XZ (Y = 0)", "Plano YZ (X = 0)", "Esboço 3D"):
        assert "nome fixo" in R.motivo_bloqueio(m, ("plano", nome))
        with pytest.raises(ValueError, match="nome fixo"):
            R.renomear(m, ("plano", nome), "Topo")
    for ch in (("origem",), ("grupo_pecas",), ("membro", "W200X26.6", 10, 0.0), ("esboco", "Não existe"),
               ("recurso_chapa", "Chapa1", "cortes", 0)):
        assert R.motivo_bloqueio(m, ch) and R.nome_de(m, ch) is None
    assert R.motivo_bloqueio(m, ("plano", "Plano 1")) is None


def test_gravar_e_abrir_mantem_os_nomes_novos(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = _modelo()
    for ch, novo in ((("plano", "Plano 1"), "Nível do piso"), (("esboco", "Esboço1"), "Contorno da chapa"),
                     (("chapa", "Chapa1"), "Chapa de base"), (("trelica", "Torre-1"), "Torre do guindaste"),
                     (("acessorio", "Tampa1"), "Tampa do pilar"),
                     (("recurso_chapa", "Chapa de base", "furos_esboco", 0), "Furo do chumbador")):
        R.renomear(m, ch, novo)
    arq = tmp_path / "renomeado.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    e, e2 = S.esboco_do_modelo(m), S.esboco_do_modelo(m2)
    assert [p.nome for p in e2["planos"]] == ["Nível do piso"]
    assert ES.lista(e2) == ES.lista(e)
    assert [(ln.get("plano"), ln.get("esboco")) for ln in e2["linhas"]] == \
        [(ln.get("plano"), ln.get("esboco")) for ln in e["linhas"]]
    c2 = CH.lista(e2)[0]
    assert (c2["nome"], c2["esboco"], c2["furos_esboco"][0]["nome"], c2["furos_esboco"][0]["esboco"]) == \
        ("Chapa de base", "Contorno da chapa", "Furo do chumbador", "Contorno da chapa")
    assert {a.get("chapa") for a in m2.areas.values() if a.get("chapa")} == {"Chapa de base"}
    assert [t["nome"] for t in T3.lista(e2)] == ["Torre do guindaste"]
    assert sorted(T3.lista(e2)[0]["barras"]) == sorted(T3.lista(e)[0]["barras"])
    assert [a["nome"] for a in ACC.lista(e2)] == ["Tampa do pilar"]
    assert [s.get("t") for s in ES.lista(e2)] == [s.get("t") for s in ES.lista(e)]     # linha do tempo igual
    np.testing.assert_allclose(e2["planos"][0].origem, e["planos"][0].origem)
