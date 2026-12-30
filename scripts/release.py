
import argparse
import json
import re
from pathlib import Path

from tfe import TFEClient


PREVIOUS_ENVIRONMENT = {
    "dev": None,
    "staging": "dev",
    "prod": "staging",
}


def resolve_release(registry, application, release_id):
    for value in (application, release_id):
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", value):
            raise ValueError("Invalid release identifier")

    path = (
        Path(registry)
        / "releases"
        / application
        / f"{release_id}.json"
    )

    if not path.is_file():
        raise RuntimeError("Release not found")

    release = json.loads(path.read_text())

    if release["release_id"] != release_id:
        raise RuntimeError("Release identity mismatch")

    return release


def validate_promotion(client, release, organization, target):
    previous = PREVIOUS_ENVIRONMENT[target]

    if previous is None:
        return

    workspace = client.get_workspace(
        organization,
        f"lab04-payments-{previous}",
    )

    for deployment in release.get("deployments", []):
        if deployment["workspace"] != workspace["id"]:
            continue

        run = client.get_run(deployment["run_id"])

        actual_workspace = (
            run["relationships"]["workspace"]["data"]["id"]
        )

        actual_config = (
            run["relationships"]
            ["configuration-version"]["data"]["id"]
        )

        if (
            actual_workspace == workspace["id"]
            and actual_config
            == release["configuration_version_id"]
            and run["attributes"]["status"] == "applied"
        ):
            return

    raise RuntimeError(
        f"No successful {previous} deployment "
        "found for this release"
    )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--registry", required=True)
    parser.add_argument("--application", required=True)
    parser.add_argument("--release-id", required=True)
    parser.add_argument("--organization", required=True)
    parser.add_argument(
        "--environment",
        choices=["dev", "staging", "prod"],
        required=True,
    )

    args = parser.parse_args()

    release = resolve_release(
        args.registry,
        args.application,
        args.release_id,
    )

    validate_promotion(
        TFEClient(),
        release,
        args.organization,
        args.environment,
    )

    print(json.dumps({
        "release_id": release["release_id"],
        "commit_sha": release["commit_sha"],
        "configuration_id":
            release["configuration_version_id"],
    }))


if __name__ == "__main__":
    main()
