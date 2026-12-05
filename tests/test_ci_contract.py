from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "ci.yml"


def load_workflow() -> dict:
    """Load CI workflow without converting the YAML key 'on' to a boolean."""
    with WORKFLOW_PATH.open(encoding="utf-8") as file:
        return yaml.load(file, Loader=yaml.BaseLoader)


def normalize_command(command: str) -> str:
    """Normalize whitespace in multi-line shell commands."""
    return " ".join(command.split())


def find_step(steps: list[dict], name: str) -> dict:
    """Return a workflow step by its name."""
    for step in steps:
        if step.get("name") == name:
            return step

    raise AssertionError(f"Workflow step not found: {name}")


def test_workflow_file_exists():
    assert WORKFLOW_PATH.is_file()


def test_workflow_has_expected_triggers():
    workflow = load_workflow()
    events = workflow["on"]

    assert "pull_request" in events
    assert "workflow_dispatch" in events
    assert events["push"]["branches"] == ["main"]
    assert "pull_request_target" not in events


def test_workflow_has_read_only_permissions():
    workflow = load_workflow()

    assert workflow["permissions"] == {"contents": "read"}


def test_workflow_has_concurrency_control():
    workflow = load_workflow()
    concurrency = workflow["concurrency"]

    assert concurrency["group"] == "${{ github.workflow }}-${{ github.ref }}"
    assert concurrency["cancel-in-progress"] == "true"


def test_checkout_steps_do_not_persist_credentials():
    workflow = load_workflow()

    checkout_steps = [
        step
        for job in workflow["jobs"].values()
        for step in job["steps"]
        if step.get("uses", "").startswith("actions/checkout@")
    ]

    assert len(checkout_steps) == 2

    for step in checkout_steps:
        assert step["with"]["persist-credentials"] == "false"


def test_workflow_has_expected_jobs():
    workflow = load_workflow()
    jobs = workflow["jobs"]

    assert "quality" in jobs
    assert "container" in jobs
    assert jobs["container"]["needs"] == "quality"


def test_quality_steps_run_in_expected_order():
    workflow = load_workflow()
    steps = workflow["jobs"]["quality"]["steps"]

    expected_names = [
        "Install dependencies",
        "Lint",
        "Check formatting",
        "Validate data contract",
        "Run tests",
        "Export OpenAPI",
        "Smoke training",
        "Smoke Prefect flow",
        "Registry smoke",
        "Upload diagnostics",
    ]

    actual_names = [step.get("name") for step in steps if step.get("name") in expected_names]

    assert actual_names == expected_names


def test_install_dependencies_runs_required_command():
    workflow = load_workflow()
    steps = workflow["jobs"]["quality"]["steps"]

    install = find_step(steps, "Install dependencies")

    assert normalize_command(install["run"]) == (
        'python -m pip install -e ".[dev,tracking,orchestration]"'
    )


def test_validate_data_contract_runs_required_command():
    workflow = load_workflow()
    steps = workflow["jobs"]["quality"]["steps"]

    validate = find_step(steps, "Validate data contract")

    assert normalize_command(validate["run"]) == (
        "python -m mlops_team1.validate_data "
        "--data tests/fixtures/flights_sample_v1.csv "
        "--contract data/contract.json "
        "--report reports/validation/ci.json"
    )


def test_export_openapi_runs_required_command():
    workflow = load_workflow()
    steps = workflow["jobs"]["quality"]["steps"]

    export = find_step(steps, "Export OpenAPI")

    assert normalize_command(export["run"]) == (
        "python scripts/export_openapi.py --output reports/openapi/ci-openapi.json"
    )


def test_smoke_training_runs_required_command():
    workflow = load_workflow()
    steps = workflow["jobs"]["quality"]["steps"]

    smoke = find_step(steps, "Smoke training")

    assert normalize_command(smoke["run"]) == (
        "python -m mlops_team1.train "
        "--data tests/fixtures/flights_sample_v1.csv "
        '--model "$RUNNER_TEMP/ci-smoke.joblib"'
    )


def test_smoke_prefect_flow_uses_the_local_api_and_versioned_fixture():
    workflow = load_workflow()
    steps = workflow["jobs"]["quality"]["steps"]
    smoke = find_step(steps, "Smoke Prefect flow")
    command = normalize_command(smoke["run"])

    assert smoke["env"]["PREFECT_SERVER_EPHEMERAL_ENABLED"] == "true"
    assert command.startswith("python -m mlops_team1.orchestration ")
    assert "--data tests/fixtures/flights_lr9_smoke.csv" in command
    assert "--contract data/contract.json" in command
    assert "--run-dir reports/prefect/ci" in command
    assert "--minimum-roc-auc 0.5" in command


def test_quality_job_runs_lint_and_format_checks():
    workflow = load_workflow()
    steps = workflow["jobs"]["quality"]["steps"]

    lint = find_step(steps, "Lint")
    formatting = find_step(steps, "Check formatting")

    assert normalize_command(lint["run"]) == "python -m ruff check ."
    assert normalize_command(formatting["run"]) == ("python -m ruff format --check .")


def test_quality_job_runs_pytest_with_junit_report():
    workflow = load_workflow()
    steps = workflow["jobs"]["quality"]["steps"]

    pytest_step = find_step(steps, "Run tests")
    command = normalize_command(pytest_step["run"])

    assert "python -m pytest -q" in command
    assert "--junitxml=reports/tests/ci.xml" in command


def test_diagnostics_are_uploaded_even_after_failure():
    workflow = load_workflow()
    steps = workflow["jobs"]["quality"]["steps"]

    upload = find_step(steps, "Upload diagnostics")

    assert upload["if"] == "always()"
    assert upload["uses"].startswith("actions/upload-artifact@")

    artifact = upload["with"]

    assert "github.run_id" in artifact["name"]
    assert "github.run_attempt" in artifact["name"]
    assert artifact["retention-days"] == "14"
    assert artifact["if-no-files-found"] == "warn"

    paths = artifact["path"]
    assert "reports/validation/ci.json" in paths
    assert "reports/tests/ci.xml" in paths
    assert "reports/openapi/ci-openapi.json" in paths
    assert "reports/prefect/ci/*.json" in paths
    assert "reports/registry/*.json" in paths


def test_registry_smoke_runs_selected_integration_tests():
    workflow = load_workflow()
    steps = workflow["jobs"]["quality"]["steps"]

    smoke = find_step(steps, "Registry smoke")

    assert normalize_command(smoke["run"]) == (
        "python -m pytest -q tests/test_registry_integration.py"
    )
    assert smoke["env"]["REGISTRY_SMOKE_REPORT_DIR"] == "reports/registry"


def test_container_job_builds_immutable_image():
    workflow = load_workflow()
    steps = workflow["jobs"]["container"]["steps"]

    build_step = find_step(steps, "Build immutable image tag")
    command = normalize_command(build_step["run"])

    assert command == "docker build --tag mlops-flight-delay:${{ github.sha }} ."
    assert "latest" not in command
