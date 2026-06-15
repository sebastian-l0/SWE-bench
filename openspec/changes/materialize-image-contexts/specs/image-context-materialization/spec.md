## ADDED Requirements

### Requirement: Materialize image contexts without Docker
The system SHALL provide a command that generates Docker build contexts for selected SWE-bench dataset instances without connecting to a Docker daemon or invoking Docker builds.

#### Scenario: Generate contexts from selected instances
- **WHEN** the user runs `python -m swebench.harness.materialize_images` with a dataset name, split, `--image_prefix`, `--tag`, output directory, and selected instance IDs
- **THEN** the system writes all required base, environment, and instance build contexts under the output directory

#### Scenario: Run without Docker daemon
- **WHEN** Docker is not installed or no Docker daemon is available
- **THEN** the materialization command completes without attempting Docker client initialization

#### Scenario: Select instances from a file
- **WHEN** the user provides `--instances_file` containing one instance ID per line
- **THEN** the system materializes contexts only for those listed instances

#### Scenario: Materialize full split by default
- **WHEN** the user provides neither `--instance_ids` nor `--instances_file`
- **THEN** the system materializes contexts for all instances in the selected dataset split

#### Scenario: Prevent accidental overwrite
- **WHEN** the output directory already contains materialized output and `--overwrite` is not provided
- **THEN** the command fails without replacing existing build context files or manifest data

### Requirement: Generate grouped build manifest
The system SHALL write a `manifest.json` file that groups images into `base_images`, `env_images`, and `instance_images` arrays.

#### Scenario: Manifest supports staged CI builds
- **WHEN** materialization completes successfully
- **THEN** the manifest contains top-level metadata and separate image arrays for base, environment, and instance build phases

#### Scenario: Manifest entries describe build contexts
- **WHEN** a CI system reads an image entry from the manifest
- **THEN** the entry contains the target image reference, relative build context path, Dockerfile name, platform, and layer dependency metadata

### Requirement: Use target image references in Dockerfiles
The system SHALL generate environment and instance Dockerfiles whose `FROM` lines reference the target image references derived from the provided `--image_prefix` and `--tag` values.

#### Scenario: Environment Dockerfile references target base image
- **WHEN** an environment image build context is generated
- **THEN** its Dockerfile uses the corresponding target base image reference in the `FROM` line

#### Scenario: Instance Dockerfile references target environment image
- **WHEN** an instance image build context is generated
- **THEN** its Dockerfile uses the corresponding target environment image reference in the `FROM` line

### Requirement: Deduplicate shared image contexts
The system SHALL generate at most one build context and one manifest entry for each unique base image and each unique environment image required by the selected instances.

#### Scenario: Multiple instances share an environment image
- **WHEN** multiple selected instances resolve to the same environment image key
- **THEN** the output contains one environment build context for that image and each relevant instance manifest entry references it

#### Scenario: Multiple environments share a base image
- **WHEN** multiple environment images resolve to the same base image key
- **THEN** the output contains one base build context for that image and each relevant environment manifest entry references it

### Requirement: Preserve existing build and evaluation behavior
The system SHALL add image context materialization without changing the existing local image build and evaluation workflows, including the existing evaluation namespace behavior.

#### Scenario: Existing evaluation command remains unchanged
- **WHEN** users run the existing evaluation command without materialization-specific arguments
- **THEN** it uses the existing local images or evaluation-time remote instance images as before

#### Scenario: Existing image preparation remains unchanged
- **WHEN** users run the existing image preparation command
- **THEN** it continues to build images through the Docker daemon as before

### Requirement: Separate materialization image prefix from evaluation namespace
The system SHALL use `--image_prefix` for materialization target image reference generation and SHALL NOT require or reinterpret `--namespace` in the materialization command.

#### Scenario: Materialization uses image prefix as target repository
- **WHEN** the user provides `--image_prefix ghcr.io/example/swebench-images` and `--tag exp-001`
- **THEN** generated base, environment, and instance target image references all use `ghcr.io/example/swebench-images` as the repository and encode SWE-bench image keys plus `exp-001` in the image tag

#### Scenario: Evaluation namespace remains separate
- **WHEN** users later run existing evaluation with `--namespace ghcr.io/example/swebench` and `--instance_image_tag exp-001`
- **THEN** existing evaluation behavior uses those values to pull evaluation-time remote instance images
