"""Cobertura da tradução (24/dez): ferramentas/idioma_cobertura.py contava como "sem tradução" ~1 000 textos que
nunca aparecem traduzidos (tabelas do .$2k, comandos do OpenSees/Code_Aster, fórmulas do SMath, nomes de norma,
atalhos, cores, caminhos, expressões regulares) e escondia no meio deles os que o usuário vê. As regras de
ferramentas/idioma_ignorar.json separam os internos; os visíveis continuam na lista."""
import importlib.util
from pathlib import Path

ARQ = Path(__file__).resolve().parent.parent / "ferramentas" / "idioma_cobertura.py"


def _cob():
    spec = importlib.util.spec_from_file_location("idioma_cobertura", ARQ)
    cob = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cob)
    return cob


INTERNOS = ["#b0bec5", "JOINT COORDINATES", "Ctrl+Shift+S", "C:\\Program Files\\SOLIDWORKS Corp\\SOLIDWORKS",
            "AISC16M.xml", "(\\S+?):", "r.x = sqrt(I.x/A) = sqrt({}/{}) = {}'mm", "E = {}'MPa",
            "L.p = 1.76*r.y*sqrt(E/F.y)", "DEBUT(LANG='FR')", "model BasicBuilder -ndm 3 -ndf 6", "set NOS {{{}}}",
            "NBR 8800:2008", "ABNT NBR 7190-1:2022", "DNV-ST-N001 Sec. 16", "AISC 360-16"]
VISIVEIS = ["removido no SOLIDWORKS (sem equivalente)", "O arquivo não tem configurações do SOLIDWORKS (chaves "
            "Software\\SolidWorks\\SOLIDWORKS <ano>).", "SOLIDWORKS {} ({}): {} atalho(s) de teclado",
            "clique dentro do contorno", "pilares, vigas e lajes por esta norma", "Salvar como…", "Teclado",
            "ATENÇÃO"]


def test_internos_e_visiveis():
    cob = _cob()
    assert [s for s in INTERNOS if not cob.interno(s)] == []
    assert [s for s in VISIVEIS if cob.interno(s, "interface/tela.py")] == []


def test_arquivo_de_formato_so_ignora_texto_sem_portugues():
    cob = _cob()
    fmt = "nucleo/sap/leitura.py"
    assert cob.interno("Frame Loads Distributed", fmt) and cob.interno("LinStatic", fmt)
    assert not cob.interno("Frame Loads Distributed", "interface/tela.py")
    assert not cob.interno("seção sem material no arquivo", fmt) and not cob.interno("barra sem secao", fmt)
    chaves = "nucleo/atalhos_sw_mapa.py"                     # chaves "Categoria/Nome" do diálogo de atalhos
    assert cob.interno("Arquivo/Salvar como", chaves) and not cob.interno("Arquivo/Salvar como", "interface/x.py")
    assert not cob.interno("removido no SOLIDWORKS (sem equivalente)", chaves)


def test_textos_nao_lista_os_internos(tmp_path):
    cob = _cob()
    (tmp_path / "interface").mkdir()
    (tmp_path / "interface" / "tela.py").write_text(
        'A = "Texto inédito do teste"\nB = "#ff00aa"\nC = "Ctrl+Shift+K"\nD = "NBR 8800:2008"\n'
        'def f(n):\n    return f"E.x = sqrt({n}/2) = {n}\'mm", f"Outra mensagem {n} nova"\n', encoding="utf-8")
    ex, mo = cob.textos(tmp_path)
    assert ex == ["Texto inédito do teste"] and mo == ["Outra mensagem {} nova"]


def test_interface_sem_texto_visivel_sem_traducao():
    """Tudo o que a interface mostra tem tradução en/es (24/dez: 286 textos da interface traduzidos — atalhos do
    SOLIDWORKS, exclusão com dependentes, referências externas, membro estrutural, desenho de perfil…)."""
    cob = _cob()
    raiz = ARQ.parent.parent
    for cod in ("en", "es"):
        f = cob.faltando(cod)
        falta = set(f["exato"]) | set(f["modelos"])
        ex, mo = cob.textos(raiz, pastas=("interface",))
        assert [s for s in ex + mo if s in falta] == [], cod


def test_erros_de_referencia_traduzidos(monkeypatch):
    """Mensagens de erro de referência do núcleo (nucleo/dependencias) em en/es (24/dez)."""
    from nucleo import idioma as I
    for cod, esperado in (("en", "Member M1: L3 was deleted (2 member(s) without the line)"),
                          ("es", "Miembro M1: L3 fue eliminada (2 barra(s) sin la línea)")):
        monkeypatch.setenv("OPENFRIM_IDIOMA", cod)
        I.carregar()
        assert I._tr().t("Membro M1: L3 foi excluída (2 barra(s) sem a linha)") == esperado
    monkeypatch.delenv("OPENFRIM_IDIOMA")
    I.carregar()
