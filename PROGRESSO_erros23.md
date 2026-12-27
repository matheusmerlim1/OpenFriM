# erros-23
- (1) textos mola/nó interno: feito
- (2) regressão atrito × mecanismo (819166b): feito
- (3) limiar da H1.3 (Mry/Mcy ≤ 0,001 como SAP 26; era 0,05) + runner P-Delta pela OAPI (vigia de abertura 40 s) + P-Delta plano/espacial × SAP iguais: feito (test_erro_h13_limiar_sap, test_erro_pdelta_sap)
- próximo: (4) envoltórias/combinações com fator negativo × SAP; (5) flambagem mola V3 macia (xfail test_erro_mola_ptv_sap)
- (4) envoltória marcada p/ aço = passos Max/Min do SAP (nucleo/normas/envoltoria_aco.py; combos_aco expande; antes verificava TODAS as combinações) + fatores negativos C1..C5 × SAP iguais: feito (test_erro_envoltoria_sap)
- próximo: (5) flambagem mola V3 macia (xfail test_erro_mola_ptv_sap)
- (5) mola V3 macia: INVESTIGADO, não corrigido (aguarda decisão). SAP não monótono em k; bate com K_G sem condensação (corda entre nós). Dados em erros23_sap.json mola_v3_varredura; xfail atualizado. Liberação V3 pura (k=0) também diverge: SAP +21,02/−15,82, OF 17,67.
