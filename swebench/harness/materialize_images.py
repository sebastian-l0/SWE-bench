from __future__ import annotations

import json
import shutil

from argparse import ArgumentParser
from pathlib import Path

from swebench.harness.constants import DEFAULT_DOCKER_SPECS, KEY_INSTANCE_ID, LATEST
from swebench.harness.dockerfiles import get_dockerfile_env, get_dockerfile_instance
from swebench.harness.image_context import (
    get_build_context_dir_name,
    get_target_image_reference,
    write_build_context,
)
from swebench.harness.test_spec.test_spec import TestSpec, make_test_spec
from swebench.harness.utils import load_swebench_dataset, str2bool


MANIFEST_SCHEMA_VERSION = "1.0"


def read_instance_ids_file(path: str | Path) -> list[str]:
    return [
        line.strip()
        for line in Path(path).read_text().splitlines()
        if line.strip()
    ]


def prepare_output_dir(output_dir: Path, overwrite: bool) -> None:
    if output_dir.exists() and any(output_dir.iterdir()):
        if not overwrite:
            raise FileExistsError(
                f"Output directory {output_dir} already contains files. "
                "Use --overwrite to replace it."
            )
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)


def make_relative_context_path(layer: str, image_reference: str) -> Path:
    return Path("contexts") / layer / get_build_context_dir_name(image_reference)


def materialize_test_specs(
    test_specs: list[TestSpec],
    dataset_name: str,
    split: str,
    image_prefix: str,
    tag: str,
    output_dir: Path,
    arch: str,
    overwrite: bool = False,
) -> dict:
    prepare_output_dir(output_dir, overwrite)
    selected_instance_ids = [test_spec.instance_id for test_spec in test_specs]

    base_images: dict[str, dict] = {}
    env_images: dict[str, dict] = {}
    instance_images: list[dict] = []

    for test_spec in test_specs:
        base_target = get_target_image_reference(
            test_spec.base_image_key, image_prefix, tag
        )
        env_target = get_target_image_reference(test_spec.env_image_key, image_prefix, tag)
        instance_target = get_target_image_reference(
            test_spec.instance_image_key, image_prefix, tag
        )

        if test_spec.base_image_key not in base_images:
            context_path = make_relative_context_path("base", base_target)
            write_build_context(output_dir / context_path, test_spec.base_dockerfile)
            base_images[test_spec.base_image_key] = {
                "local_image_key": test_spec.base_image_key,
                "target_image": base_target,
                "context_path": context_path.as_posix(),
                "dockerfile": "Dockerfile",
                "platform": test_spec.platform,
                "language": test_spec.language,
            }

        if test_spec.env_image_key not in env_images:
            context_path = make_relative_context_path("env", env_target)
            env_dockerfile = get_dockerfile_env(
                test_spec.platform,
                test_spec.arch,
                test_spec.language,
                base_target,
                **{**DEFAULT_DOCKER_SPECS, **test_spec.docker_specs},
            )
            write_build_context(
                output_dir / context_path,
                env_dockerfile,
                {"setup_env.sh": test_spec.setup_env_script},
            )
            env_images[test_spec.env_image_key] = {
                "local_image_key": test_spec.env_image_key,
                "target_image": env_target,
                "context_path": context_path.as_posix(),
                "dockerfile": "Dockerfile",
                "platform": test_spec.platform,
                "language": test_spec.language,
                "base_image": base_target,
                "base_local_image_key": test_spec.base_image_key,
            }

        context_path = make_relative_context_path("instances", instance_target)
        instance_dockerfile = get_dockerfile_instance(
            test_spec.platform, test_spec.language, env_target
        )
        write_build_context(
            output_dir / context_path,
            instance_dockerfile,
            {"setup_repo.sh": test_spec.install_repo_script},
        )
        instance_images.append(
            {
                "instance_id": test_spec.instance_id,
                "local_image_key": test_spec.instance_image_key,
                "target_image": instance_target,
                "context_path": context_path.as_posix(),
                "dockerfile": "Dockerfile",
                "platform": test_spec.platform,
                "language": test_spec.language,
                "env_image": env_target,
                "env_local_image_key": test_spec.env_image_key,
            }
        )

    platform = test_specs[0].platform if test_specs else None
    manifest = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "dataset_name": dataset_name,
        "split": split,
        "image_prefix": image_prefix,
        "tag": tag,
        "arch": arch,
        "platform": platform,
        "instance_ids": selected_instance_ids,
        "base_images": list(base_images.values()),
        "env_images": list(env_images.values()),
        "instance_images": instance_images,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )
    return manifest


def load_selected_dataset(
    dataset_name: str,
    split: str,
    instance_ids: list[str] | None = None,
    instances_file: str | None = None,
):
    selected_ids = list(instance_ids or [])
    if instances_file is not None:
        selected_ids.extend(read_instance_ids_file(instances_file))
    return load_swebench_dataset(dataset_name, split, selected_ids or None)


def main(
    dataset_name: str,
    split: str,
    instance_ids: list[str] | None,
    instances_file: str | None,
    image_prefix: str,
    tag: str,
    output_dir: str,
    arch: str,
    overwrite: bool,
):
    dataset = load_selected_dataset(dataset_name, split, instance_ids, instances_file)
    test_specs = [make_test_spec(instance, arch=arch) for instance in dataset]
    manifest = materialize_test_specs(
        test_specs=test_specs,
        dataset_name=dataset_name,
        split=split,
        image_prefix=image_prefix,
        tag=tag,
        output_dir=Path(output_dir),
        arch=arch,
        overwrite=overwrite,
    )
    print(
        "Materialized "
        f"{len(manifest['base_images'])} base, "
        f"{len(manifest['env_images'])} environment, and "
        f"{len(manifest['instance_images'])} instance image contexts "
        f"under {output_dir}."
    )
    return manifest


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument(
        "--dataset_name",
        type=str,
        default="SWE-bench/SWE-bench_Lite",
        help="Name of the dataset to use",
    )
    parser.add_argument("--split", type=str, default="test", help="Split to use")
    parser.add_argument(
        "--instance_ids",
        nargs="+",
        type=str,
        help="Instance IDs to materialize (space separated)",
    )
    parser.add_argument(
        "--instances_file",
        type=str,
        help="File containing one instance ID per line",
    )
    parser.add_argument(
        "--image_prefix",
        type=str,
        required=True,
        help="Registry/repository prefix for generated target image references",
    )
    parser.add_argument(
        "--tag",
        type=str,
        default=LATEST,
        help="Tag for generated target image references",
    )
    parser.add_argument(
        "--output_dir",
        type=str,
        required=True,
        help="Directory where build contexts and manifest.json are written",
    )
    parser.add_argument(
        "--arch",
        type=str,
        choices=["x86_64", "arm64"],
        default="x86_64",
        help="Architecture for generated TestSpec objects",
    )
    parser.add_argument(
        "--overwrite",
        type=str2bool,
        default=False,
        help="Replace output_dir if it already contains files",
    )
    args = parser.parse_args()
    main(**vars(args))
