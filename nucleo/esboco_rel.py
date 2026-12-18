"""Relações e cotas do esboço (como no SOLIDWORKS) e o resolvedor que as mantém.

Entidades do esboço (m.esboco): linhas {id, a, b, plano, perfil, construcao, centro}, arcos {id, c, a, b, n, circulo,
plano, construcao, perfil} (círculo: a = b = ponto do contorno; arco de a até b no sentido anti-horário em torno de n)
e pontos {id, p, plano}. Referências: "L5" (linha), "L5.a"/"L5.b" (ponta), "A2" (arco), "A2.c"/"A2.a"/"A2.b",
"P3" (ponto do esboço), "O" (origem). Pontas no mesmo lugar (até 0,5 mm) são um ponto só (relação coincidente
implícita), como já era no esboço.

Relações {tipo, refs, base}: horizontal, vertical (no plano), ao_longo_x/y/z (esboço 3D), coincidente, ponto_medio,
colinear, paralela, perpendicular, igual, fixa, simetrica, tangente, concentrica, coradial.
Cotas (cotas de comando) {tipo, refs, valor, base, alvo}: comprimento, distancia, distancia_h, distancia_v,
distancia_ponto_linha, distancia_linhas, angulo, angulo_eixo, raio, diametro.

Resolvedor: Gauss-Newton de norma mínima (cada ponto anda o mínimo para satisfazer tudo). Ficam parados: pontas de
linhas que já são membro (barras), pontos sobre nós do modelo, a origem e os pontos com relação 'fixa'.
Estado (como as cores do SOLIDWORKS): 'sub' (subdefinido, azul), 'def' (totalmente definido, preto), 'conf'
(relação/cota que não dá para cumprir, vermelho); graus de liberdade restantes pelo posto do jacobiano.
"""

from __future__ import annotations
from nucleo.relacoes.constantes import COTAS, GLIFO, LREF, RELACOES, TOL, TOL_RES  # noqa: F401
from nucleo.relacoes.referencias import (  # noqa: F401
    _base,
    _indice,
    base_de,
    coord,
    eh_ponto,
    entidade,
    existe,
    garantir,
    novo_id,
    raio,
    ref_linha,
    separar)
from nucleo.relacoes.sistema import Sistema  # noqa: F401
from nucleo.relacoes.residuos import (  # noqa: F401
    _cross2,
    _residuos_cota,
    _residuos_relacao,
    _todas_existem,
    _u,
    _wrap)
from nucleo.relacoes.operacoes import (  # noqa: F401
    _mover_nos,
    _testar_e_gravar,
    adicionar_cota,
    adicionar_relacao,
    alvo_angulo,
    cotas_possiveis,
    descricao,
    descricao_cota,
    limpar_referencias,
    relacoes_possiveis,
    remover_cota,
    remover_relacao,
    resolver,
    valor_atual)
from nucleo.relacoes.estado import ao_dividir_linha, arrastar, estado, estado_guardado, glifos  # noqa: F401
