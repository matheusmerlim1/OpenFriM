"""Textos das dicas animadas dos campos da linga (GrupoLinga de interface/lingas_ui.py: painel do içamento, diálogo
antigo do içamento e "Converter em linga" — 22/dez); juntados em interface.dicas_campos_textos.DICAS. Mesmo formato:
rótulo → (animação, explicação). Traduções: nucleo/idioma/{en,es}_interface_12.json."""
from __future__ import annotations

DICAS_LINGAS: dict[str, tuple[str, str]] = {
    "Tipo de linga": ("linga_tipo",
        "Cabo de aço, corrente ou cinta sintética (poliéster). Define o EA e o peso por metro típicos; a linga só "
        "trabalha à tração (comprimida, fica frouxa e sem esforço)."),
    "Diâmetro do cabo de aço": ("linga_cabo",
        "Diâmetro nominal do cabo (mm). Dá a seção automática, o EA típico (0,5·π·d²/4 × 100 GPa) e o peso "
        "típico (≈ 0,0040·d² kg/m; Ø20 ≈ 1,6 kg/m)."),
    "Diâmetro do elo": ("linga_elo",
        "Diâmetro do arame do elo da corrente (mm). Dá o EA típico (≈ 85·d² kN) e o peso típico de corrente grau "
        "80 (≈ 0,022·d² kg/m; Ø13 ≈ 3,7 kg/m)."),
    "Largura da cinta": ("linga_cinta",
        "Largura da cinta (mm). Sem WLL, conta 1 t a cada 30 mm para o EA típico; peso típico ≈ 0,008 kg/m por mm "
        "de largura (60 mm ≈ 0,5 kg/m)."),
    "WLL / CMT": ("linga_wll",
        "Carga de trabalho (t) da etiqueta/certificado. Usada na utilização T/WLL (no içamento, SKL·T estática / "
        "WLL). 0 = não informada."),
    "MBL (opcional)": ("linga_wll",
        "Carga mínima de ruptura (kN) do certificado. Nos critérios DNV-ST-N001 completa a MBL da linga do olhal "
        "que não a traz. 0 = não informada."),
    "EA (rigidez axial)": ("linga_ea",
        "Rigidez axial da linga (kN): o típico do tipo e da dimensão; marque \"editar\" para usar o do fabricante."
        " Só muda a divisão de forças entre as lingas, não a resistência."),
    "Peso por metro": ("linga_peso",
        "Peso da linga (kg/m): o típico do tipo e da dimensão; marque \"editar\" para o do fabricante (0 = sem "
        "peso). Entra no peso próprio; no modelo de içamento só é informado (o gancho fica sobre o CG)."),
}
