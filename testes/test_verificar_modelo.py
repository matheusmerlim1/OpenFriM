"""Verificar modelo — núcleo (nucleo/verificar_modelo.py e nucleo/verificar_rigidez.py, pedido de 22/dez): fixação
(apoio, 3 translações, mecanismo pela rigidez), carga aplicada, material e perfil escolhidos e atribuídos, e onde há
carga: nó ligado a barra, barra com perfil e material."""
import numpy as np

from nucleo import conferir_entradas as CE
from nucleo import modelador as M
from nucleo import verificar_modelo as VM
from nucleo import verificar_rigidez as VR


def _portico(apoio="Engaste"):
    """Pórtico plano em XZ, pés engastados, carga distribuída na viga: pronto para rodar."""
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, 0, z) for x, z in ((0, 0), (0, 3000), (4000, 3000), (4000, 0))]
    fs = [M.adicionar_barra(m, n[k], n[k + 1], "T48") for k in range(3)]
    for j in (n[0], n[3]):
        M.definir_apoio(m, j, M.APOIOS[apoio])
    m.padroes["SC"] = M.Padrao("SC")
    M.carga_distribuida(m, "SC", fs[1], "Gravity", 2.0)
    M.definir_combinacao(m, "C1", [("SC", 1.4)])
    return m, n, fs


def _erros(itens):
    return [x for x in itens if x["nivel"] == "erro"]


def test_modelo_ok_pronto_para_rodar():
    m, _, _ = _portico()
    itens = VM.verificar(m)
    assert itens == [], [x["texto"] for x in itens]
    assert VM.pronto(itens) and VM.resumo(itens) == "Modelo pronto para rodar"
    assert VR.mecanismos(m) == []


def test_sem_apoio():
    m, n, _ = _portico()
    m.restricoes.clear()
    e = _erros(VM.verificar(m))
    assert any(x["tipo"] == "apoio" and "Nenhuma fixação" in x["texto"] for x in e)
    assert not any(x["texto"] == "nenhum apoio definido" for x in e)           # o do validar não sai repetido
    assert not VM.pronto(e) and "Corrija antes de rodar" in VM.resumo(e)


def test_apoios_alinhados_mecanismo():
    """Rótulas nos dois pés (alinhados em X): o pórtico gira em torno do eixo X que passa por eles."""
    m, n, fs = _portico("Rótula (fixo)")
    e = _erros(VM.verificar(m))
    it = next(x for x in e if "mecanismo" in x["texto"].lower())
    assert "giro em torno de X" in it["texto"] and set(it["barras"]) == set(fs)
    r = VR.mecanismos(m)                                  # a rigidez acha o mesmo movimento
    assert len(r) == 1 and "giro em torno de X" in r[0]["texto"] and set(r[0]["nos"]) == {n[1], n[2]}


def test_mecanismo_interno_que_o_corpo_rigido_nao_ve():
    """Pés engastados mas as colunas rotuladas na base (M2, M3): os apoios prendem tudo (gdl_livres não vê nada),
    e o quadro ainda gira em torno da linha dos pés — só a matriz de rigidez mostra. Antes o solver dava metros."""
    m, n, fs = _portico()
    M.definir_rotulas(m, fs[0], ("M2I", "M3I"), ())
    M.definir_rotulas(m, fs[2], (), ("M2J", "M3J"))
    assert CE.gdl_livres(m, n) == []
    it = next(x for x in _erros(VM.verificar(m)) if x["texto"].startswith("Mecanismo"))
    assert "giro em torno de X" in it["texto"] and it["tipo"] == "apoio" and set(it["barras"]) == set(fs)
    assert VM.verificar(m, rigidez=False) == []           # sem a rigidez (Rodar em modelo grande) passaria


def test_mecanismo_interno_modelo_grande_caminho_esparso(monkeypatch):
    m, n, fs = _portico()
    monkeypatch.setattr(VR, "DENSO_MAX", 2)               # força a iteração inversa em bloco (LU esparsa)
    assert VR.mecanismos(m) == []
    M.definir_rotulas(m, fs[0], ("M2I", "M3I"), ())
    M.definir_rotulas(m, fs[2], (), ("M2J", "M3J"))
    r = VR.mecanismos(m)
    assert len(r) == 1 and "giro em torno de X" in r[0]["texto"]


def test_sem_carga_e_so_peso_proprio():
    m, _, _ = _portico()
    del m.padroes["SC"]
    m.combos.clear()
    itens = VM.verificar(m)                               # só o DEAD com peso próprio: aviso, pode rodar
    assert VM.pronto(itens) and any("Só o peso próprio" in x["texto"] for x in itens)
    m.padroes["DEAD"].peso_proprio = 0.0
    e = _erros(VM.verificar(m))
    assert any(x["tipo"] == "carga" and "Nenhuma carga aplicada" in x["texto"] for x in e)


def test_sem_material():
    m, _, fs = _portico()
    m.materiais.clear()
    e = _erros(VM.verificar(m))
    assert any("Nenhum material definido" in x["texto"] for x in e)
    it = next(x for x in e if x["texto"].startswith("Perfil T48: material"))
    assert set(it["barras"]) == set(fs)
    assert not any(x["texto"].startswith("seção T48: material") for x in e)   # o do validar não repete


def test_sem_perfil():
    m, _, fs = _portico()
    m.secoes.clear()
    e = _erros(VM.verificar(m))
    assert any("Nenhum perfil / treliça / chapa" in x["texto"] for x in e)
    it = next(x for x in e if "sem perfil definido" in x["texto"])
    assert set(it["barras"]) == set(fs)
    assert not any(x["texto"].startswith("Mecanismo") for x in e)       # a rigidez nem roda sem perfil


def test_barra_sem_secao_e_carga_nela():
    m, n, fs = _portico()
    m.barras[fs[1]]["secao"] = "NAO_EXISTE"
    M.carga_nodal(m, "SC", n[1], (0, 0, -1000.0, 0, 0, 0))
    e = _erros(VM.verificar(m))
    assert any("sem perfil definido" in x["texto"] and x["barras"] == [fs[1]] for x in e)
    assert any(x["tipo"] == "carga" and "barra(s) sem perfil" in x["texto"] and x["barras"] == [fs[1]] for x in e)
    assert not any(x["texto"].startswith(f"barra {fs[1]}: seção") for x in e)


def test_no_carregado_sem_barra():
    m, n, fs = _portico()
    solto = M.adicionar_no(m, 9000, 0, 0)
    M.carga_nodal(m, "SC", solto, (0, 0, -1000.0, 0, 0, 0))
    e = _erros(VM.verificar(m))
    assert any(x["nos"] == [solto] and "fica no ar" in x["texto"] for x in e)


def test_no_carregado_so_com_barras_sem_perfil():
    m, n, fs = _portico()
    a = M.adicionar_no(m, 4000, 0, 5000)
    f = M.adicionar_barra(m, n[2], a, "T48")
    m.barras[f]["secao"] = None
    M.carga_nodal(m, "SC", a, (0, 0, -1000.0, 0, 0, 0))
    e = _erros(VM.verificar(m))
    assert any(x["nos"] == [a] and x["barras"] == [f] and "só a barra(s) sem perfil" in x["texto"] for x in e)


def test_mantem_o_conferir_entradas():
    m, _, fs = _portico()
    p = m.padroes["SC"]
    p.pontos.append(M.CargaPonto(fs[1], np.array([0, 0, -1.0]), 6000.0, 1000.0))      # fora da barra
    assert any("6000 mm do nó I, fora" in x["texto"] for x in VM.verificar(m))
