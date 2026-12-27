"""Rodada 46 de tempo: trelica_perfis.secao_parametrica calculada 1× por (nome, material) na sessão — a prévia da
Treliça pedia a mesma seção paramétrica ~10× a cada campo mudado e cada uma refazia o módulo plástico do contorno
por bisseção (~6 ms). test_trelica_perfis_ui::test_cada_campo_muda_a_previa 8,3 → 4,4 s. Mesmo resultado (repr) da
conta de antes; cada chamada recebe a sua cópia."""
from nucleo import trelica_perfis as TP

NOMES = ['U 3"x1.1/2"x1/8"', 'L 1.1/2"x1/8"', 'L 2"x3/16"', '2L 1.1/2"x1/8"+8', '2LU 1.1/2"x1/8"', "SHS 50x3",
         "RHS 100x50x4", "TUBO 60.3x3.9", "CHATA 50x6", "BARRA 20", "W200X26.6", "nada"]


def test_igual_a_conta_de_antes():
    TP._FEITAS.clear()
    for mat in ("A36", "A572Gr50"):
        for nome in NOMES:
            ref = TP._secao_parametrica(nome, mat)
            assert repr(TP.secao_parametrica(nome, mat)) == repr(ref), (nome, mat)
            assert repr(TP.secao_parametrica(nome, mat)) == repr(ref), (nome, mat)     # 2ª vez: da memória


def test_uma_conta_por_nome_e_material(monkeypatch):
    TP._FEITAS.clear()
    contas = []
    orig = TP._secao_parametrica
    monkeypatch.setattr(TP, "_secao_parametrica", lambda n, m: (contas.append((n, m)), orig(n, m))[1])
    for _ in range(5):
        TP.secao_parametrica(NOMES[0], "A36")
        TP.secao_parametrica(NOMES[0], "A572Gr50")
        TP.secao_parametrica("nada", "A36")
    assert contas == [(NOMES[0], "A36"), (NOMES[0], "A572Gr50"), ("nada", "A36")]


def test_cada_chamada_com_a_sua_copia():
    TP._FEITAS.clear()
    a = TP.secao_parametrica(NOMES[3], "A36")
    a["SectionName"] = "mudado"
    a["Contorno"][0][0][0] = 1e9
    b = TP.secao_parametrica(NOMES[3], "A36")
    assert b["SectionName"] != "mudado" and b["Contorno"][0][0][0] != 1e9
    assert repr(b) == repr(TP._secao_parametrica(NOMES[3], "A36"))


def test_limite_da_memoria(monkeypatch):
    TP._FEITAS.clear()
    monkeypatch.setattr(TP, "MAX_FEITAS", 3)
    for k in range(7):
        TP.secao_parametrica(f"CHATA {50 + k}x6", "A36")
    assert len(TP._FEITAS) <= 3
    TP._FEITAS.clear()
