## 1. Build context generation utilities

- [x] 1.1 Add a reusable helper for writing Docker build contexts containing `Dockerfile` and optional setup scripts.
- [x] 1.2 Add utilities for deriving target image references from local SWE-bench image keys, `image_prefix`, and `tag`.
- [x] 1.3 Add utilities for deriving safe, deterministic build context directory names from image references.

## 2. Materialization command

- [x] 2.1 Add a new `swebench.harness.materialize_images` CLI entry point with dataset, split, instance IDs, instances file, `--image_prefix`, `--tag`, output directory, architecture, and overwrite arguments.
- [x] 2.2 Load and filter the requested dataset instances using existing harness dataset loading behavior, supporting `--instance_ids`, `--instances_file`, or the full split when neither is provided.
- [x] 2.3 Convert selected instances to `TestSpec` objects without initializing a Docker client.
- [x] 2.4 Generate deduplicated base image build contexts for all required base images.
- [x] 2.5 Generate deduplicated environment image build contexts whose Dockerfiles reference target base image references.
- [x] 2.6 Generate instance image build contexts whose Dockerfiles reference target environment image references.

## 3. Manifest generation

- [x] 3.1 Generate `manifest.json` with top-level metadata including schema version, dataset name, split, `--image_prefix`, `--tag`, architecture, platform, and selected instance IDs.
- [x] 3.2 Populate `base_images` entries with target image reference, build context path, Dockerfile name, platform, and language metadata.
- [x] 3.3 Populate `env_images` entries with target image reference, build context path, Dockerfile name, platform, and `base_image` dependency.
- [x] 3.4 Populate `instance_images` entries with instance ID, target image reference, build context path, Dockerfile name, platform, and `env_image` dependency.
- [x] 3.5 Ensure manifest paths are relative to the output directory and stable across repeated runs.

## 4. Validation and tests

- [x] 4.1 Add unit tests for target-image-reference derivation and build context directory naming.
- [x] 4.2 Add tests that materialization does not initialize or require Docker.
- [x] 4.3 Add tests for deduplicating shared base and environment build contexts.
- [x] 4.4 Add tests that generated env and instance Dockerfiles use target `FROM` references.
- [x] 4.5 Add an integration-style test using a small fixture dataset or selected lightweight instances to verify output directory structure and manifest content.
- [x] 4.6 Add tests for `--instances_file`, full-split default selection, and safe failure without `--overwrite`.

## 5. Documentation

- [x] 5.1 Document the materialization command and its intended external CI workflow.
- [x] 5.2 Include an example manifest consumption flow that builds base images, then env images, then instance images.
- [x] 5.3 Document that `materialize_images --image_prefix` is the external-build target repository, that SWE-bench image keys are encoded into target tags, and that `run_evaluation --namespace` keeps its existing remote instance image semantics.
