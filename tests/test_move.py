import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock


HELPER = Path(__file__).resolve().parents[1] / "herdr-tab-move/move.py"
spec = importlib.util.spec_from_file_location("move_tab", HELPER)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def layout(*addresses):
    tab = {
        "id": "moving", "name": "Keep me", "other_field": {"newer": True},
        "root": {"id": "moving", "type": "row", "children": [
            {"id": f"pane{i}", "type": "block", "terminal": address}
            for i, address in enumerate(addresses)
        ]},
    }
    return {"spaces": [
        {"id": "from", "tabs": [tab, {"id": "stays"}]},
        {"id": "to", "tabs": [{"id": "existing"}]},
    ], "future_app_data": 3}


class MoveTest(unittest.TestCase):
    def test_last_tab_is_not_moved(self):
        document = layout()
        document["spaces"][0]["tabs"].pop()
        call = Mock(return_value={"value": document, "version": 1})
        with self.assertRaisesRegex(mod.MoveError, "only tab"):
            mod.move(call, "from", "moving", "to")
        call.assert_called_once_with("doc.get", name="herdr-app")

    def test_conflict_does_not_touch_labels(self):
        call = Mock(side_effect=[
            {"value": layout("t1"), "version": 1},
            {"terminals": [{"address": "t1", "state": "live"}]},
            mod.MoveError("The layout changed."),
        ])
        with self.assertRaisesRegex(mod.MoveError, "layout changed"):
            mod.move(call, "from", "moving", "to")
        self.assertEqual([entry.args[0] for entry in call.call_args_list],
                         ["doc.get", "terminal.list", "doc.set"])


class CoreTest(unittest.TestCase):
    @unittest.skipUnless(os.getenv("HERDR_TEST_HC"), "set HERDR_TEST_HC to run the isolated core smoke test")
    def test_move_keeps_two_live_terminals_and_their_layout(self):
        hc = Path(os.environ["HERDR_TEST_HC"]).expanduser().resolve(strict=True)
        with tempfile.TemporaryDirectory(prefix="htm-", dir="/var/tmp") as tmp:
            root = Path(tmp)
            bin_dir = root / ".local/bin"
            bin_dir.mkdir(parents=True)
            (bin_dir / "hc").symlink_to(hc)
            settings = {
                "HC_SESSION": f"test-{root.name}",
                "HC_SOCKET": str(root / "hc.sock"),
                "XDG_STATE_HOME": str(root / "state"),
                "XDG_CONFIG_HOME": str(root / "config"),
            }
            env = dict(os.environ, **settings)

            def cli(*args, input=None):
                proc = subprocess.run([hc, *args], env=env, input=input, capture_output=True,
                                      text=True, timeout=10, check=True)
                return json.loads(proc.stdout)

            def rpc(method, **params):
                reply = cli("connect", input=json.dumps({
                    "jsonrpc": "2.0", "id": 1, "method": method, "params": params,
                }) + "\n")
                return reply["result"]

            def start():
                return cli("run", "--json", "--bg", "--no-parent", "--label", "herdr.space=from",
                           "--label", "herdr.tab=moving", "--", "/bin/sleep", "120")["address"]

            cli("server", "start", "--json")
            addresses = []
            try:
                addresses.append(start())
                addresses.append(start())
                document = layout(*addresses)
                saved = rpc("doc.set", name="herdr-app", value=document, version=0)
                expected = copy.deepcopy(document)
                expected["spaces"][1]["tabs"].append(expected["spaces"][0]["tabs"].pop(0))
                before = {a: rpc("terminal.get", terminal=a) for a in addresses}
                proc = subprocess.run([sys.executable, HELPER, "from", "moving", "to", "--home", root],
                                      env=env, capture_output=True, text=True, timeout=15)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(json.loads(proc.stdout), {"warning": ""})
                after = rpc("doc.get", name="herdr-app")
                self.assertEqual(after, {"version": saved["version"] + 1, "value": expected})
                for address, previous in before.items():
                    current = rpc("terminal.get", terminal=address)
                    self.assertEqual(current["state"], "live")
                    self.assertEqual(current["pid"], previous["pid"])
                    self.assertEqual(current["labels"]["herdr.space"], "to")
                    self.assertEqual(current["labels"]["herdr.tab"], "moving")
            finally:
                for address in addresses:
                    subprocess.run([hc, "kill", address], env=env, capture_output=True, timeout=10)
                cli("server", "stop", "--json")


if __name__ == "__main__":
    unittest.main()
