"""Project-local output paths, independent of the caller's working directory.

An installed wheel uses the caller's directory as its output workspace.
Presets are package resources and do not depend on these output paths.
"""
from pathlib import Path

_source_root = Path(__file__).resolve().parents[2]
PROJECT_ROOT = (_source_root if (_source_root/'pyproject.toml').is_file()
                and (_source_root/'src'/'rain').is_dir() else Path.cwd().resolve())
VAR_DIR = PROJECT_ROOT/'var'
RENDER_DIR = VAR_DIR/'renders'
REVIEW_DIR = VAR_DIR/'reviews'
PRODUCTION_DIR = VAR_DIR/'productions'
