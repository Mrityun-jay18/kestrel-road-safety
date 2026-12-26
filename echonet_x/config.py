"""YAML configuration loader for EchoNet-X v2."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import yaml


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "default.yaml"


def load_config(config_path: Optional[str | Path] = None) -> Dict[str, Any]:
    """Load EchoNet-X configuration YAML from path or default."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid YAML config structure in {path}")
    return data
