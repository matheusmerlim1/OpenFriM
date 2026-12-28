"""Tempo r59 (3): as figuras novas de um relatório vão para UM arquivo de pacote (nucleo/pacote_cache) em vez de
.pkl + .png soltos — a memória seguinte noutro processo abria ~1 900 arquivos recém-gravados (antivírus na 1ª
leitura). Andaime do usuário simulado (56 combinações × 4 vistas, 946 figuras), 2ª memória noutro processo:
24,1 → 5,3 s. Os mesmos bytes; pacote apagado/truncado = figura desenhada de novo."""
import shutil
import threading

from interface.janela import cache_figuras as CF
from nucleo import cache_disco as CD
from nucleo import pacote_cache as PK
from nucleo.modelador import escrever_s2k
from testes.modelos_galpao import galpao
from testes.test_simulacoes import app, j  # noqa: F401


def test_pacote_ida_e_volta(tmp_path):
    PK.esquecer()
    esc = PK.Escritor(tmp_path, 2)
    t = threading.Thread(target=lambda: [esc.parte(f"c{k}", 1, bytes([k]) * 50) for k in range(20)])
    t.start()
    for k in range(20):
        esc.parte(f"c{k}", 0, f"m{k}".encode())
    t.join()
    esc.parte("solta", 0, b"so metade")                   # sem a 2ª parte: fica de fora
    arq = esc.fechar()
    assert arq is not None and arq.exists() and not esc.tmp.exists()
    esc.parte("tarde", 0, b"x")
    esc.parte("tarde", 1, b"y")                           # depois de fechar: ignorado
    PK.esquecer()
    assert PK.ler(tmp_path, "c7") == (b"m7", bytes([7]) * 50)
    assert PK.tem(tmp_path, "c19") and not PK.tem(tmp_path, "solta") and not PK.tem(tmp_path, "tarde")
    novo = PK.Escritor(tmp_path, 2)                       # o mais novo vence
    novo.parte("c7", 0, b"M")
    novo.parte("c7", 1, b"P")
    novo.fechar()
    assert PK.ler(tmp_path, "c7") == (b"M", b"P")         # já no índice deste processo
    PK.esquecer()
    assert PK.ler(tmp_path, "c7") == (b"M", b"P") and PK.ler(tmp_path, "c8") == (b"m8", bytes([8]) * 50)
    arq.unlink()                                          # pacote apagado (poda): não há mais
    assert PK.ler(tmp_path, "c8") is None
    PK.esquecer()                                         # (a data de uso é marcada 1× até esquecer())
    assert not PK.tem(tmp_path, "c8")
    PK.esquecer()


def test_pacote_invalido_ou_vazio(tmp_path):
    PK.esquecer()
    assert PK.Escritor(tmp_path, 1).fechar() is None and not list(tmp_path.iterdir())
    esc = PK.Escritor(tmp_path, 1)
    esc.parte("a", 0, b"abc")
    arq = esc.fechar()
    arq.write_bytes(arq.read_bytes()[:-3])                # truncado
    (tmp_path / f"x{PK.EXT}.tmp").write_bytes(b"lixo")    # largado por queda
    PK.esquecer()
    assert PK.ler(tmp_path, "a") is None and PK.ler_indice(arq) is None
    PK.esquecer()


def _memoria(j, saida, combos):
    j.gerar_relatorio({"word": saida}, combos, ["Deformada", "Esforço M3"], {"titulo": "T"})
    return {p.name: p.read_bytes() for p in sorted((saida.parent / "imagens").glob("*.png"))}


def test_memoria_em_pacote_e_outro_processo(j, tmp_path, monkeypatch):  # noqa: F811
    CF.limpar_sessao()
    j.abrir(str(escrever_s2k(galpao(2, 4, n_combos=3, n_strength=1), tmp_path / "g.$2k")))
    combos = list(j.proj.sap.combos)
    j._rodaram(j._rodar_varias(combos, "1a", "interno"))
    saida = tmp_path / "mc.docx"
    cache = CD.pasta_padrao(saida) / "figuras"
    try:
        img1 = _memoria(j, saida, combos)
        pacotes = list(cache.glob(f"*{PK.EXT}"))
        assert len(pacotes) == 1 and not list(cache.glob("*.png")) and not list(cache.glob("*.pkl"))
        assert len(PK.ler_indice(pacotes[0])) >= 4
        CF.limpar_sessao()                                # "outro processo": nem sessão nem índice lido
        PK.esquecer()
        desenhos = []
        orig_d = type(j).desenhar
        monkeypatch.setattr(type(j), "desenhar", lambda self, *a, **k: (desenhos.append(1), orig_d(self, *a, **k))[1])
        assert _memoria(j, saida, combos) == img1 and not desenhos   # do pacote: os mesmos bytes
        assert len(list(cache.glob(f"*{PK.EXT}"))) == 1               # nada novo: nenhum pacote a mais
        monkeypatch.undo()
        CF.limpar_sessao()
        PK.esquecer()
        pacotes[0].unlink()                               # pacote apagado: desenha de novo
        monkeypatch.setattr(type(j), "desenhar", lambda self, *a, **k: (desenhos.append(1), orig_d(self, *a, **k))[1])
        assert _memoria(j, saida, combos).keys() == img1.keys() and desenhos
    finally:
        CD.desativar(j.proj)
        CF.limpar_sessao()
        PK.esquecer()
        shutil.rmtree(cache.parent, ignore_errors=True)


def test_escalas_em_pacote_e_soltas_de_antes(tmp_path, monkeypatch):
    """Tempo r59 (4): as escalas de cores (nucleo/legenda_cache) também num pacote — a 2ª memória noutro processo
    abria ~150 PNG recém-gravados (~0,45 s). As soltas de antes continuam valendo; os mesmos bytes."""
    from nucleo import legenda_cache as LC
    from nucleo import pptx_analises as PA
    leg = {"titulo": "N (kN)", "mapa": "jet", "lo": -1.0, "hi": 2.0, "n_cores": 12, "acima": False,
           "notas": {-1.0: "-1", 2.0: "2"}, "maxmin_txt": "Máx.: 2  Mín.: -1"}
    LC._memo.clear()
    PK.esquecer()
    with LC.ativa(tmp_path / "c"):
        PA.legenda_png(leg, tmp_path / "a.png")
        LC.pronta("feita-no-processo", b"PNG")            # a do processo das escalas também vai ao pacote
        assert LC.arquivo("x") is None                    # o processo não grava PNG solto
    pasta = tmp_path / "c" / "legendas"
    assert not list(pasta.glob("*.png")) and len(list(pasta.glob(f"*{PK.EXT}"))) == 1
    LC._memo.clear()
    PK.esquecer()                                         # "outro processo"
    ch = LC.chave(leg, 520)
    (pasta / "solta.png").write_bytes(b"antiga")
    with LC.ativa(tmp_path / "c"):
        assert LC.ler(ch) == (tmp_path / "a.png").read_bytes() and LC.ler("feita-no-processo") == b"PNG"
        assert LC.ler("solta") == b"antiga"
    assert len(list(pasta.glob(f"*{PK.EXT}"))) == 1       # nada novo: nenhum pacote a mais
    LC._memo.clear()
    PK.esquecer()
