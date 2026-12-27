"""erros-33: testes/usuarios/sap_comparar rodava o dimensionamento do SAP2000 com as combinações padrão DSTL1… (ASCE 7)
que o SAP2000 26 GERA ao escolher a norma num .$2k sem combinações de projeto marcadas (erros-32) — a razão do SAP
podia sair de uma combinação que o programa não tem. Agora, sem SteelDesign=Strength no .$2k (só Deflection não
conta), o runner aplica sap_rodar_norma.so_combos_do_arquivo; com combinações de resistência próprias marcadas
(galpão, pórtico) nada muda.

Medido no SAP2000 26 (andaime dos usuários simulados, 56 combinações EN, só ELS marcadas Deflection, ASD, malha 500 mm): as 92
razões com e sem DSTL são iguais (as ENU governam; sem padrão Quake) e as 52 barras que o programa verifica pela
AISC 360-16 batem (< 1e-5) com a abraçadeira rígida do .$2k. As 40 abraçadeiras (seção maciça) o SAP2000 também
verifica (razões ≤ 0,046); o programa as verifica pela EN 12811 (nucleo.abracadeiras), não pela AISC."""
import json
from pathlib import Path

from testes.usuarios.sap_comparar import resultados_of, tem_combos_projeto

AQUI = Path(__file__).with_name("usuarios")


def test_detecta_combinacoes_de_projeto():
    assert tem_combos_projeto(AQUI / "modelos" / "galpao.$2k")
    assert tem_combos_projeto(AQUI / "modelos" / "portico.$2k")
    assert not tem_combos_projeto(AQUI / "modelos" / "andaime.$2k")


def test_detecta_sem_tabela(tmp_path):
    p = tmp_path / "x.$2k"
    p.write_text('TABLE:  "JOINT COORDINATES"\n   Joint=1   XorR=0\nEND TABLE DATA\n', encoding="utf-8")
    assert not tem_combos_projeto(p)
    p.write_text('TABLE:  "COMBINATION DEFINITIONS"\n   ComboName=C1   CaseName=DEAD   ScaleFactor=1\n'
                 'TABLE:  "X"\n   SteelDesign=Strength\n', encoding="utf-8")
    assert not tem_combos_projeto(p)                        # SteelDesign fora da tabela não conta
    p.write_text('TABLE:  "COMBINATION DEFINITIONS"\n   ComboName=C1   SteelDesign=Deflection   CaseName=DEAD\n',
                 encoding="utf-8")
    assert not tem_combos_projeto(p)                        # só deslocamento: desliga a geração (inofensivo)


def test_andaime_razoes_iguais_ao_sap_sem_dstl(tmp_path):
    sap = json.loads((AQUI / "sap_andaime.json").read_text(encoding="utf-8"))
    of = resultados_of(AQUI / "modelos" / "andaime.$2k", tmp_path, abr_rigidas=True)
    comuns = [f for f in of["razoes"] if f in sap["razoes"]]
    assert len(comuns) == 52
    assert max(abs(of["razoes"][f] - sap["razoes"][f]) for f in comuns) < 1e-4
