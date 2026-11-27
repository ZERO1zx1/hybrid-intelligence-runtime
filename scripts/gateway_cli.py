"""Operate the configured loopback inference gateway."""
import argparse
import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("status", "cancel", "health", "models", "metrics"):
        command_parser = subparsers.add_parser(command)
        command_parser.add_argument("--port", type=int, default=18094)
        if command in {"status", "cancel"}:
            command_parser.add_argument("task_id")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    path = f"/{args.command}"
    if args.command in {"status", "cancel"}:
        path = "/tasks/" + quote(args.task_id, safe="")
    request = Request(f"http://127.0.0.1:{args.port}{path}",
                      method="DELETE" if args.command == "cancel" else "GET")
    try:
        with build_opener(ProxyHandler({})).open(request, timeout=4) as response:
            body = json.load(response) if response.status != 202 else {"status": "accepted"}
        print(json.dumps(body))
    except HTTPError as error:
        print(json.dumps({"error": f"gateway returned HTTP {error.code}"}))
        return 1
    except (TimeoutError, URLError):
        print(json.dumps({"error": "gateway unavailable"}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
