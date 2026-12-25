"""Status da verificação com número ou seta antes ("1,841 NÃO ATENDE", "  → NÃO ATENDE", "0,95 → ATENDE") saía em
português no en/es (25/dez): o motor de tradução (nucleo/idioma/motor.py) só tirava das pontas espaços, marcadores
e a numeração de capítulo ("1.2. Título", inteiro); número decimal e seta "→" ficavam colados ao texto e nenhuma
chave batia. Agora _NUM_SETA separa número decimal e/ou seta do início e "→" conta como marcador de ponta."""
import pytest

from nucleo.idioma import _ler


@pytest.mark.parametrize("cod, falha, ok, dec", [("en", "FAIL", "OK", "."), ("es", "NO CUMPLE", "CUMPLE", ",")])
def test_status_com_numero_ou_seta_antes(cod, falha, ok, dec):
    t = _ler(cod).t
    assert t("1,841 NÃO ATENDE") == f"1{dec}841 {falha}"
    assert t("  → NÃO ATENDE") == f"  → {falha}"
    assert t("0,95 → ATENDE") == f"0{dec}95 → {ok}"
    assert t("→ ATENDE") == f"→ {ok}"
    assert t("-0,5 NÃO ATENDE") == f"-0{dec}5 {falha}"


def test_numero_sem_texto_traduzivel_fica_como_esta():
    t = _ler("en").t
    assert t("1,841") == "1.841"
    assert t("→") == "→"
    assert t("1,5 xyzw") == "1.5 xyzw"                 # sem tradução: só o separador decimal
    assert t("1.2. NÃO ATENDE") == "1.2. FAIL"          # numeração de capítulo como antes
