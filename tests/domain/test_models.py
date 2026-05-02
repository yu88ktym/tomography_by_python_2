import pytest

from seismic_tomography.domain.models import Picking, Source


def test_source_keeps_only_identifier_and_location() -> None:
    source = Source(identifier="source-001", location=[10.0, 20.0, 300.0])

    assert source.identifier == "source-001"
    assert source.location.tolist() == [10.0, 20.0, 300.0]
    assert not hasattr(source, "phase")


def test_picking_normalizes_and_validates_phase() -> None:
    picking = Picking(source_id="source-001", receiver_id="receiver-001", travel_time=12.5, phase="p")

    assert picking.phase == "P"

    with pytest.raises(ValueError, match="Unsupported phase"):
        Picking(source_id="source-001", receiver_id="receiver-001", travel_time=12.5, phase="X")
