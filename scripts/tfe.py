import sys
import time
import argparse
import json
import os
import urllib.request
import urllib.error


class TFEClient:
    def __init__(self):
        self.base_url = os.environ["TFE_URL"].rstrip("/")
        self.token = os.environ["TFE_TOKEN"]

    def request(self, method, path, payload=None):
        data = (
            json.dumps(payload).encode()
            if payload is not None
            else None
        )

        request = urllib.request.Request(
            f"{self.base_url}/{path.lstrip('/')}",
            data=data,
            method=method,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/vnd.api+json",
            },
        )

        try:
            with urllib.request.urlopen(
                request, timeout=30
            ) as response:
                body = response.read()
                return json.loads(body) if body else None

        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"TFE API request failed: HTTP {exc.code}"
            ) from None

    def get_workspace(self, organization, name):
        return self.request(
            "GET",
            f"organizations/{organization}/workspaces/{name}",
        )["data"]

    def create_run(self, workspace_id, config_id, message):
        payload = {
            "data": {
                "type": "runs",
                "attributes": {
                    "message": message,
                    "auto-apply": False,
                },
                "relationships": {
                    "workspace": {
                        "data": {
                            "type": "workspaces",
                            "id": workspace_id,
                        }
                    },
                    "configuration-version": {
                        "data": {
                            "type": "configuration-versions",
                            "id": config_id,
                        }
                    },
                },
            }
        }

        return self.request(
            "POST", "runs", payload
        )["data"]

    def get_run(self, run_id):
        return self.request(
            "GET", f"runs/{run_id}"
        )["data"]

    
    def wait_for_run(
        self,
        run_id,
        timeout=1800,
        interval=15,
    ):
        successful = {
            "applied",
            "planned_and_finished",
        }

        unsuccessful = {
            "errored",
            "canceled",
            "force_canceled",
            "discarded",
        }

        deadline = time.monotonic() + timeout

        while time.monotonic() < deadline:
            run = self.get_run(run_id)
            status = run["attributes"]["status"]

            print(
                f"{run_id}: {status}",
                file=sys.stderr,
                flush=True,
            )

            if status in successful:
                return run

            if status in unsuccessful:
                raise RuntimeError(
                    f"Terraform run ended: {status}"
                )

            time.sleep(interval)

        raise TimeoutError(
            f"Monitoring timed out for {run_id}. "
            "Terraform run may still be active."
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--organization", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--configuration-id", required=True)
    parser.add_argument("--message", required=True)
    args = parser.parse_args()

    client = TFEClient()

    workspace = client.get_workspace(
        args.organization, args.workspace
    )

    run = client.create_run(
        workspace["id"],
        args.configuration_id,
        args.message,
    )

    print(json.dumps({
        "run_id": run["id"],
        "workspace_id": workspace["id"],
        "configuration_id": (
            run["relationships"]
            ["configuration-version"]["data"]["id"]
        ),
        "status": run["attributes"]["status"],
    }))


if __name__ == "__main__":
    main()
