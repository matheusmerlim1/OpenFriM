"""Condição inicial dos casos de carga do SAP2000 (InitialCond de LOAD CASE DEFINITIONS) — caça erros-39.

Antes o campo era ignorado: o caso não linear que continua de outro (InitialCond = caso) entrava só com as próprias
cargas. Medido no SAP2000 26 (testes/bateria_sap_erros39, pilar engastado com PA = 300 kN no caso CA e PB = 10 kN
em X no caso CB):
- NonStatic com InitialCond = NonStatic: o resultado é o estado final do caso inicial + as cargas dele — reações
  300 e 10 kN (sem P-Δ U1 13,39 mm; com P-Δ nos dois, 15,94 mm = P-Δ da soma). Aqui o caso vira a soma dos padrões
  dele e dos do inicial (modelo_sap.expandir), e a análise escolhida (1ª ordem, P-Δ) faz o resto;
- LinStatic com InitialCond = caso não linear: só a RIGIDEZ do fim do inicial (com P-Δ: U1 15,94 mm e reação só de
  PB): o programa não tem essa rigidez separada das cargas — aviso; o caso fica com as próprias cargas;
- estágios (StagedConst): a licença do SAP2000 desta máquina não roda o caso (status "Not run", sem resultados) —
  continua só para gravar.
O nome do inicial fica em m.casos[c]["inicial"] e volta ao .$2k. A não linearidade geométrica do caso não linear
(GeoNonLin de CASE - STATIC 4 - NONLINEAR PARAMETERS: None, P-Delta, P-Delta plus Large Displacements) fica em
m.casos[c]["geo"] e também volta (antes o .$2k gravado não tinha a tabela: o caso voltava sem P-Δ)."""
from __future__ import annotations


def ler(m, T: dict, aviso=lambda t: None) -> None:
    """m.casos[c]["inicial"] = caso de InitialCond (≠ Zero), se ele existe; avisos do que o programa não faz."""
    for r in T.get("CASE - STATIC 4 - NONLINEAR PARAMETERS", []) or []:
        if r.get("Case") in m.casos and r.get("GeoNonLin"):
            m.casos[r["Case"]]["geo"] = str(r["GeoNonLin"])
    lin = []
    for r in T.get("LOAD CASE DEFINITIONS", []) or []:
        c, ini = r.get("Case"), str(r.get("InitialCond", "Zero") or "Zero")
        if c not in m.casos or ini in ("Zero", ""):
            continue
        if ini not in m.casos:
            aviso(f"caso {c}: condição inicial '{ini}' não existe (ignorada)")
            continue
        m.casos[c]["inicial"] = ini
        if m.casos[c]["tipo"] != "NonStatic":
            lin.append(c)
    if lin:
        aviso(f"{len(lin)} caso(s) linear(es) com a rigidez do fim de um caso não linear ({', '.join(lin[:5])}): "
              "o programa usa a rigidez da análise escolhida, sem a do caso inicial")

