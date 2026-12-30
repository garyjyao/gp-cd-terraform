
import argparse
import json

from tfe import TFEClient


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--timeout",
        type=int,
        default=1800,
    )

    args = parser.parse_args()

    run = TFEClient().wait_for_run(
        args.run_id,
        timeout=args.timeout,
    )

    print(json.dumps({
        "run_id": run["id"],
        "status": run["attributes"]["status"],
    }))


if __name__ == "__main__":
    main()
