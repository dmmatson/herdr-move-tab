import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


class MoveError(Exception):
    pass


def core_call(hc, method, **params):
    request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    try:
        proc = subprocess.run(
            [hc, "connect"], input=json.dumps(request) + "\n", text=True,
            capture_output=True, timeout=5, check=True,
        )
        reply = json.loads(proc.stdout)
    except (subprocess.SubprocessError, OSError, ValueError) as error:
        raise MoveError(f"No valid reply from Herdr Core for {method}.") from error
    if not isinstance(reply, dict) or reply.get("id") != 1:
        raise MoveError(f"Unexpected Herdr Core reply for {method}.")
    if "error" in reply:
        error = reply["error"]
        if (error.get("data") or {}).get("kind") == "conflict":
            raise MoveError("The layout changed. Reopen the picker and try again.")
        raise MoveError(error.get("message") or f"Herdr Core refused {method}.")
    if not isinstance(reply.get("result"), dict):
        raise MoveError(f"Missing Herdr Core result for {method}.")
    return reply["result"]


def move(call, source, tab, destination):
    def local_id(id_):
        return isinstance(id_, str) and bool(id_) and "/" not in id_

    if not all(map(local_id, (source, tab, destination))) or source == destination:
        raise MoveError("Choose a different space on this Mac.")

    layout = call("doc.get", name="herdr-app")
    version, document = layout.get("version"), layout.get("value")
    if type(version) is not int or version < 1 or not isinstance(document, dict):
        raise MoveError("Herdr has no readable layout document.")
    spaces = document.get("spaces")
    if not isinstance(spaces, list) or any(
        not isinstance(space, dict) or not local_id(space.get("id"))
        or not isinstance(space.get("tabs"), list)
        or any(not isinstance(item, dict) or not local_id(item.get("id")) for item in space["tabs"])
        for space in spaces
    ):
        raise MoveError("This Herdr layout format is not supported. Nothing was changed.")

    by_id = {space["id"]: space for space in spaces}
    if len(by_id) != len(spaces) or source not in by_id or destination not in by_id:
        raise MoveError("The source or destination changed. Reopen the picker.")
    source_tabs = by_id[source]["tabs"]
    matches = [(space["id"], i) for space in spaces for i, item in enumerate(space["tabs"]) if item["id"] == tab]
    if len(matches) != 1 or matches[0][0] != source:
        raise MoveError("The tab is no longer in its original space. Reopen the picker.")
    if len(source_tabs) < 2:
        raise MoveError("The only tab in a space cannot be moved.")

    labels = {"herdr.space": source, "herdr.tab": tab}
    terminals = call("terminal.list", labels=labels).get("terminals")
    if not isinstance(terminals, list) or any(not isinstance(item, dict) for item in terminals):
        raise MoveError("Could not read the tab's terminal labels. Nothing was changed.")
    by_id[destination]["tabs"].append(source_tabs.pop(matches[0][1]))
    try:
        call("doc.set", name="herdr-app", version=version, value=document)
    except MoveError as error:
        raise MoveError(f"{error} Check the destination before retrying.") from error

    # The layout is the source of truth for attached panes. Labels are a
    # separate API write and must never be changed before the CAS succeeds.
    failures = 0
    for terminal in terminals:
        address = terminal.get("address")
        if not local_id(address) or terminal.get("state") != "live":
            continue
        try:
            current = call("terminal.get", terminal=address)
            if current.get("state") == "live" and all(current.get("labels", {}).get(k) == v for k, v in labels.items()):
                call("terminal.label", terminal=address, labels={"herdr.space": destination})
        except MoveError:
            failures += 1
    return {"warning": f"Could not refresh placement labels for {failures} terminal(s)." if failures else ""}


def main():
    parser = argparse.ArgumentParser(description="Move a Herdr desktop tab between local spaces.")
    for name in ("source", "tab", "destination"):
        parser.add_argument(name)
    parser.add_argument("--home", type=Path, default=Path.home())
    args = parser.parse_args()
    hc = args.home / ".local/bin/hc"
    if not os.access(hc, os.X_OK):
        hc = shutil.which("hc")
    if not hc:
        parser.exit(1, "Could not find Herdr Core (hc).\n")
    try:
        result = move(lambda method, **params: core_call(hc, method, **params), args.source, args.tab, args.destination)
    except MoveError as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
