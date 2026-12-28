import importlib
import sys
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path

import pytest

from dictconfig_handler import PresetCatalog


class Backend(Enum):
    DETR = "detr"
    D_FINE = "d_fine"


@dataclass(frozen=True)
class Thresholds:
    score: float = 0.5


@dataclass(frozen=True)
class DetectorSettings:
    backend: Backend
    weights: str
    revision: str | None = None
    thresholds: Thresholds = Thresholds()


@dataclass(frozen=True)
class LifterSettings:
    depth: int = 1


PACKAGE = "preset_library"
DETECTORS = PresetCatalog(
    DetectorSettings, package=PACKAGE, section="detector", group="detection"
)
LIFTERS = PresetCatalog(LifterSettings, package=PACKAGE, group="lifting")
FILES = {
    "config/detection/detr/resnet_50.yaml": "detector: {backend: detr, weights: r50, revision: null}",
    "config/detection/d_fine/medium.yaml": "detector: {backend: d_fine, weights: m, thresholds: {score: 0.3}}",
    "config/detection/README.md": "# detection",
    "config/lifting/deep.yaml": "depth: 8",
}


@pytest.fixture(autouse=True)
def library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / PACKAGE
    for name, text in {"__init__.py": "", **FILES}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        _ = path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(sys, "path", [str(tmp_path), *sys.path])
    importlib.invalidate_caches()
    monkeypatch.delitem(sys.modules, PACKAGE, raising=False)
    return root


class TestNames:
    def test_lists_nested_presets_of_the_group(self) -> None:
        assert DETECTORS.names() == (
            "detection/d_fine/medium",
            "detection/detr/resnet_50",
        )
        assert LIFTERS.names() == ("lifting/deep",)

    def test_lists_every_preset_without_a_group(self) -> None:
        assert replace(DETECTORS, group="").names() == (
            *DETECTORS.names(),
            *LIFTERS.names(),
        )

    def test_missing_folder_raises(self) -> None:
        with pytest.raises(FileNotFoundError, match="has no preset folder"):
            _ = replace(DETECTORS, group="tracking").names()


class TestLoad:
    def test_builds_settings_from_a_section(self) -> None:
        assert DETECTORS.load("detection/d_fine/medium") == DetectorSettings(
            backend=Backend.D_FINE, weights="m", thresholds=Thresholds(score=0.3)
        )

    def test_builds_settings_from_a_whole_file(self) -> None:
        assert LIFTERS.load("lifting/deep") == LifterSettings(depth=8)

    def test_misspelled_name_suggests_the_preset(self) -> None:
        with pytest.raises(KeyError, match="Did you mean .*'detection/detr/resnet_50'"):
            _ = DETECTORS.load("detection/detr/resnet50")

    def test_unrelated_name_lists_the_presets(self) -> None:
        with pytest.raises(KeyError, match="Available: .*'detection/detr/resnet_50'"):
            _ = DETECTORS.load("?")

    @pytest.mark.parametrize("name", ["lifting/deep", "detection/../lifting/deep"])
    def test_preset_outside_the_group_is_unknown(self, name: str) -> None:
        with pytest.raises(KeyError, match="has no preset"):
            _ = DETECTORS.load(name)


class TestLoadFile:
    def test_builds_settings_from_a_copied_preset(self, library: Path) -> None:
        path = library / "config/detection/detr/resnet_50.yaml"
        assert DETECTORS.load_file(path) == DETECTORS.load("detection/detr/resnet_50")

    def test_missing_file_raises(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            _ = DETECTORS.load_file(tmp_path / "missing.yaml")

    @pytest.mark.parametrize(
        ("text", "error"),
        [
            ("- 1", TypeError),
            ("lifter: {}", KeyError),
            ("detector: 1", TypeError),
            ("detector: {backend: detr}", ValueError),
            ("detector: {backend: detr, weights: a, unknown: 1}", ValueError),
            ("detector: {backend: detr", ValueError),
            ("detector: 1\ndetector: 2", ValueError),
        ],
    )
    def test_invalid_file_raises_an_error_naming_it(
        self, tmp_path: Path, text: str, error: type[Exception]
    ) -> None:
        path = tmp_path / "invalid.yaml"
        _ = path.write_text(text, encoding="utf-8")
        with pytest.raises(error, match=r"invalid\.yaml"):
            _ = DETECTORS.load_file(path)
