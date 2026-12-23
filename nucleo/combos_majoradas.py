"""Combinação "já majorada (ELU)": decide se o concreto e a sapata aplicam γf = 1,4 aos esforços (decisão de 23/dez).

Antes o γf ia em TODAS as combinações sempre que a norma do aço era de tensões admissíveis (ASD): combinação que o
usuário já tinha majorado (ex.: as últimas da NBR, ×1,4) era majorada duas vezes. Agora cada combinação tem a marca
m.combos[nome]["majorada"] (True/False; ausente = não informada), gravada no .$2k na tabela própria
"OPENSEES INTERFACE - COMBINACOES" (coluna Majorada, nucleo.combos_descricao).

Valor padrão quando a marca não foi informada (heurística, nesta ordem):
1. origem: as combinações criadas pelos geradores de estado-limite último (NBR 8800, NBR 14762, DNV-OS-C101) já
   gravam majorada=True; as de tensões admissíveis (AISC ASD 89, API RP 2A-WSD) gravam False (nucleo.comparacao);
2. fatores: a combinação expandida até os padrões tem fator ≥ 1,2 numa carga permanente (tipo Dead/Super Dead ou
   peso próprio) ou fator ≥ 1,4 em qualquer carga → já é de cálculo (1,2·D + 1,6·L, 1,4·D, NBR 1,25·G + 1,5·Q…);
3. sem carga permanente na combinação e sem fator ≥ 1,4 (nada a concluir pelos fatores): vale a norma do aço do
   modelo — majorada nas de estados-limites (LRFD, NBR 8800, DNV), de serviço nas de tensões admissíveis;
4. senão: combinação de serviço (o concreto e a sapata aplicam γf = 1,4 na flexão, cortante, punção e ancoragem).
Solo, tombamento e escorregamento da sapata usam a carga de serviço: a de uma combinação majorada é ÷ 1,4."""
from __future__ import annotations

PERM_MIN, QUALQUER_MIN = 1.2, 1.4          # fatores a partir dos quais a combinação já é de cálculo (item 2 acima)
_TOL = 1e-6


def _permanentes(m) -> set:
    from nucleo.normas.combinacoes import categoria
    return {nm for nm, p in (getattr(m, "padroes", None) or {}).items() if categoria(getattr(p, "tipo", ""), p.peso_proprio) == "G"}


def pelos_casos(m, casos) -> bool | None:
    """Itens 2 e 4 da heurística para [(padrão ou combinação, fator)] (ainda não gravada: diálogo Combinação);
    None se não dá para concluir (item 3)."""
    from nucleo.sap.modelo_sap import expandir
    try:
        base = [x for p, f in casos for x in expandir(m, p, f)]
    except (ValueError, AttributeError):          # modelo parcial (sem padrões/combinações)
        return None
    perm = _permanentes(m)
    if any(abs(f) >= QUALQUER_MIN - _TOL for _, f in base):
        return True
    fp = [abs(f) for p, f in base if p in perm]
    if any(f >= PERM_MIN - _TOL for f in fp):
        return True
    return False if fp else None


def pelos_fatores(m, nome: str) -> bool | None:
    """pelos_casos da combinação gravada (ou do padrão/caso de carga com esse nome, fator 1)."""
    return pelos_casos(m, [(nome, 1.0)])


def _pela_norma(m) -> bool:
    try:
        from nucleo.normas import NORMAS, metodo_do_modelo, norma_do_modelo
        return bool(NORMAS[norma_do_modelo(m)]["majoradas"](metodo_do_modelo(m)))
    except (KeyError, TypeError, AttributeError):
        return False


def sugerida_casos(m, casos) -> bool:
    """Marca sugerida para cargas/fatores ainda não gravados (diálogo Combinação)."""
    r = pelos_casos(m, casos)
    return _pela_norma(m) if r is None else r


def padrao(m, nome: str, norma_majorada: bool | None = None) -> bool:
    """Marca sugerida para a combinação (quando o usuário não a informou). norma_majorada: o item 3 já resolvido
    por quem chama (norma/método do aço da verificação); None = os do modelo."""
    r = pelos_fatores(m, nome)
    if r is not None:
        return r
    return _pela_norma(m) if norma_majorada is None else bool(norma_majorada)


def informada(m, nome: str) -> bool | None:
    """A marca gravada na combinação (None = não informada)."""
    v = ((getattr(m, "combos", None) or {}).get(nome) or {}).get("majorada")
    return None if v is None else bool(v)


def majorada(m, nome: str, norma_majorada: bool | None = None) -> bool:
    """A marca gravada na combinação ou, sem ela, a sugerida (padrao)."""
    v = informada(m, nome)
    return v if v is not None else padrao(m, nome, norma_majorada)


def gama_f(m, nome: str, gf_norma: float, norma_majorada: bool | None = None) -> float:
    """γf a aplicar aos esforços da combinação no concreto/sapata: 1 se já majorada, senão o da norma (1,4)."""
    return 1.0 if majorada(m, nome, norma_majorada) else float(gf_norma)


def _lista(nomes, n_max: int = 12) -> str:
    return ", ".join(nomes[:n_max]) + (f" e mais {len(nomes) - n_max}" if len(nomes) > n_max else "")


def texto_memoria(gfs: dict, n=lambda x: f"{x:.2f}".replace(".", ",")) -> list[str]:
    """Frases da memória: {combo: γf aplicado} → quais combinações o programa majorou e quais já vinham majoradas."""
    ja = sorted(c for c, g in gfs.items() if g == 1.0)
    serv = sorted((c, g) for c, g in gfs.items() if g != 1.0)
    partes = []
    if serv:
        partes.append(f"Combinações de serviço ({_lista([c for c, _ in serv])}): esforços majorados por "
                      f"γf = {n(serv[0][1])}.")
    if ja:
        partes.append(f"Combinação já majorada (ELU) ({_lista(ja)}): esforços usados como saem da análise.")
    return partes
