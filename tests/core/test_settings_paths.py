from pathlib import Path

from core.settings import PROJECT_ROOT, Settings


def test_project_root_is_the_repository_root() -> None:
    assert PROJECT_ROOT.is_absolute()
    assert (PROJECT_ROOT / "pyproject.toml").is_file()


def test_default_data_dir_does_not_depend_on_cwd() -> None:
    default = Settings.model_fields["data_dir"].default

    assert isinstance(default, Path)
    assert default == PROJECT_ROOT / "data"
