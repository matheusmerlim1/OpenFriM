"""G da torção (E4, F9) na verificação AISC 360-16/22 como o SAP2000 26 usa: 11 200 ksi (77 221 MPa) fixo, não
E/(2(1 + ν)) do material.

Medido: erros-29 — Fe da torção do I com KLTB 0,6–2,0, com E 200 000 e com 210 000; erros-30 (bateria_sap_erros30) —
com ν = 0,2 o SAP2000 não muda o Pc nem a razão de nenhuma cantoneira simples ou dupla (treliças da bateria erros-11
e balanços curtos de abas esbeltas); a treliça de 2L só bate com 11 200 ksi (barras 13/17: 0,245261 igual) e, com o
c2 exato da E7 (aisc_cantoneira.C2_CANTONEIRA), os balanços esbeltos de L ficam iguais (< 1e-5) e os de 2L 0 a
−0,075 %. Na ASD 89 / API o SAP2000 usa o G DO MATERIAL (2L e U com ν = 0,2 só batem com E/(2(1 + ν))) — fica em
asd89. A DNV (γm) continua com o G do material."""
from __future__ import annotations

G_AISC = 11200 * 6.894757293168361
