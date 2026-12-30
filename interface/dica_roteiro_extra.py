"""Roteiros das mini animações dos ícones que não tinham (pedido de 16/dez: "crie a animação para todos os
ícones"). Mesmo formato de interface.dica_roteiro: alvos onde o cursor clica e linhas que já existem (0–1).
Os ícones que só abrem uma janela (tabelas, normas, opções) usam a animação genérica (interface.dica_generica)."""
from __future__ import annotations

from interface.dica_roteiro import Roteiro

H = 0.62
PORTICO = ((0.25, 0.85, 0.25, 0.3), (0.25, 0.3, 0.75, 0.3), (0.75, 0.3, 0.75, 0.85))
VIGA = ((0.12, 0.5, 0.88, 0.5),)
RETANG = ((0.25, 0.3, 0.75, 0.3), (0.75, 0.3, 0.75, 0.8), (0.75, 0.8, 0.25, 0.8), (0.25, 0.8, 0.25, 0.3))
PLANO = ((0.15, 0.8, 0.35, 0.25), (0.35, 0.25, 0.85, 0.25), (0.85, 0.25, 0.65, 0.8), (0.65, 0.8, 0.15, 0.8))
CANTO = ((0.3, 0.85, 0.3, 0.25), (0.3, 0.25, 0.85, 0.25))
CRUZ = ((0.15, 0.5, 0.85, 0.5), (0.5, 0.1, 0.5, 0.9))

ROTEIROS_EXTRA = {
    # 1 Esboço
    "esboco": Roteiro(((0.5, 0.52),), fundo=PLANO),
    "plano": Roteiro(((0.5, 0.25),), fundo=PLANO),
    "padrao_linear": Roteiro(((0.2, 0.5),), fundo=((0.2, 0.3, 0.2, 0.7),)),
    "padrao_circular": Roteiro(((0.5, 0.25),), fundo=((0.5, 0.5, 0.5, 0.2),)),
    "converter": Roteiro(((0.5, H),), fundo=((0.15, H, 0.85, H),)),
    "construcao": Roteiro(((0.5, H),), fundo=((0.15, H, 0.85, H),)),
    "apagar": Roteiro(((0.5, 0.3),), fundo=((0.15, 0.7, 0.85, 0.7), (0.15, 0.3, 0.85, 0.3))),
    "relacao": Roteiro(((0.5, 0.5),), fundo=((0.15, 0.62, 0.85, 0.38),)),
    "normal": Roteiro(((0.5, 0.52),), fundo=PLANO),
    # 2 Perfil (peça soldada)
    "chapa": Roteiro(((0.5, 0.55),), fundo=RETANG),
    "canto": Roteiro(((0.3, 0.25),), fundo=CANTO),
    "aparar_membro": Roteiro(((0.5, 0.5),), fundo=CRUZ),
    "tampa": Roteiro(((0.5, 0.25),), fundo=((0.5, 0.25, 0.5, 0.9),)),
    "reforco": Roteiro(((0.32, 0.27),), fundo=CANTO),
    "solda": Roteiro(((0.32, 0.27),), fundo=CANTO),
    "corte": Roteiro(((0.5, 0.5),), fundo=VIGA),
    "furo": Roteiro(((0.5, 0.55),), fundo=RETANG),
    "chanfro": Roteiro(((0.75, 0.3),), fundo=RETANG),
    "area": Roteiro(((0.5, 0.55),), fundo=RETANG),
    "estr_perfil": Roteiro(((0.5, 0.5),), fundo=VIGA),
    # 5 Fixações e cargas
    "carga_area": Roteiro(((0.5, 0.55),), fundo=RETANG),
    "vento": Roteiro(((0.25, 0.55),), fundo=PORTICO),
    "gravidade": Roteiro(((0.5, 0.3),), fundo=PORTICO),
    # 5/6 Análise e resultados
    "rodar": Roteiro(((0.5, 0.3),), fundo=PORTICO),
    "verificar_modelo": Roteiro(((0.5, 0.3),), fundo=PORTICO),
    "res_desloc": Roteiro(((0.5, 0.3),), fundo=PORTICO),
    "res_esforco": Roteiro(((0.5, 0.5),), fundo=VIGA),
    "diagrama": Roteiro(((0.5, 0.5),), fundo=VIGA),
    "res_tensao": Roteiro(((0.5, 0.3),), fundo=PORTICO),
    "razao": Roteiro(((0.5, 0.3),), fundo=PORTICO),
    "figura_u": Roteiro(((0.5, 0.3),), fundo=PORTICO),
    "res_perfil": Roteiro(((0.5, 0.5),), fundo=VIGA),
    "ver_malha": Roteiro(((0.5, 0.55),), fundo=RETANG),
    "cfg_casca": Roteiro(((0.5, 0.55),), fundo=RETANG),
    "valores": Roteiro(((0.5, 0.5),), fundo=VIGA),
    "legenda": Roteiro(((0.9, 0.5),), fundo=PORTICO),
    "fadiga": Roteiro(((0.5, 0.5),), fundo=VIGA),
    "icamento": Roteiro(((0.5, 0.08),), fundo=((0.15, 0.7, 0.85, 0.7),)),
    "abracadeira": Roteiro(((0.5, 0.5),), fundo=CRUZ),
}
