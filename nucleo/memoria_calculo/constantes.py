"""Constantes da memória de cálculo: apoios, gravidade, equações gerais por norma e dados padrão."""
from __future__ import annotations

GDL = ("U1", "U2", "U3", "R1", "R2", "R3")
APOIOS = {(True,) * 6: "Engaste", (True, True, True, False, False, False): "Rótula (fixo)",
          (True, True, True, True, False, False): "Garfo", (False, False, True, False, False, False): "Rolete Z"}
G_ACEL = 9.80665
EQ_GERAIS = {
    "AISC ASD 1989": [
        ("Tração (D1)", "F.t = 0.60*F.y"),
        ("Compressão (E2), K = 1", "C.c = sqrt(2*pi^2*E/F.y)"),
        ("KL/r < Cc (E2-1)", "F.a = (1 - (K*L/r)^2/(2*C.c^2))*F.y/(5/3 + 3/8*(K*L/r)/C.c - (K*L/r)^3/(8*C.c^3))"),
        ("KL/r ≥ Cc (E2-2)", "F.a = 12*pi^2*E/(23*(K*L/r)^2)"),
        ("Flexão, perfil compacto e Lb ≤ Lc (F1-1)", "F.bx = 0.66*F.y"),
        ("Lb > Lc (F1-6/F1-7/F1-8)", "F.bx = 12000*C.b/(L.b*d/A.f) <= 0.60*F.y"),
        ("Eixo de menor inércia (F2-1)", "F.by = 0.75*F.y"),
        ("Tensões atuantes", "f.a = P/A"),
        ("", "f.bx = M.3/S.x"),
        ("", "f.by = M.2/S.y"),
        ("Euler com coeficiente de segurança", "F.e' = 12*pi^2*E/(23*(K*L.b/r.b)^2)"),
        ("Interação (H1-1), fa/Fa > 0,15",
         "f.a/F.a + C.m*f.bx/((1 - f.a/F.ex')*F.bx) + C.m*f.by/((1 - f.a/F.ey')*F.by) <= 1"),
        ("Interação (H1-2)", "f.a/(0.60*F.y) + f.bx/F.bx + f.by/F.by <= 1"),
        ("Interação (H1-3), fa/Fa ≤ 0,15", "f.a/F.a + f.bx/F.bx + f.by/F.by <= 1"),
        ("Tração + flexão (H2-1)", "f.a/F.t + f.bx/F.bx + f.by/F.by <= 1"),
    ],
    "AISC 360": [
        ("Compressão (E3), K = 1", "F.e = pi^2*E/(L.c/r)^2"),
        ("F_y/F_e ≤ 2,25 (E3-2)", "F.cr = 0.658^(F.y/F.e)*F.y"),
        ("F_y/F_e > 2,25 (E3-3)", "F.cr = 0.877*F.e"),
        ("", "P.n = F.cr*A.e"),
        ("Tração (D2-1)", "P.n = F.y*A.g"),
        ("Flexão — escoamento (F2-1)", "M.p = F.y*Z.x"),
        ("Comprimentos limites", "L.p = 1.76*r.y*sqrt(E/F.y)"),
        ("", "L.r = 1.95*r.ts*E/(0.7*F.y)*sqrt(J*c/(S.x*h.0) + sqrt((J*c/(S.x*h.0))^2 + 6.76*(0.7*F.y/E)^2))"),
        ("FLT, Lp < Lb ≤ Lr (F2-2)", "M.n = C.b*(M.p - (M.p - 0.7*F.y*S.x)*(L.b - L.p)/(L.r - L.p)) <= M.p"),
        ("Cb (F1-1)", "C.b = 12.5*M.max/(2.5*M.max + 3*M.A + 4*M.B + 3*M.C)"),
        ("Interação (H1-1a), Pr/Pc ≥ 0,2", "P.r/P.c + 8/9*(M.rx/M.cx + M.ry/M.cy) <= 1"),
        ("Interação (H1-1b), Pr/Pc < 0,2", "P.r/(2*P.c) + (M.rx/M.cx + M.ry/M.cy) <= 1"),
    ],
    "NBR 8800:2008": [
        ("Tração (5.2.2)", "N.tRd = A.g*f.y/gamma.a1"),
        ("Compressão (5.3.2)", "N.cRd = chi*Q*A.g*f.y/gamma.a1"),
        ("Índice de esbeltez reduzido (5.3.3.2)", "lambda.0 = sqrt(Q*A.g*f.y/N.e)"),
        ("λ0 ≤ 1,5", "chi = 0.658^(lambda.0^2)"),
        ("λ0 > 1,5", "chi = 0.877/lambda.0^2"),
        ("Flambagem elástica (Anexo E)", "N.ex = pi^2*E*I.x/(K.x*L.x)^2"),
        ("Momento resistente (Anexo G)", "M.Rd = M.pl/gamma.a1 = Z*f.y/gamma.a1 <= 1.5*W*f.y/gamma.a1"),
        ("Interação (5.5.1.2 a), NSd/NRd ≥ 0,2", "N.Sd/N.Rd + 8/9*(M.xSd/M.xRd + M.ySd/M.yRd) <= 1"),
        ("Interação (5.5.1.2 b), NSd/NRd < 0,2", "N.Sd/(2*N.Rd) + (M.xSd/M.xRd + M.ySd/M.yRd) <= 1"),
    ],
}
EQ_GERAIS["NBR 14762:2010"] = [
    ("Tração (9.6)", "N.tRd = A.g*f.y/gamma"),
    ("Força de flambagem elástica (9.7.2.1)", "N.ex = pi^2*E*I.x/(K.x*L.x)^2"),
    ("Índice de esbeltez reduzido (9.7.2)", "lambda.0 = sqrt(A*f.y/N.e)"),
    ("λ0 ≤ 1,5", "chi = 0.658^(lambda.0^2)"),
    ("λ0 > 1,5", "chi = 0.877/lambda.0^2"),
    ("Compressão (9.7.2), γ = 1,20", "N.cRd = chi*A.ef*f.y/gamma"),
    ("Largura efetiva (9.2.2.1), λp > 0,673", "b.ef = b*(1 - 0.22/lambda.p)/lambda.p"),
    ("Flexão (9.8.2), γ = 1,10", "M.Rd = chi.FLT*W.ef*f.y/gamma"),
    ("Interação (9.9)", "N.Sd/N.Rd + M.xSd/M.xRd + M.ySd/M.yRd <= 1"),
]
EQ_GERAIS["NBR 8800 + NBR 14762"] = EQ_GERAIS["NBR 8800:2008"] + EQ_GERAIS["NBR 14762:2010"]
EQ_KL_GLOBAL = ("Comprimento de flambagem pela flambagem global (Ne = λ·N)", "K.L = pi*sqrt(E*I/(lambda*N))")
EQ_GERAIS["API RP 2A-WSD"] = EQ_GERAIS["AISC ASD 1989"] + [
    ("Tubos (6.3.2.1, eq. 6.20)", "f.a/F.a + C.m*sqrt(f.bx^2 + f.by^2)/((1 - f.a/F.e')*F.b) <= 1")]
EQ_GERAIS["AISC 360-16"] = EQ_GERAIS["AISC 360-22"] = EQ_GERAIS["AISC 360"]
EQ_GERAIS["DNV-OS-C101 (LRFD)"] = EQ_GERAIS["AISC 360"] + [
    ("Resistência de cálculo (Sec.2 1.3.3.3)", "R.d = R.k/gamma.M")]
PADRAO_DADOS = {"numero": "MC-0000", "titulo": "Memória de cálculo estrutural", "cliente": "", "projeto": "",
                "elaborado": "", "verificado": "", "aprovado": "", "revisao": "", "data": "", "registro": "", "art": "",
                "responsavel": "", "conselho": "", "titulo_cabecalho": True,
                "introducao": "", "documentos": "", "limite_flecha": 360.0, "passo": "pior"}
