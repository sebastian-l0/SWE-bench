## Context

The harness already derives all data needed for image construction through `TestSpec`: image keys, Dockerfile text, environment setup scripts, repository setup scripts, platform, language, and instance metadata. Today those artifacts are written only inside `build_image()`, immediately before the Docker API build call. As a result, users cannot prepare image build inputs for an external builder without also running local Docker.

The desired workflow separates local dataset planning from external build execution. A local command selects dataset instances and writes deterministic build contexts plus a manifest. A user-owned CI system then consumes the manifest, builds base images first, environment images second, and instance images last, pushing each image to the configured registry.


## Terminology

- **Materialization**: Generating Docker build contexts and `manifest.json` only. It does not build images, push images, create containers, or run evaluation.
- **Build context**: A directory passed to a Docker-compatible builder. It contains a `Dockerfile` plus any required setup scripts such as `setup_env.sh` or `setup_repo.sh`.
- **Manifest**: The generated `manifest.json` that describes all materialized build contexts and groups them into `base_images`, `env_images`, and `instance_images`.
- **Local image key**: The existing image key derived by `TestSpec`, such as `sweb.env.py.x86_64.<hash>:latest`. These keys preserve existing SWE-bench behavior.
- **Image prefix**: The `materialize_images --image_prefix` value, such as `ghcr.io/example/swebench-images`. It is the target repository used for base, environment, and instance target image references during materialization.
- **Target image reference**: The full image reference that external CI should build and push, derived from image prefix, local image key, and `--tag`. SWE-bench image keys are encoded into tags. Example: `ghcr.io/example/swebench-images:sweb.env.py.x86_64.<hash>.exp-001`.
- **Evaluation namespace**: The existing `run_evaluation --namespace` value. It is used only at evaluation time to pull remote instance images and is not a materialization parameter.
- **Image layer**: One of the SWE-bench image levels: base, environment, or instance. This is different from Docker filesystem layers.

## Goals / Non-Goals

**Goals:**

- Provide a Docker-free materialization path for selected dataset instances.
- Generate complete build contexts for base, environment, and instance images.
- Generate a grouped manifest with `base_images`, `env_images`, and `instance_images` for simple external CI orchestration.
- Make generated Dockerfiles self-contained for external CI builds by using target image references in `FROM` lines.
- Preserve existing local image building and evaluation behavior.

**Non-Goals:**

- Do not implement external CI, Kubernetes, registry push, or object-storage upload integrations.
- Do not change the default `run_evaluation.py` or `prepare_images.py` user flows.
- Do not require Docker daemon access for materialization.
- Do not solve distributed evaluation scheduling beyond providing image build inputs.

## Decisions

### Add a dedicated materialization entry point

Add a new harness entry point, `swebench/harness/materialize_images.py`, instead of overloading `prepare_images.py`. The command will be invoked as `python -m swebench.harness.materialize_images` and will accept dataset selection arguments plus `--image_prefix`, `--tag`, `--output_dir`, optional `--arch`, optional `--instances_file`, and optional `--overwrite` behavior. `--instance_ids` is intended for small ad hoc selections, `--instances_file` for larger batches, and omitting both means materialize the full selected split.

Rationale: `prepare_images.py` currently depends on Docker client state to filter and build images. A dedicated command keeps the new Docker-free workflow isolated and avoids regressions in existing local-build behavior.

Alternative considered: add `--dry_run` or `--materialize_only` to `prepare_images.py`. This would reuse the existing command name, but it would require untangling Docker client initialization, local image existence checks, and force rebuild semantics.

### Generate target image references outside `TestSpec`

Do not change `TestSpec` local image key semantics in the first implementation. Instead, materialization will derive target image references from local image keys:

- Strip the local tag from the key.
- Sanitize path-sensitive instance identifiers consistently with existing `_1776_` handling.
- Use `--image_prefix` as the target repository.
- Encode the sanitized local image key into the target tag.
- If `--tag` is not `latest`, append it to the target tag.

The existing `--namespace` parameter remains scoped to `run_evaluation.py` evaluation-time instance image pulling and is not part of the materialization command. Documentation should make clear that external builders should consume each manifest entry's `target_image` directly; `run_evaluation` keeps its existing remote instance image naming semantics.

Rationale: `TestSpec` is used across local evaluation, reporting, and evaluation-time instance image pulling. Changing its base/env/instance image key behavior would be more invasive than necessary.

Alternative considered: add registry-aware fields to `TestSpec` for all image levels. This may be useful later, but it risks changing existing behavior and requires broader testing.

### Keep `--namespace` out of materialization

The materialization command will use `--image_prefix`, not `--namespace`. `--image_prefix` applies to base, environment, and instance target image references during build context generation. Existing `--namespace` behavior applies only at evaluation time, where `run_evaluation.py` pulls remote instance images.

Rationale: Current `--namespace` semantics do not cover base and environment images and are coupled to evaluation-time remote instance image lookup. Reusing it for all generated image levels would blur two different stages of the workflow and risk changing existing behavior.

### Regenerate dependent Dockerfiles with target `FROM` references

Base Dockerfiles can use `test_spec.base_dockerfile` directly. Environment and instance Dockerfiles must be generated with target upstream image references:

- Environment Dockerfile uses the target base image reference in `FROM`.
- Instance Dockerfile uses the target environment image reference in `FROM`.

This can be done by calling the existing Dockerfile helper functions with explicit `base_image_key` or `env_image_name` values rather than reusing `test_spec.env_dockerfile` and `test_spec.instance_dockerfile` verbatim.

Rationale: External CI should not need to rewrite Dockerfiles or retag images between phases.

### Manifest is grouped by image layer

The manifest will include top-level metadata and three arrays: `base_images`, `env_images`, and `instance_images`. Each record includes the target image reference, relative build context path, Dockerfile name, platform, and dependency metadata appropriate for the layer.

Rationale: The user's CI can build each group in order and parallelize within a group, maximizing cache reuse while keeping orchestration simple.

Alternative considered: a flat DAG with `depends_on`. This is more general but requires CI-side topological sorting and is unnecessary for the existing three-level SWE-bench image model.

### Build context writing is a reusable helper

Extract or add a small helper that writes a build context directory: `Dockerfile` plus optional setup scripts. Materialization uses it without calling Docker; existing build code may continue using its current path or be updated to use the helper if low-risk.

Rationale: This keeps file-writing rules consistent and avoids duplicating script/Dockerfile emission logic.

## Risks / Trade-offs

- Target image references differ from existing `TestSpec` keys -> Keep mapping explicit in the manifest and avoid changing existing local evaluation semantics.
- Build context directories may collide with previous output -> Fail safely by default and replace existing materialized output only when `--overwrite` is provided.
- Users may expect CI manifests or K8s YAML -> Keep scope limited to Docker build contexts plus manifest; external CI remains user-owned.
- Dataset loading can still require network for HuggingFace datasets -> This matches existing harness behavior; local JSON dataset paths remain supported by existing loading code.
- Dockerfile helper calls must preserve language-specific formatting and docker specs -> Reuse existing helper functions and `DEFAULT_DOCKER_SPECS` merging logic rather than constructing Dockerfiles manually.
