## Why

SWE-bench already models evaluation images as base, environment, and instance layers, but the current image preparation path writes Docker build contexts only as a side effect of invoking the local Docker daemon. Teams that build images in external CI or Kubernetes infrastructure need a way to materialize those build inputs locally without performing any local image builds.

This change enables a split control-plane/execution-plane workflow: locally select dataset instances and generate deterministic Docker build contexts plus a manifest, then let an external CI system build and push images outside the local harness before evaluation.

## What Changes

- Add a new `swebench.harness.materialize_images` command that accepts dataset selection, `--image_prefix`, `--tag`, `--output_dir`, optional `--arch`, optional `--instances_file`, and optional `--overwrite` arguments.
- Generate Docker build contexts for all required base, environment, and instance images without connecting to Docker or building images.
- Generate a grouped `manifest.json` with `base_images`, `env_images`, and `instance_images` sections so external CI can build each image layer in order and parallelize within each layer.
- Ensure generated environment and instance Dockerfiles use target image references in their `FROM` lines.
- Preserve existing local evaluation and image-building behavior; no breaking changes to `run_evaluation.py`, `prepare_images.py`, or the existing `--namespace` evaluation parameter are intended.

## Capabilities

### New Capabilities
- `image-context-materialization`: Generate Docker build contexts and a grouped manifest for selected SWE-bench dataset instances without building images locally.

### Modified Capabilities

None.

## Impact

- Affected code: `swebench/harness/` image preparation utilities, test spec Dockerfile generation helpers, and tests for harness image context generation.
- New CLI surface: `python -m swebench.harness.materialize_images ...`.
- New output artifact: a deterministic directory tree containing Dockerfiles, setup scripts, and `manifest.json`.
- No new runtime dependency is expected; this should reuse existing dataset loading and `TestSpec` generation code.
