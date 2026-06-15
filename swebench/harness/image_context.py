from __future__ import annotations

import re

from pathlib import Path


def write_build_context(
    build_dir: Path,
    dockerfile: str,
    setup_scripts: dict[str, str] | None = None,
) -> None:
    """Write a Docker build context without invoking Docker."""
    build_dir.mkdir(parents=True, exist_ok=True)
    setup_scripts = setup_scripts or {}
    for setup_script_name, setup_script in setup_scripts.items():
        (build_dir / setup_script_name).write_text(setup_script)
    (build_dir / "Dockerfile").write_text(dockerfile)


def strip_image_tag(image_key: str) -> str:
    image_path = image_key.rsplit("/", 1)[-1]
    if ":" not in image_path:
        return image_key
    return image_key.rsplit(":", 1)[0]


def get_target_image_reference(
    local_image_key: str,
    image_prefix: str,
    tag: str,
) -> str:
    """Map a local SWE-bench image key to the target registry reference."""
    image_name = strip_image_tag(local_image_key).replace("__", "_1776_")
    target_tag = image_name if tag == "latest" else f"{image_name}.{tag}"
    return f"{image_prefix.rstrip('/')}:{target_tag}"


def get_build_context_dir_name(image_reference: str) -> str:
    """Return a path-safe, deterministic directory name for an image reference."""
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", image_reference).strip("_")
