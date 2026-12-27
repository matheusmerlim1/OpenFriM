"""G da torção (E4, F9) nas verificações AISC como o SAP2000 26 usa — não E/(2(1 + ν)) do material.

- AISC 360-16/22: G = 11 200 ksi (77 221 MPa) fixo (erros-29: Fe da torção do I com KLTB 0,6–2,0, com E 200 000 e com
  210 000; erros-30: dupla cantoneira — razões iguais só com ele, e com ν = 0,2 o SAP2000 não muda nenhuma razão da
  treliça de L nem da de 2L);
- AISC ASD 89 / API RP 2A: G = E/2,6 (ν = 0,3 fixo) — erros-30: com ν = 0,2 o SAP2000 não muda nenhuma razão das
  treliças de U, L e 2L, e a 2L só bate com E/2,6 (com 11 200 ksi sai 0,290371 × 0,290450).
A DNV (γm) continua com o G do material."""
from __future__ import annotations

G_AISC = 11200 * 6.894757293168361


def G_ASD(E: float) -> float:
    """G da torção na AISC ASD 89 / API RP 2A como o SAP2000 26: E/(2(1 + 0,3)), sem o ν do material."""
    return E / 2.6
