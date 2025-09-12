from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable, Tuple, List
import numpy as np

try:
    import scipy.sparse as sp
    import scipy.sparse.linalg as spla
except Exception:  # pragma: no cover
    sp = None
    spla = None

@dataclass
class SparseBuilder:
    shape: Tuple[int, int]
    rows: List[np.ndarray]
    cols: List[np.ndarray]
    vals: List[np.ndarray]

    @classmethod
    def with_capacity(cls, m: int, n: int) -> "SparseBuilder":
        return cls(shape=(m, n), rows=[], cols=[], vals=[])

    def append_row(self, j_indices: np.ndarray, j_values: np.ndarray) -> None:
        self.rows.append(np.full_like(j_indices, len(self.rows)))
        self.cols.append(j_indices)
        self.vals.append(j_values)

    def to_csr(self):
        if sp is None:
            raise RuntimeError("scipy.sparse is required to build CSR matrix")
        row = np.concatenate(self.rows) if self.rows else np.array([], dtype=int)
        col = np.concatenate(self.cols) if self.cols else np.array([], dtype=int)
        val = np.concatenate(self.vals) if self.vals else np.array([], dtype=float)
        m, n = self.shape
        return sp.csr_matrix((val, (row, col)), shape=(m, n))

@dataclass
class Regularizer:
    lambda_damp: float = 0.0
    lambda_smooth: float = 0.0

    def augment(self, G, b: np.ndarray, model_size: int):
        """Stack damping/smoothing rows to (G, b). TODO: smoothing operator.
        """
        if sp is None:
            raise RuntimeError("scipy.sparse required")
        stacks = []
        rhs = [b]
        if self.lambda_damp > 0:
            I = sp.eye(model_size, format="csr")
            stacks.append(self.lambda_damp * I)
            rhs.append(np.zeros(model_size))
        if stacks:
            G_aug = sp.vstack([G] + stacks, format="csr")
            b_aug = np.concatenate(rhs)
            return G_aug, b_aug
        return G, b

@dataclass
class LSQRSolver:
    atol: float
    btol: float
    conlim: float
    itmax: int

    def solve(self, G, b: np.ndarray) -> Tuple[np.ndarray, dict]:
        if spla is None:
            raise RuntimeError("scipy.sparse.linalg required for LSQR")
        res = spla.lsqr(G, b, atol=self.atol, btol=self.btol, conlim=self.conlim, iter_lim=self.itmax)
        x = res[0]
        stats = {
            "istop": res[1],
            "itn": res[2],
            "normr": res[3],
            "normar": res[4],
            "conda": res[5],
            "normx": res[6],
        }
        return x, stats
