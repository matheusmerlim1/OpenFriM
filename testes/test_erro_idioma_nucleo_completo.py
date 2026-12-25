"""Tradução do núcleo completa (25/dez): depois dos textos com acento/palavra portuguesa (test_erro_idioma_nucleo),
os 457 restantes sem acento foram triados um a um — todos internos: símbolos e fórmulas de norma (Mcx, Fcr, Npl,d),
comandos do SOLIDWORKS em inglês, tabelas/colunas no padrão do SAP2000, estilos do Word, fontes, mapas de cor,
citações de norma; as chaves do .$2k que parecem português (Peso, Secao, Padrao, Nao…) ficam internas SÓ nos arquivos
onde são chave (por_arquivo), nunca por arquivo inteiro em "formatos" (esconderia textos visíveis sem acento como
Cortante, Deformada, Superior). Daqui em diante, todo texto novo do código tem tradução ou regra explícita."""
import importlib.util
from pathlib import Path

ARQ = Path(__file__).resolve().parent.parent / "ferramentas" / "idioma_cobertura.py"


def _cob():
    spec = importlib.util.spec_from_file_location("idioma_cobertura", ARQ)
    cob = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cob)
    return cob


def test_nenhum_texto_sem_traducao_nem_regra():
    cob = _cob()
    for cod in ("en", "es"):
        f = cob.faltando(cod)
        assert f["exato"] == [] and f["modelos"] == [], (cod, (f["exato"] + f["modelos"])[:15])


def test_chave_do_s2k_so_e_interna_no_proprio_arquivo():
    cob = _cob()
    assert cob.interno("Peso", "nucleo/lingas.py") and cob.interno("Secao", "nucleo/esboco_modelo/membro_grupos.py")
    for s in ("Peso", "Secao", "Padrao", "Nao", "Local", "Documento"):
        assert not cob.interno(s, "nucleo/x_novo.py"), s          # noutro arquivo volta a ser cobrado


def test_visiveis_sem_acento_continuam_cobrados():
    cob = _cob()
    for s in ("Cortante", "Deformada", "Superior", "Inferior", "Combinação {}", "Barra sem seção"):
        assert not cob.interno(s, "nucleo/x_novo.py"), s


def test_simbolos_e_nomes_externos_sao_internos():
    cob = _cob()
    for s in ("Mcx", "Npl,d", "NSd/NRd", "Smart Dimension", "Station (mm)", "Table Grid", "Viridis", "kN, kN·m, mm, MPa"):
        assert cob.interno(s, "nucleo/x_novo.py"), s


def test_memorias_nao_sao_formato_de_troca(monkeypatch):
    """As memórias estavam em "formatos" e escondiam texto visível sem acento: "ASD (D2, escoamento)" no SMath do
    andaime e "(H2-1; x, y = eixos principais w, z)" na memória do Word saíam em português no en/es."""
    cob = _cob()
    for rel in ("nucleo/memoria_calculo/detalhes.py", "nucleo/passo/base.py", "nucleo/memoria_andaime_sm.py"):
        assert rel not in cob._IGN[1], rel
    from nucleo import idioma as I
    for cod, esperado in (("en", "ASD (D2, yielding)"), ("es", "ASD (D2, fluencia)")):
        monkeypatch.setenv("OPENFRIM_IDIOMA", cod)
        I.carregar()
        assert I.texto("ASD (D2, escoamento)") == esperado
        assert "princip" in I.texto("  (H2-1; x, y = eixos principais w, z)")
    monkeypatch.delenv("OPENFRIM_IDIOMA")
    I.carregar()
