"""Organização r30: arquivos do núcleo mexidos na rodada sem linhas acima de 120 caracteres e no máximo 400 linhas
(nucleo/normas/__init__.py e nucleo/normas/aisc360_16.py tinham comentários e chamadas longas)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVOS = ("nucleo/normas/__init__.py", "nucleo/normas/aisc360_16.py")


def test_linhas_curtas():
    for a in ARQUIVOS:
        linhas = (RAIZ / a).read_text(encoding="utf-8").splitlines()
        assert len(linhas) <= 400, a
        longas = [i for i, li in enumerate(linhas, 1) if len(li) > 120]
        assert not longas, (a, longas)


def test_aviso_sem_tipo_mesmo_texto():
    """O aviso partido em três pedaços continua sendo o mesmo texto (a chave da tradução)."""
    from nucleo.conversor_sap import Padrao
    from nucleo.normas import gerar_combinacoes
    pads = {"DEAD": Padrao("DEAD", 1.0, tipo="Dead"), "X": Padrao("X", 0.0, tipo="")}
    av = gerar_combinacoes("NBR 8800:2008", pads).avisos[0]
    assert av == ("1 padrão(ões) sem tipo (Dead/Live/Wind…): X — tratados como permanente se têm peso próprio, "
                  "senão como sobrecarga. Ajuste na aba Cargas.")
