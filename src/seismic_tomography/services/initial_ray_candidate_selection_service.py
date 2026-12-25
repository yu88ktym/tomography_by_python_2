"""step2 の初期波線候補を比較して最良候補を選ぶ service です。"""

from __future__ import annotations

import math
import numpy as np
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from seismic_tomography.domain.ray_path import RayPath
from seismic_tomography.domain.ray_tracing import InitialRayCandidate
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import (
    PseudoBendingIterationDiagnostic,
    copy_ray_path,
)


class SeedRayTracer(Protocol):
    """seed RayPath から最終波線を計算できる tracer の最小契約です。"""

    def create_ray_from_seed(
        self,
        initial_ray_path: RayPath,
        observed_travel_time: float | None = None,
    ) -> tuple[RayPath, tuple[PseudoBendingIterationDiagnostic, ...]]:
        """seed RayPath を収束計算し、最終波線と診断列を返します。"""
        ...


@dataclass(frozen=True, slots=True)
class TracedInitialRayCandidate:
    """1 候補を trace したあとの比較用 DTO です。

    クラスの責務:
        初期候補、最終波線、診断、残差、収束有無、停止理由を 1 件に束ねます。

    ライフサイクル / 状態:
        trace_candidates(...) の中で生成され、その後は不変比較データとして扱います。

    注意すべき仕様・制限:
        `final_residual` は objective_residual が有限ならそれを優先し、
        そうでなければ `|predicted - observed|` を使います。
    """

    name: str
    template_kind: str
    initial_ray_path: RayPath
    final_ray_path: RayPath
    diagnostics: tuple[PseudoBendingIterationDiagnostic, ...]
    final_residual: float
    converged: bool
    stop_reason: str | None = None


@dataclass(frozen=True, slots=True)
class InitialRayCandidateSelectionResult:
    """候補比較全体の結果をまとめる DTO です。

    クラスの責務:
        追跡済み候補一覧と、採用された 1 候補をセットで返します。

    ライフサイクル / 状態:
        trace_candidates(...) 完了時に生成され、その後は不変 DTO として扱います。
    """

    traced_candidates: tuple[TracedInitialRayCandidate, ...]
    selected_candidate: TracedInitialRayCandidate


class InitialRayCandidateSelectionService:
    """初期波線候補を個別に trace し、残差最小候補を選びます。

    クラスの責務:
        step2 の candidate family を独立に収束計算し、比較ルールに従って最良候補を選択します。

    ライフサイクル / 状態:
        `ray_tracer` 参照だけを保持する薄い service です。候補 trace ごとの状態は保持しません。

    注意すべき仕様・制限:
        候補選択の優先順位は `final_residual`、収束有無、最終点数、候補名の順です。
    """

    def __init__(self, ray_tracer: SeedRayTracer):
        """seed tracer 依存を受け取ります。

        Args:
            ray_tracer: `create_ray_from_seed(...)` を実装した tracer です。
        """
        self.ray_tracer = ray_tracer

    def trace_candidates(
        self,
        candidates: Sequence[InitialRayCandidate],
        observed_travel_time: float,
    ) -> InitialRayCandidateSelectionResult:
        """候補群を trace して最良候補を返します。

        関数の目的:
            step2 の候補 family をそれぞれ独立計算し、観測走時への適合度で比較します。

        Args:
            candidates: 比較対象となる候補列です。空列は許容しません。
            observed_travel_time: 比較基準となる観測走時です。有限値である必要があります。

        Returns:
            InitialRayCandidateSelectionResult: 追跡済み候補一覧と採用候補を返します。

        Raises:
            ValueError: 候補列が空、または observed_travel_time が有限値でない場合に送出します。
        """
        if not candidates:
            raise ValueError("candidates must not be empty")
        if not math.isfinite(float(observed_travel_time)):
            raise ValueError("observed_travel_time must be a finite number")

        traced_candidates: list[TracedInitialRayCandidate] = []
        for candidate in candidates:
            final_ray_path, diagnostics = self.ray_tracer.create_ray_from_seed(
                candidate.seed_ray_path,
                observed_travel_time=float(observed_travel_time),
            )
            last_diagnostic = diagnostics[-1] if diagnostics else None
            if last_diagnostic is not None and np.isfinite(last_diagnostic.objective_residual):
                final_residual = float(last_diagnostic.objective_residual)
            else:
                final_residual = abs(final_ray_path.travel_time - float(observed_travel_time))
            stop_reason = getattr(self.ray_tracer, "last_stop_reason", None)
            traced_candidates.append(
                TracedInitialRayCandidate(
                    name=candidate.name,
                    template_kind=candidate.template_kind,
                    initial_ray_path=copy_ray_path(candidate.seed_ray_path),
                    final_ray_path=copy_ray_path(final_ray_path),
                    diagnostics=tuple(diagnostics),
                    final_residual=final_residual,
                    converged=False if last_diagnostic is None else bool(last_diagnostic.converged),
                    stop_reason=None if stop_reason is None else str(stop_reason),
                )
            )

        traced_candidate_tuple = tuple(traced_candidates)
        selected_candidate = min(
            traced_candidate_tuple,
            key=lambda candidate: (
                candidate.final_residual,
                0 if candidate.converged else 1,
                candidate.final_ray_path.N,
                candidate.name,
            ),
        )
        return InitialRayCandidateSelectionResult(
            traced_candidates=traced_candidate_tuple,
            selected_candidate=selected_candidate,
        )
