import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from swebench.harness.image_context import (
    get_build_context_dir_name,
    get_target_image_reference,
    write_build_context,
)
from swebench.harness.materialize_images import (
    load_selected_dataset,
    main,
    materialize_test_specs,
)
from swebench.harness.test_spec.test_spec import TestSpec


def make_spec(instance_id: str, env_script_list: list[str] | None = None) -> TestSpec:
    return TestSpec(
        instance_id=instance_id,
        repo="django/django",
        version="4.2",
        repo_script_list=["echo install repo"],
        eval_script_list=["echo eval"],
        env_script_list=env_script_list or ["echo setup env"],
        arch="x86_64",
        FAIL_TO_PASS=[],
        PASS_TO_PASS=[],
        language="py",
        docker_specs={},
        namespace=None,
    )


class MaterializeImagesTests(unittest.TestCase):
    def test_target_image_reference_and_context_dir_name(self):
        target = get_target_image_reference(
            "sweb.eval.x86_64.django__django-123:latest",
            "ghcr.io/example/swebench/",
            "exp-001",
        )
        self.assertEqual(
            target,
            "ghcr.io/example/swebench:sweb.eval.x86_64.django_1776_django-123.exp-001",
        )
        self.assertEqual(
            get_build_context_dir_name(target),
            "ghcr.io_example_swebench_sweb.eval.x86_64.django_1776_django-123.exp-001",
        )

        self.assertEqual(
            get_target_image_reference(
                "sweb.base.py.x86_64:latest",
                "agentkit-platform-2100483201-cn-beijing.cr.volces.com/sebs-io/swebench",
                "latest",
            ),
            "agentkit-platform-2100483201-cn-beijing.cr.volces.com/sebs-io/swebench:sweb.base.py.x86_64",
        )

    def test_write_build_context(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            write_build_context(
                Path(temp_dir),
                "FROM ubuntu:22.04\n",
                {"setup_env.sh": "#!/bin/bash\n"},
            )
            self.assertEqual(
                (Path(temp_dir) / "Dockerfile").read_text(), "FROM ubuntu:22.04\n"
            )
            self.assertEqual(
                (Path(temp_dir) / "setup_env.sh").read_text(), "#!/bin/bash\n"
            )

    def test_materialize_dedupes_contexts_and_uses_target_froms(self):
        specs = [
            make_spec("django__django-1"),
            make_spec("django__django-2"),
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            manifest = materialize_test_specs(
                test_specs=specs,
                dataset_name="fixture",
                split="test",
                image_prefix="ghcr.io/example/swebench",
                tag="exp-001",
                output_dir=Path(temp_dir),
                arch="x86_64",
            )
            self.assertEqual(len(manifest["base_images"]), 1)
            self.assertEqual(len(manifest["env_images"]), 1)
            self.assertEqual(len(manifest["instance_images"]), 2)

            env_entry = manifest["env_images"][0]
            env_dockerfile = (
                Path(temp_dir) / env_entry["context_path"] / "Dockerfile"
            ).read_text()
            self.assertIn(
                f"FROM --platform=linux/x86_64 {env_entry['base_image']}",
                env_dockerfile,
            )

            instance_entry = manifest["instance_images"][0]
            instance_dockerfile = (
                Path(temp_dir) / instance_entry["context_path"] / "Dockerfile"
            ).read_text()
            self.assertIn(
                f"FROM --platform=linux/x86_64 {instance_entry['env_image']}",
                instance_dockerfile,
            )

            loaded_manifest = json.loads((Path(temp_dir) / "manifest.json").read_text())
            self.assertEqual(loaded_manifest, manifest)
            self.assertFalse(loaded_manifest["base_images"][0]["context_path"].startswith("/"))

    def test_instances_file_and_full_split_selection(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            instances_file = Path(temp_dir) / "instances.txt"
            instances_file.write_text("django__django-1\n\n django__django-2 \n")

            with patch(
                "swebench.harness.materialize_images.load_swebench_dataset"
            ) as load_dataset:
                load_dataset.return_value = []
                load_selected_dataset(
                    "fixture",
                    "test",
                    ["django__django-3"],
                    str(instances_file),
                )
                load_dataset.assert_called_once_with(
                    "fixture",
                    "test",
                    ["django__django-3", "django__django-1", "django__django-2"],
                )

            with patch(
                "swebench.harness.materialize_images.load_swebench_dataset"
            ) as load_dataset:
                load_dataset.return_value = []
                load_selected_dataset("fixture", "test")
                load_dataset.assert_called_once_with("fixture", "test", None)

    def test_overwrite_safety(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            (output_dir / "existing.txt").write_text("do not replace")
            with self.assertRaises(FileExistsError):
                materialize_test_specs(
                    test_specs=[make_spec("django__django-1")],
                    dataset_name="fixture",
                    split="test",
                    image_prefix="ghcr.io/example/swebench",
                    tag="exp-001",
                    output_dir=output_dir,
                    arch="x86_64",
                )

            manifest = materialize_test_specs(
                test_specs=[make_spec("django__django-1")],
                dataset_name="fixture",
                split="test",
                image_prefix="ghcr.io/example/swebench",
                tag="exp-001",
                output_dir=output_dir,
                arch="x86_64",
                overwrite=True,
            )
            self.assertFalse((output_dir / "existing.txt").exists())
            self.assertEqual(manifest["instance_ids"], ["django__django-1"])

    def test_main_does_not_initialize_docker(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch(
                "swebench.harness.materialize_images.load_swebench_dataset"
            ) as load_dataset:
                load_dataset.return_value = [{"instance_id": "django__django-1"}]
                with patch(
                    "swebench.harness.materialize_images.make_test_spec"
                ) as patched_make_test_spec:
                    patched_make_test_spec.return_value = make_spec("django__django-1")
                    with patch("docker.from_env") as docker_from_env:
                        main(
                            dataset_name="fixture",
                            split="test",
                            instance_ids=["django__django-1"],
                            instances_file=None,
                            image_prefix="ghcr.io/example/swebench",
                            tag="exp-001",
                            output_dir=temp_dir,
                            arch="x86_64",
                            overwrite=False,
                        )
                        docker_from_env.assert_not_called()


if __name__ == "__main__":
    unittest.main()
