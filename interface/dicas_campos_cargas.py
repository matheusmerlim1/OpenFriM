"""Textos das dicas animadas dos campos NOVOS do painel de cargas e do de Fixação (23/dez: modo da direção, plano,
componentes, cor do padrão, grupos). Mesmo formato de interface.dicas_campos_textos (rótulo → (animação, explicação));
registrar() junta em DICAS ao montar o painel, sem mexer no dicionário geral. Traduções:
nucleo/idioma/{en,es}_interface_cargas_grupos.json."""
from __future__ import annotations

_COMP = "Componente da carga no eixo {e} ({s}). Zero = sem carga nesse eixo; o sinal dá o sentido."

DICAS_CARGAS: dict[str, tuple[str, str]] = {
    "Modo da direção": ("opcao",
        "Alinhada a uma coordenada: um valor numa direção (global X/Y/Z ou eixo local 1/2/3 da barra). Componentes: "
        "Fx, Fy, Fz (e momentos) de uma vez numa carga só. Alinhada a um plano: normal ao plano do esboço ou "
        "inclinada dentro dele por um ângulo."),
    "Plano": ("planta",
        "Plano de esboço que dá a direção: a carga sai normal a ele (ou no plano, com o ângulo). Se o plano for "
        "apagado, o painel avisa ao aplicar."),
    "Ângulo no plano (de u para v)": ("giro",
        "Direção dentro do plano: 0° = eixo u do plano, 90° = eixo v. Ex.: vento a 30° da fachada."),
    "Sistema dos componentes": ("opcao",
        "Global: qx/qy/qz (ou Px/Py/Pz) nos eixos X, Y, Z do modelo. Local: q1/q2/q3 (P1/P2/P3) nos eixos 1, 2, 3 "
        "de cada barra (1 ao longo da barra) — o SAP2000 guarda como LOCAL."),
    "Cor do padrão": ("opcao",
        "Cor das setas e dos rótulos deste padrão na vista (a mesma do quadrado na árvore). Clique para trocar; "
        "fica gravada no arquivo."),
}
for _e, _s in (("X", "global"), ("Y", "global"), ("Z", "global")):
    for _p in ("q", "P"):
        DICAS_CARGAS[f"{_p}{_e.lower()}"] = ("numero", _COMP.format(e=_e, s=_s))
for _e in ("1", "2", "3"):
    for _p in ("q", "P"):
        DICAS_CARGAS[f"{_p}{_e}"] = ("numero", _COMP.format(e=_e, s="local da barra"))
for _e in ("X", "Y", "Z"):
    DICAS_CARGAS[f"F{_e.lower()}"] = ("numero", _COMP.format(e=_e, s="força no nó, kN"))
    DICAS_CARGAS[f"M{_e.lower()}"] = ("numero", _COMP.format(e=_e, s="momento no nó, kN·m"))


def registrar() -> int:
    """Junta os textos ao dicionário geral das dicas (idempotente). Devolve quantos rótulos há."""
    from interface.dicas_campos_textos import DICAS
    for k, v in DICAS_CARGAS.items():
        DICAS.setdefault(k, v)
    return len(DICAS_CARGAS)
