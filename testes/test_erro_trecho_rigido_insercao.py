"""Erros-19 (26/dez), REGISTRO sem correção (aguarda decisão): origem do resíduo de 0,5 % nos momentos da treliça de
cantoneiras × SAP2000 26 (o que sobrava no Cb da 360-22, erros-18: até 1,5 % na barra 26).

Não é a regra do Cb, nem a deformação por cortante (A2Mod = A3Mod = 0 nos dois: a mesma diferença), nem o peso próprio,
nem as propriedades (Cw, AS2, AS3, J e I23 do SAP2000 = os do programa). É o PONTO DE INSERÇÃO: com card=10
(centroide) os momentos do programa e do SAP2000 batem em 10⁻⁴; com o da bateria (talão no nó, offset ~19 mm) ficam
até 0,8 % (do maior momento da barra) diferentes. O trecho rígido da 1ª ordem (nucleo/sap/mastan.RIGIDO_FATOR = 30 ×
a maior barra) é flexível demais à ROTAÇÃO num trecho curto (E·I/L e G·J/L do trecho só ~10³ × os da barra): com o
trecho 100 × mais rígido o programa bate com o SAP2000 em 2·10⁻⁴. Mexer nisso muda a 1ª ordem de todo modelo com ponto
de inserção ou joint offset (o galpão de U no ponto cardinal 9, por exemplo) — e mastan.py é da rodada de tempo —:
fica para o usuário decidir. Valores do SAP2000 em erro_trecho_rigido_insercao_sap.json."""
import json
from pathlib import Path

from nucleo.sap import mastan as MS
from testes import bateria_sap_modelos as M

SAP = json.loads(Path(__file__).with_name("erro_trecho_rigido_insercao_sap.json").read_text(encoding="utf-8"))["casos"]


def _pior(tmp_path, card: int, fator: float | None = None, monkeypatch=None) -> float:
    """Maior |M_OF − M_SAP| ÷ maior |M| do SAP2000 na barra (M2 e M3, todas as estações), na treliça inteira."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    if fator is not None:
        d = list(MS.montar_mastan.__defaults__)
        d[2] = fator                                        # (trecho_max, dam, rigido_fator, …)
        monkeypatch.setattr(MS.montar_mastan, "__defaults__", tuple(d))
    tmp_path.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(M.trelica_l(card=card), tmp_path / "m.$2k"), tmp_path / "p")
    rod = pj.rodar("C1", "1a", motor="interno")
    of: dict = {}
    for r in pj.esforcos(rod):
        of.setdefault(str(pj.sap.nome_barra(r["Frame"])), []).append(r)
    pior = 0.0
    for f, xs in SAP[f"card{card}"].items():
        ref = max(max(abs(x[2]), abs(x[3])) for x in xs) or 1.0
        for st, _, m2, m3 in xs:
            r = min(of[f], key=lambda r: abs(r["Station"] - st))
            pior = max(pior, abs(r["M2"] * 1e6 - m2) / ref, abs(r["M3"] * 1e6 - m3) / ref)
    return pior


def test_no_centroide_os_momentos_batem_com_o_sap(tmp_path):
    assert _pior(tmp_path, 10) < 2e-4


def test_com_ponto_de_insercao_o_trecho_rigido_da_1a_ordem_pesa(tmp_path, monkeypatch):
    atual = _pior(tmp_path / "a", 1)
    assert 3e-3 < atual < 1e-2                             # pendente: até 0,8 % (RIGIDO_FATOR = 30)
    assert _pior(tmp_path / "b", 1, 100 * MS.RIGIDO_FATOR, monkeypatch) < 3e-4      # trecho 100 × mais rígido


def test_rigido_fator_continua_30():
    assert MS.RIGIDO_FATOR == 30.0                         # se mudar: rever os limites acima e o galpão
