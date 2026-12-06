"""Tests for the layered configuration discovery."""

from __future__ import annotations

from pathlib import Path

import pytest
from config_hierarchy import HierarchyError

from pdf_remote_converter import configfiles
from pdf_remote_converter.configfiles import CONFIG_DIR_NAME, config_path
from pdf_remote_converter.exceptions import ConfigurationError

PROJECT_FILE = f"{CONFIG_DIR_NAME}.toml"
LOCAL_FILE = f"{CONFIG_DIR_NAME}.local.toml"
APP_CONFIG_DIR = f".config/{CONFIG_DIR_NAME}"


def test_the_user_layer_is_the_config_path(project_dir: Path) -> None:
    """The user scope of the hierarchy is the file config_path names."""
    _write(config_path(), 'provider_preference = ["zamzar"]\n')

    assert configfiles.discovered_locations() == (("user", config_path()),)


def test_discovery_without_files_is_empty(project_dir: Path) -> None:
    """No configuration file anywhere yields no layers."""
    assert configfiles.discovered_files() == ()
    assert configfiles.discovered_locations() == ()


def test_project_layers_precede_the_user_layer(project_dir: Path) -> None:
    """The project files win over the user file."""
    project = _write(project_dir / PROJECT_FILE, "[settings]\nfrom_project = 42\n")
    user = config_path()
    user.parent.mkdir(parents=True, exist_ok=True)
    user.write_text("[settings]\nfrom_user = 1\n", encoding="utf-8")

    files = configfiles.discovered_files()

    assert files == (project, user)
    assert [scope for scope, _ in configfiles.discovered_locations()] == ["project", "user"]


def test_local_variants_win_over_the_shared_files(project_dir: Path) -> None:
    """The .local variant is the closest project layer."""
    local = _write(project_dir / LOCAL_FILE, '[settings]\nshared = "local"\n')
    shared = _write(project_dir / PROJECT_FILE, '[settings]\nshared = "root"\n')
    nested = _write(project_dir / APP_CONFIG_DIR / "config.toml", '[settings]\nshared = "nested"\n')

    assert configfiles.discovered_files() == (local, shared, nested)


def test_parent_directories_are_searched(project_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A project file in a parent directory is part of the hierarchy."""
    root = _write(project_dir / PROJECT_FILE, "[settings]\nonly_project = 42\n")
    child = project_dir / "sub" / "inner"
    child.mkdir(parents=True)
    monkeypatch.chdir(child)

    files = configfiles.discovered_files()

    assert root in files
    assert files.index(root) == len(files) - 1


def test_dropins_are_discovered(project_dir: Path) -> None:
    """A conf.d drop-in next to the application configuration is a layer."""
    dropin = _write(project_dir / APP_CONFIG_DIR / "conf.d" / "10-extra.toml", '[settings]\nextra = "dropin"\n')

    assert dropin in configfiles.discovered_files()


def test_read_layers_merge_closest_wins(project_dir: Path) -> None:
    """A setting of a closer layer replaces the one of a farther layer."""
    project = _write(project_dir / PROJECT_FILE, '[settings]\nshared = "project"\nonly_project = 42\n')
    user = config_path()
    user.parent.mkdir(parents=True, exist_ok=True)
    user.write_text('[settings]\nshared = "user"\nonly_user = "keep"\n', encoding="utf-8")

    overlay = configfiles.read_layers((project, user)).overlay()

    assert overlay.data["settings"] == {"shared": "project", "only_project": 42, "only_user": "keep"}


def test_read_layers_report_an_invalid_file(project_dir: Path) -> None:
    """A layer that is not valid TOML is an error."""
    _write(project_dir / PROJECT_FILE, "provider_preference = [unclosed\n")

    with pytest.raises(ConfigurationError, match="TOML"):
        configfiles.read_layers((project_dir / PROJECT_FILE,))


def test_discovered_files_report_a_hierarchy_error(project_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A discovery failure of the library is a configuration error."""

    class BrokenHierarchy:
        @staticmethod
        def for_app(*args: object, **kwargs: object) -> object:
            raise HierarchyError("boom")

    monkeypatch.setattr(configfiles, "Hierarchy", BrokenHierarchy)

    with pytest.raises(ConfigurationError, match="boom"):
        configfiles.discovered_files()


def test_discovered_locations_report_a_hierarchy_error(project_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A location failure of the library is a configuration error."""

    class BrokenHierarchy:
        @staticmethod
        def for_app(*args: object, **kwargs: object) -> object:
            raise HierarchyError("boom")

    monkeypatch.setattr(configfiles, "Hierarchy", BrokenHierarchy)

    with pytest.raises(ConfigurationError, match="boom"):
        configfiles.discovered_locations()


@pytest.fixture
def project_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Run from an empty project directory, so no outside layer leaks in."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _write(path: Path, content: str) -> Path:
    """Write a configuration file and return its path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path
