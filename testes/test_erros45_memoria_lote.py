"""Erros 45 (3): memória do lote de flambagem em processos (nucleo.flambagem_processos.processos).

Antes a conta via só o trabalhador (60 MB + 7,5 kB/GDL, medido antes de ele guardar a K e a LU da tarefa anterior) e
não a thread do processo principal que monta K e KG e as manda por pickle. Medido no galpão de 18 210 GDL e 72
combinações: ~270 MB de pico por trabalhador (estimava 197) e +1,16 GB no principal com 16 threads — o lote usava
~5,5 GB para um orçamento de 3,2 GB (1/6 da RAM livre). No limitador (Job Object), faltava memória dentro do
próprio ThreadPoolExecutor (MemoryError em future.set_result), as threads morriam e a verificação travava para
sempre em paralelo.mapear (com "OSError: handle is closed" do pool no fim)."""
from nucleo import flambagem_processos as FPR

G = 18210


def test_estimativa_cobre_o_medido():
    assert FPR.mb_por_processo(G) >= 1.15 * 270                         # pico medido por trabalhador
    assert FPR.mb_por_lugar(G) - FPR.mb_por_processo(G) >= 1.15 * 1160 / 16   # thread do principal
    assert FPR.mb_por_processo(64008) >= 1.3 * 395                      # galpão de 64 mil GDL (medida antiga)


def test_lote_cabe_no_orcamento(monkeypatch):
    for v in ("OPENFRIM_SEM_PARALELO", "OPENFRIM_FLAMB_SERIAL"):
        monkeypatch.delenv(v, raising=False)
    ram = 6 * 3218.0                                                    # orçamento medido: 3 218 MB
    n = FPR.processos(72, G, ram_mb=ram, nucleos=20)
    assert 1 < n < 16                                                   # antes: 16 (5,5 GB reais)
    assert n * (270 + 1160 / 16) <= 3218                                # o real medido cabe no orçamento
    # o principal entra na conta: onde só o trabalhador caberia 2 vezes, cabe 1 lugar
    ram2 = 6 * 2.1 * FPR.mb_por_processo(G)
    assert FPR.processos(72, G, ram_mb=ram2, nucleos=20) == 1

