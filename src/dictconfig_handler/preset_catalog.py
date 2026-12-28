from collections.abc import Iterator
from dataclasses import dataclass
from difflib import get_close_matches
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import ClassVar, Generic, TypeVar

from omegaconf import DictConfig, OmegaConf
from yaml import YAMLError

from .handler import DictConfigHandler

SettingsT = TypeVar("SettingsT")


@dataclass(frozen=True)
class PresetCatalog(Generic[SettingsT]):
    """
    List the YAML presets packaged in a library and build its settings dataclass from them.

    A preset is named by its path below ``directory`` without the suffix, such as ``"detr/resnet_50"`` for
    ``config/detr/resnet_50.yaml``, at any depth. A Hydra application selects the same preset with ``pkg://<package>`` on
    its search path and ``config@_global_: detr/resnet_50`` in its defaults list. The files must be declared as package
    data of the library.

    Attributes
    ----------
    settings_type : type[SettingsT]
        The dataclass every preset is built into.
    package : str
        The import name of the package holding the presets.
    section : str
        The dot-notation key of the settings in each file. Empty when the whole file is the settings.
    group : str
        The folder below ``directory`` this catalog is limited to, such as ``"top_down"``, when a library keeps presets
        of several settings types. Names keep the folder. Empty for every preset.
    directory : str
        The folder of presets inside the package.
    """

    SUFFIX: ClassVar[str] = ".yaml"

    settings_type: type[SettingsT]
    package: str
    section: str = ""
    group: str = ""
    directory: str = "config"

    def names(self) -> tuple[str, ...]:
        """
        List the packaged presets.

        Returns
        -------
        tuple[str, ...]
            The names ``load`` accepts, in alphabetical order.

        Raises
        ------
        FileNotFoundError
            If the package has no such folder, as when the presets are not declared as package data.
        """
        folder = self._root()
        if self.group:
            folder = folder.joinpath(*self.group.split("/"))
        if not folder.is_dir():
            raise FileNotFoundError(
                f"Package '{self.package}' has no preset folder at {folder}."
            )
        return tuple(sorted(self._walk(folder, self.group)))

    def load(self, name: str) -> SettingsT:
        """
        Build the settings of a packaged preset.

        Parameters
        ----------
        name : str
            The preset name, such as ``"detr/resnet_50"``.

        Returns
        -------
        SettingsT
            The settings.

        Raises
        ------
        KeyError
            If there is no preset of that name, or it lacks the section.
        TypeError
            If the section or a field has the wrong type.
        ValueError
            If a field is unknown, missing, or invalid.
        """
        names = self.names()
        if name not in names:
            similar = get_close_matches(name, names)
            hint = f"Did you mean {similar}?" if similar else f"Available: {names}."
            raise KeyError(f"Package '{self.package}' has no preset '{name}'. {hint}")
        return self._build(self._root().joinpath(*f"{name}{self.SUFFIX}".split("/")))

    def load_file(self, path: Path) -> SettingsT:
        """
        Build the settings of a YAML file in the preset format, such as an edited copy of a preset.

        Parameters
        ----------
        path : Path
            The YAML file.

        Returns
        -------
        SettingsT
            The settings.

        Raises
        ------
        FileNotFoundError
            If the file does not exist.
        KeyError
            If the file lacks the section.
        TypeError
            If the file or the section is not a mapping, or a field has the wrong type.
        ValueError
            If the file is not YAML in UTF-8, or a field is unknown, missing, or invalid.
        """
        return self._build(path)

    def _root(self) -> Traversable:
        return files(self.package).joinpath(*self.directory.split("/"))

    def _walk(self, folder: Traversable, group: str) -> Iterator[str]:
        for entry in folder.iterdir():
            path = f"{group}/{entry.name}" if group else entry.name
            if entry.is_dir():
                yield from self._walk(entry, path)
            elif entry.name.endswith(self.SUFFIX):
                yield path.removesuffix(self.SUFFIX)

    def _build(self, source: Traversable) -> SettingsT:
        try:
            cfg = OmegaConf.create(source.read_text(encoding="utf-8"))
        except (YAMLError, UnicodeDecodeError) as error:
            raise ValueError(f"{source} is not YAML in UTF-8: {error}") from error
        if not isinstance(cfg, DictConfig):
            raise TypeError(f"{source} must hold a mapping, got a list.")
        try:
            return DictConfigHandler(cfg=cfg).build_dataclass(
                self.settings_type, key=self.section
            )
        except (KeyError, TypeError, ValueError) as error:
            # The builder knows the key and field but not the file.
            error.add_note(f"While reading {source}.")
            raise
