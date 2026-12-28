"""Eixos locais AVANÇADOS de barra pela OAPI (erros-42), chamado por testes/sap_oapi_extra.aplicar no modelo aberto.

JSON de operações:
  "eixos_avancados": [["barra", plano 12|13, opção 1|2|3, "sistema", [dir1, dir2], ["nó1", "nó2"], [vx, vy, vz]]]
        FrameObj.SetLocalAxesAdvanced (opção 1 = direções de coordenada, códigos da OAPI ±1 a ±3 = ±X, ±Y, ±Z;
        2 = dois nós; 3 = vetor do usuário) → T["EIXOS_TAB"] (as tabelas "FRAME LOCAL AXES …" como o SAP2000 grava)
  "angulo_barra": {"barra": graus}                    FrameObj.SetLocalAxes (depois dos avançados)
  "matriz_barra": ["barra"]                           FrameObj.GetTransformationMatrix → T["MATRIZ_BARRA"] (9 valores,
                                                      linhas = eixos 1, 2, 3 em coordenadas globais)"""
from __future__ import annotations


def aplicar(s, ops: dict, T: dict) -> None:
    from System import Array, Double, Int32, String
    from testes.sap_oapi_extra import _ok
    m = s.m
    for f, pl, op, cs, dirs, pts, vet in ops.get("eixos_avancados") or []:
        r = m.FrameObj.SetLocalAxesAdvanced(str(f), True, int(pl), int(op), str(cs),
                                            Array[Int32]([int(x) for x in dirs]), Array[String]([str(x) for x in pts]),
                                            Array[Double]([float(x) for x in vet]), s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "FrameObj.SetLocalAxesAdvanced")
    for f, a in (ops.get("angulo_barra") or {}).items():
        _ok(m.FrameObj.SetLocalAxes(str(f), float(a), s.S.eItemType.Objects), "FrameObj.SetLocalAxes")
    if ops.get("eixos_avancados") or ops.get("angulo_barra"):
        s._mapa = None
        T["EIXOS_TAB"] = {k: s.tabela(k) for k in s._chaves() if k.startswith("FRAME LOCAL AXES")}
    T["MATRIZ_BARRA"] = {}
    for f in ops.get("matriz_barra") or []:
        r = m.FrameObj.GetTransformationMatrix(str(f), Array[Double]([0.0] * 9), True)
        _ok(r[0], "FrameObj.GetTransformationMatrix")
        T["MATRIZ_BARRA"][str(f)] = [float(x) for x in r[1]]
