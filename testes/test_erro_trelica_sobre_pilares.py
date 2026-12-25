"""Erro de 25/dez (usuários simulados, galpão): a Treliça na linha horizontal do alto dos pilares vinha CENTRALIZADA
(padrão do campo "Posição da treliça na linha"): com 1,2 m de altura os banzos ficavam a 4,4 e 5,6 m em vez de a
linha (5 m) ser o banzo superior, e o clique "no banzo" (na altura da linha) caía no cruzamento das diagonais.
Agora, treliça NOVA cuja 1ª linha é horizontal e apoiada em linhas que descem (pilares) passa a "Alinhada ao banzo
superior" — se o usuário não escolheu a posição. Linha solta, inclinada, editar uma treliça existente e o padrão
guardado no modelo (centro) não mudam."""
from nucleo import esboco as S
from nucleo import trelica3d as T3
from nucleo import trelica_geo as TG
from testes.test_chapas import app, j  # noqa: F401


def _linhas(com_pilares=True, dz=0.0):
    e = {"linhas": []}
    if com_pilares:
        S.nova_linha(e, (0, 0, 0), (0, 0, 5000))
        S.nova_linha(e, (12000, 0, 5000 + dz), (12000, 0, 0))
    S.nova_linha(e, (0, 0, 5000), (12000, 0, 5000 + dz))
    return e["linhas"]


def test_sobre_pilares():
    ls = _linhas()
    assert TG.sobre_pilares(ls, ls[-1]["id"])
    assert not TG.sobre_pilares(ls, ls[0]["id"])                    # o pilar (vertical)
    ls = _linhas(com_pilares=False)
    assert not TG.sobre_pilares(ls, ls[-1]["id"])                   # linha solta
    ls = _linhas(dz=1000.0)
    assert not TG.sobre_pilares(ls, ls[-1]["id"])                   # inclinada


def _abrir(j, monkeypatch, pilares=True, escolher=None):  # noqa: F811
    e = S.esboco_do_modelo(j.proj.sap)
    e["linhas"] = []
    if pilares:
        S.nova_linha(e, (0, 0, 0), (0, 0, 5000))
        S.nova_linha(e, (12000, 0, 5000), (12000, 0, 0))
    S.nova_linha(e, (0, 0, 5000), (12000, 0, 5000))
    j.ac_trelica.trigger()
    esb = j.esb
    if escolher:
        cb = esb.pfs.campos["ref_h"]
        k = cb.findData(escolher)
        cb.setCurrentIndex(k)
        cb.activated.emit(k)                                       # o usuário escolheu
    monkeypatch.setattr(esb, "linha_na_tela", lambda x, y, tol_px=10.0: len(esb.linhas) - 1)
    assert esb.clique_trelica(0, 0)
    return esb


def test_linha_nos_pilares_vira_banzo_superior(j, monkeypatch):  # noqa: F811
    esb = _abrir(j, monkeypatch)
    assert esb.pfs.valores()["ref_h"] == "cima"
    esb.pfs.definir("tubos", 2)
    esb.pfs.definir("h0", 1200.0)
    zs = [float(p[2]) for s in esb.segmentos_previa() if s[2] == "banzo" for p in s[:2]]
    assert max(zs) == 5000.0 and min(zs) == 3800.0


def test_sem_pilar_ou_escolhida_pelo_usuario_fica(j, monkeypatch):  # noqa: F811
    assert _abrir(j, monkeypatch, pilares=False).pfs.valores()["ref_h"] == "centro"
    j.esb.fechar_solda()
    assert _abrir(j, monkeypatch, escolher="centro").pfs.valores()["ref_h"] == "centro"


def test_padrao_guardado_continua_centro():
    assert T3.PADRAO.get("ref_h", TG.PADRAO_LINHA["ref_h"]) == "centro"   # modelos antigos sem ref_h
