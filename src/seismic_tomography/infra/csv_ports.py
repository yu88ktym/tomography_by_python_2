from __future__ import annotations

from csv import DictReader
from dataclasses import dataclass
from pathlib import Path

from seismic_tomography.domain.earth_model.earth_model import EarthModel, FixedDepthDiscontinuity
from seismic_tomography.domain.models import Picking, Receiver, Source


def _load_required_rows(csv_path: str | Path) -> list[dict[str, str]]:
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file does not exist: {path}")
    with path.open("r", encoding="utf-8", newline="") as file_handle:
        return list(DictReader(file_handle))


def _load_optional_rows(csv_path: str | Path | None) -> list[dict[str, str]]:
    if csv_path is None:
        return []
    path = Path(csv_path)
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as file_handle:
        return list(DictReader(file_handle))


def _require_non_empty(row: dict[str, str], field_name: str, context: str) -> str:
    value = row.get(field_name)
    if value is None or not value.strip():
        raise ValueError(f"{context} CSV requires non-empty '{field_name}'")
    return value.strip()


@dataclass(slots=True)
class CSVEarthModelPort:
    """深さプロファイル形式の EarthModel を CSV から構築する adapter です.

    earth_model CSV の必須列:
    depth, p_velocity, s_velocity

    discontinuities CSV の任意列:
    name, depth
    """

    earth_model_csv_path: str | Path
    discontinuities_csv_path: str | Path | None = None

    def read_earth_model(self) -> EarthModel:
        rows = _load_required_rows(self.earth_model_csv_path)
        if not rows:
            raise ValueError("earth_model CSV must contain at least one row")

        sorted_rows = sorted(rows, key=lambda row: float(row["depth"]))
        discontinuities = [
            FixedDepthDiscontinuity(name=row["name"], depth=float(row["depth"]))
            for row in _load_optional_rows(self.discontinuities_csv_path)
        ]
        return EarthModel.from_depth_profile(
            depths=[float(row["depth"]) for row in sorted_rows],
            p_velocities=[float(row["p_velocity"]) for row in sorted_rows],
            s_velocities=[float(row["s_velocity"]) for row in sorted_rows],
            discontinuities=discontinuities,
        )


@dataclass(slots=True)
class CSVSourcesPort:
    """震源と pickings を CSV からロードする adapter です.

    sources CSV の必須列:
    source_id, colatitude, longitude, depth

    pickings CSV の任意列:
    source_id, receiver_id, travel_time, phase
    """

    sources_csv_path: str | Path
    pickings_csv_path: str | Path | None = None

    def read_sources_and_pickings(self) -> tuple[list[Source], list[Picking]]:
        source_rows = _load_required_rows(self.sources_csv_path)
        sources = [
            Source(
                identifier=row["source_id"],
                location=[float(row["colatitude"]), float(row["longitude"]), float(row["depth"])],
            )
            for row in source_rows
        ]
        pickings = [
            Picking(
                source_id=row["source_id"],
                receiver_id=row["receiver_id"],
                travel_time=float(row["travel_time"]),
                phase=_require_non_empty(row, "phase", "pickings"),
            )
            for row in _load_optional_rows(self.pickings_csv_path)
        ]
        return (sources, pickings)


@dataclass(slots=True)
class CSVReceiversPort:
    """観測点を CSV からロードする adapter です.

    receivers CSV の必須列:
    receiver_id, colatitude, longitude, depth
    """

    receivers_csv_path: str | Path

    def read_receivers(self) -> list[Receiver]:
        receiver_rows = _load_required_rows(self.receivers_csv_path)
        return [
            Receiver(
                identifier=row["receiver_id"],
                location=[float(row["colatitude"]), float(row["longitude"]), float(row["depth"])],
            )
            for row in receiver_rows
        ]
