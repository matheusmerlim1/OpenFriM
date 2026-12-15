"""Esboço na face de uma chapa: ao escolher o plano do esboço, a face da chapa sob o cursor fica realçada e o clique
abre o esboço num plano criado nessa face (como no SOLIDWORKS)."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from nucleo import arvore_modelo as A
from nucleo import esboco_face as EF


class FaceChapaMixin:
    """Escolha de face de chapa como plano do esboço. (parte de ControleEsboco)."""

    def _face_ou_plano(self, r0, r1) -> str | None:
        """Nome do plano sob o raio; escolhendo plano para esboçar, a face de chapa mais à frente ganha (o nome da
        face vira plano só no clique — ver _plano_de_face)."""
        nome = A.plano_no_raio(self.m, r0, r1, self._planos())
        if not self.escolhendo:
            return nome
        achou = EF.face_no_raio(self.m, r0, r1)
        if achou is None:
            return nome
        if nome is not None:
            p = next(q for q in self._planos() if q.nome == nome)
            d = np.asarray(r1, float) - np.asarray(r0, float)
            den = float(d @ p.normal)
            t = float((p.origem - np.asarray(r0, float)) @ p.normal) / den if abs(den) > 1e-12 else np.inf
            if t < achou[0] - 1e-9:                         # plano na frente da chapa
                return nome
        return achou[1]["nome"]

    def _plano_de_face(self, nome: str | None) -> str | None:
        """Se `nome` é uma face de chapa (e não um plano), cria/reaproveita o plano nessa face e devolve o nome dele."""
        if not nome or nome in {p.nome for p in self._planos()}:
            return nome
        if EF.face_por_nome(self.m, nome) is None:
            return nome
        self.marco()
        novo = EF.plano_da_face(self.m, nome)
        self.j.log(f"Esboço na face: {nome}.")
        return novo

    def _desenhar_face_sob(self, pl):
        """Face de chapa sob o cursor em azul (como o realce de face do SOLIDWORKS)."""
        f = EF.face_por_nome(self.m, self.plano_sob) if self.plano_sob else None
        if f is None:
            return
        P = np.asarray(f["anel"], float) + 0.2 * np.asarray(f["normal"], float)
        n = len(P)
        pl.add_mesh(pv.PolyData(P, faces=[n, *range(n)]), color="#1e90ff", opacity=0.45, lighting=False,
                    pickable=False, name="face_sob")
        segs = np.array([(P[i], P[(i + 1) % n]) for i in range(n)]).reshape(-1, 3)
        pl.add_mesh(pv.line_segments_from_points(segs), color="#1e90ff", line_width=3, pickable=False,
                    name="face_sob_borda")
