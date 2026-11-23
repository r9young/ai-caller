"""Load the answer booklet from a YAML file (default: backend/data/booklet.yaml)."""

from pathlib import Path

import yaml

from app.booklet.booklet import Booklet


class BookletError(ValueError):
    pass


def load_booklet(path: Path) -> Booklet:
    """The booklet at `path`, or an empty one if the file doesn't exist yet."""
    if not path.exists():
        return Booklet()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return Booklet.model_validate(data)
    except (yaml.YAMLError, ValueError) as e:
        raise BookletError(f"Problem in {path.name}: {e}") from e
