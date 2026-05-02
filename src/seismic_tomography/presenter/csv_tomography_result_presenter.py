from __future__ import annotations

from csv import DictWriter
from dataclasses import dataclass
from pathlib import Path

from seismic_tomography.domain.models import Picking, TracedRay
from seismic_tomography.services.inversion_service import (
    HypocenterUpdate,
    InversionResult,
    TravelTimeResidual,
    VelocityUpdate,
)
from seismic_tomography.services.tomography_service import TomographyResult
from seismic_tomography.settings import Settings


@dataclass(slots=True)
class CSVTomographyResultPresenter:
    """トモグラフィー結果を CSV 群として保存する presenter です."""

    output_dir: str | Path = "output"

    def present(self, result: TomographyResult, settings: Settings) -> dict[str, Path]:
        output_dir = Path(self.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        saved_paths: dict[str, Path] = {}
        run_summary_csv = output_dir / "run_summary.csv"
        self._write_run_summary_csv(run_summary_csv, result, settings)
        saved_paths["run_summary"] = run_summary_csv

        if result.traced_rays:
            ray_paths_csv = output_dir / "ray_paths.csv"
            self._write_ray_paths_csv(ray_paths_csv, result.traced_rays)
            saved_paths["ray_paths"] = ray_paths_csv

        if result.pickings:
            pickings_csv = output_dir / "pickings.csv"
            self._write_pickings_csv(pickings_csv, result.pickings)
            saved_paths["pickings"] = pickings_csv

        if result.inversion_result is not None:
            inversion_summary_csv = output_dir / "inversion_summary.csv"
            self._write_inversion_summary_csv(inversion_summary_csv, result.inversion_result)
            saved_paths["inversion_summary"] = inversion_summary_csv

            if result.inversion_result.travel_time_residuals:
                residuals_csv = output_dir / "travel_time_residuals.csv"
                self._write_residuals_csv(residuals_csv, result.inversion_result.travel_time_residuals)
                saved_paths["travel_time_residuals"] = residuals_csv

            if settings.solve_velocity and result.inversion_result.velocity_updates:
                velocity_updates_csv = output_dir / "velocity_updates.csv"
                self._write_velocity_updates_csv(velocity_updates_csv, result.inversion_result.velocity_updates)
                saved_paths["velocity_updates"] = velocity_updates_csv

            if settings.solve_hypocenters and result.inversion_result.hypocenter_updates:
                hypocenter_updates_csv = output_dir / "hypocenter_updates.csv"
                self._write_hypocenter_updates_csv(hypocenter_updates_csv, result.inversion_result.hypocenter_updates)
                saved_paths["hypocenter_updates"] = hypocenter_updates_csv

        return saved_paths

    def _write_run_summary_csv(self, output_path: Path, result: TomographyResult, settings: Settings) -> None:
        fieldnames = [
            "phase",
            "enable_ray_tracing",
            "solve_velocity",
            "solve_hypocenters",
            "ray_solver_algorithm",
            "inversion_algorithm",
            "ray_path_count",
            "picking_count",
            "inversion_status",
        ]
        inversion_status = "not-requested" if result.inversion_result is None else result.inversion_result.status
        with output_path.open("w", encoding="utf-8", newline="") as file_handle:
            writer = DictWriter(file_handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerow(
                {
                    "phase": settings.phase,
                    "enable_ray_tracing": settings.enable_ray_tracing,
                    "solve_velocity": settings.solve_velocity,
                    "solve_hypocenters": settings.solve_hypocenters,
                    "ray_solver_algorithm": settings.ray_solver_algorithm,
                    "inversion_algorithm": settings.inversion_algorithm,
                    "ray_path_count": len(result.traced_rays),
                    "picking_count": len(result.pickings),
                    "inversion_status": inversion_status,
                }
            )

    def _write_ray_paths_csv(self, output_path: Path, traced_rays: list[TracedRay]) -> None:
        fieldnames = [
            "ray_id",
            "source_id",
            "receiver_id",
            "phase",
            "travel_time",
            "point_index",
            "colatitude",
            "longitude",
            "depth",
            "is_discontinuity_point",
        ]
        with output_path.open("w", encoding="utf-8", newline="") as file_handle:
            writer = DictWriter(file_handle, fieldnames=fieldnames)
            writer.writeheader()
            for ray_index, traced_ray in enumerate(traced_rays):
                discontinuity_points = set(
                    []
                    if traced_ray.ray_path.discontinuity_cross_index is None
                    else traced_ray.ray_path.discontinuity_cross_index.tolist()
                )
                for point_index, point in enumerate(traced_ray.ray_path.ray_path):
                    writer.writerow(
                        {
                            "ray_id": ray_index,
                            "source_id": traced_ray.source_id,
                            "receiver_id": traced_ray.receiver_id,
                            "phase": traced_ray.phase,
                            "travel_time": traced_ray.ray_path.travel_time,
                            "point_index": point_index,
                            "colatitude": float(point[0]),
                            "longitude": float(point[1]),
                            "depth": float(point[2]),
                            "is_discontinuity_point": point_index in discontinuity_points,
                        }
                    )

    def _write_pickings_csv(self, output_path: Path, pickings: list[Picking]) -> None:
        fieldnames = ["source_id", "receiver_id", "travel_time", "phase"]
        with output_path.open("w", encoding="utf-8", newline="") as file_handle:
            writer = DictWriter(file_handle, fieldnames=fieldnames)
            writer.writeheader()
            for picking in pickings:
                writer.writerow(
                    {
                        "source_id": picking.source_id,
                        "receiver_id": picking.receiver_id,
                        "travel_time": picking.travel_time,
                        "phase": picking.phase,
                    }
                )

    def _write_inversion_summary_csv(self, output_path: Path, inversion_result: InversionResult) -> None:
        fieldnames = [
            "algorithm",
            "status",
            "observation_count",
            "ray_path_count",
            "solve_velocity",
            "solve_hypocenters",
            "residual_rms",
            "notes",
        ]
        with output_path.open("w", encoding="utf-8", newline="") as file_handle:
            writer = DictWriter(file_handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerow(
                {
                    "algorithm": inversion_result.algorithm,
                    "status": inversion_result.status,
                    "observation_count": inversion_result.observation_count,
                    "ray_path_count": inversion_result.ray_path_count,
                    "solve_velocity": inversion_result.solve_velocity,
                    "solve_hypocenters": inversion_result.solve_hypocenters,
                    "residual_rms": inversion_result.residual_rms,
                    "notes": " | ".join(inversion_result.notes),
                }
            )

    def _write_residuals_csv(self, output_path: Path, residuals: list[TravelTimeResidual]) -> None:
        fieldnames = [
            "source_id",
            "receiver_id",
            "phase",
            "observed_travel_time",
            "predicted_travel_time",
            "residual",
        ]
        with output_path.open("w", encoding="utf-8", newline="") as file_handle:
            writer = DictWriter(file_handle, fieldnames=fieldnames)
            writer.writeheader()
            for residual in residuals:
                writer.writerow(
                    {
                        "source_id": residual.source_id,
                        "receiver_id": residual.receiver_id,
                        "phase": residual.phase,
                        "observed_travel_time": residual.observed_travel_time,
                        "predicted_travel_time": residual.predicted_travel_time,
                        "residual": residual.residual,
                    }
                )

    def _write_velocity_updates_csv(self, output_path: Path, updates: list[VelocityUpdate]) -> None:
        fieldnames = ["parameter", "phase", "delta_fraction", "basis"]
        with output_path.open("w", encoding="utf-8", newline="") as file_handle:
            writer = DictWriter(file_handle, fieldnames=fieldnames)
            writer.writeheader()
            for update in updates:
                writer.writerow(
                    {
                        "parameter": update.parameter,
                        "phase": update.phase,
                        "delta_fraction": update.delta_fraction,
                        "basis": update.basis,
                    }
                )

    def _write_hypocenter_updates_csv(self, output_path: Path, updates: list[HypocenterUpdate]) -> None:
        fieldnames = ["source_id", "delta_colatitude", "delta_longitude", "delta_depth"]
        with output_path.open("w", encoding="utf-8", newline="") as file_handle:
            writer = DictWriter(file_handle, fieldnames=fieldnames)
            writer.writeheader()
            for update in updates:
                writer.writerow(
                    {
                        "source_id": update.source_id,
                        "delta_colatitude": update.delta_colatitude,
                        "delta_longitude": update.delta_longitude,
                        "delta_depth": update.delta_depth,
                    }
                )
