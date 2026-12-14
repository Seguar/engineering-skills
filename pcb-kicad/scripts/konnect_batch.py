"""konnect_batch.py - run one Konnect live batch through a fresh Konnect MCP stdio server and
stop at the first call that does not prove a live, complete result.

Usage (any Python 3.9+, stdlib only; it does not import pcbnew; `py -3` on Windows):

    python3 konnect_batch.py NNN_<what>.json [--board <abs path to .kicad_pcb>] [--full] [--max N]
    python3 konnect_batch.py --toolsets                 # print list_toolboxes
    python3 konnect_batch.py --schemas ts1 ts2 > s.json # input schemas after loading toolsets

Batch file:   {"load": ["pcb_board", ...], "calls": [{"name": "...", "arguments": {...}}, ...]}
Results:      NNN_<what>.out.jsonl next to the batch, one line {"i", "name", "ok", "result"} per call
              (a rerun writes NNN_<what>.out.2.jsonl, ... and never overwrites an earlier record).
Expect file:  NNN_<what>.expect.json (optional), a list of
              {"i": <call index> | "name": <tool, last call of that name>, "path": "a.b.0.c",
               "value": <expected>, "tol": <optional numeric tolerance>}
              checked only after a run without a stop.
--board:      prepend the preflight check_kicad_ui / open_project / get_board_info /
              get_netclasses(board_source="live") so no write can reach the wrong board or the file.

Verdicts that STOP the batch (later calls are not sent):
  FAIL      isError
  PART      non-empty "errors" / "unresolved" list, outcome.status not complete,
            outcome.failed > 0, success false   (run_erc's integer "errors" is a design count, not a failure)
  FILE      source "file" or any fallback_reason: Konnect used the saved file, not the live board
  GATE      check_kicad_ui.ipc_responsive not true; open_project without requested_open or with any
            other board open; get_board_info.source not "ipc"
  CONFLICT  update_pcb_from_schematic with status "conflict", planned / applied conflicts or diagnostics
Reported, not stopping: WARN (non-empty "warnings" list), CHECK (get_board_stackup findings).

Exit 0 only when every call ran clean and the expect check (if any) has no mismatch.
Konnect executable: env KONNECT_EXE, else the KiCad 10 plugin folder under the Windows Documents
folder (also when OneDrive redirects it), else `konnect` on PATH.
Status: syntax-checked; not run end to end from the skill's own folder (no live KiCad was available).
"""
import json
import os
import queue
import shutil
import subprocess
import sys
import threading

PLUGIN_BIN = ("KiCad", "10.0", "3rdparty", "plugins", "com_github_mixelpixx_konnect", "bin")


def find_konnect():
    """KONNECT_EXE, else the KiCad plugin folder under Documents, else konnect on PATH."""
    if os.environ.get("KONNECT_EXE"):
        return os.environ["KONNECT_EXE"]
    home = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    for docs in (os.path.join(home, "Documents"), os.path.join(home, "OneDrive", "Documents")):
        for exe in ("konnect.exe", "konnect"):
            cand = os.path.join(docs, *PLUGIN_BIN, exe)
            if os.path.isfile(cand):
                return cand
    return shutil.which("konnect") or os.path.join(home, "Documents", *PLUGIN_BIN, "konnect.exe")


KONNECT = find_konnect()
STOP = ("FAIL", "PART", "FILE", "GATE", "CONFLICT")
PREFLIGHT_TOOLSETS = ["pcb_board", "pcb_routing", "verification"]


class Konnect:
    """Minimal MCP stdio client: one server process per instance."""

    def __init__(self, cwd=None):
        if not os.path.isfile(KONNECT):
            raise SystemExit("Konnect executable not found: %s (set KONNECT_EXE)" % KONNECT)
        self.p = subprocess.Popen([KONNECT], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, cwd=cwd)
        self.q = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        self.n = 0
        self.req("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "konnect-batch", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _read(self):
        for line in self.p.stdout:
            line = line.strip()
            if line:
                try:
                    self.q.put(json.loads(line))
                except ValueError:
                    pass

    def _send(self, msg):
        self.p.stdin.write((json.dumps(msg) + "\n").encode())
        self.p.stdin.flush()

    def req(self, method, params, timeout=600):
        self.n += 1
        rid = self.n
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        while True:
            m = self.q.get(timeout=timeout)
            if m.get("id") == rid:
                if "error" in m:
                    raise RuntimeError(json.dumps(m["error"]))
                return m["result"]

    def call(self, name, arguments=None):
        r = self.req("tools/call", {"name": name, "arguments": arguments or {}})
        body = "\n".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
        try:
            body = json.loads(body)
        except ValueError:
            pass
        return (not r.get("isError", False)), body

    def load(self, toolsets):
        toolsets = list(dict.fromkeys(toolsets))
        if not toolsets:
            return True, None
        return self.call("load_toolset", {"name": toolsets if len(toolsets) > 1 else toolsets[0]})

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        except Exception:  # noqa: BLE001
            self.p.kill()


def flags(name, ok, r):
    """FAIL / PART / WARN / ok from the shape of one result."""
    if not ok:
        return "FAIL"
    if not isinstance(r, dict):
        return "ok"
    for key in ("errors", "unresolved"):
        if isinstance(r.get(key), list) and r[key]:
            return "PART %s: %d" % (key, len(r[key]))
    outcome = r.get("outcome")
    if isinstance(outcome, dict):
        st = outcome.get("status")
        if st not in (None, "complete"):
            return "PART outcome.status=%r" % st
        if isinstance(outcome.get("failed"), (int, float)) and outcome["failed"] > 0:
            return "PART outcome.failed=%s" % outcome["failed"]
    if r.get("success") is False:
        return "PART success=false"
    if isinstance(r.get("warnings"), list) and r["warnings"]:
        return "WARN warnings: %d" % len(r["warnings"])
    return "ok"


def gate(name, args, r):
    """Checks a successful call must also pass to prove the live board."""
    if not isinstance(r, dict):
        return None
    if name == "check_kicad_ui" and r.get("ipc_responsive") is not True:
        return "GATE ipc_responsive=%r" % r.get("ipc_responsive")
    if name == "open_project" and args.get("path"):
        if r.get("requested_open") is not True:
            return "GATE requested_open=%r" % r.get("requested_open")
        ob = r.get("open_boards")
        want = os.path.normcase(os.path.abspath(args["path"]))
        if not isinstance(ob, list) or [os.path.normcase(os.path.abspath(str(b))) for b in ob] != [want]:
            return "GATE open_boards=%s: exactly %s must be open" % (json.dumps(ob)[:300], args["path"])
    if name == "get_board_info" and r.get("source") != "ipc":
        return "GATE get_board_info source=%r" % r.get("source")
    if r.get("source") == "file" or r.get("fallback_reason"):
        return "FILE source=%r fallback_reason=%s" % (r.get("source"), json.dumps(r.get("fallback_reason"))[:200])
    if name == "update_pcb_from_schematic":
        conf = (r.get("coverage") or {}).get("conflicts") or {}
        n_conf = sum(v for v in (conf.get("planned"), conf.get("applied")) if isinstance(v, (int, float)))
        if r.get("status") == "conflict" or n_conf or r.get("diagnostics"):
            return "CONFLICT status=%r conflicts=%s diagnostics=%d" % (
                r.get("status"), json.dumps(conf), len(r.get("diagnostics") or []))
    if name == "get_board_stackup" and r.get("findings"):
        return "CHECK stackup findings: %d" % len(r["findings"])
    return None


def revisions(r, path=""):
    out = []
    if isinstance(r, dict):
        for k, v in r.items():
            if "revision" in k.lower() and isinstance(v, (str, int)):
                out.append((path + k, v))
            out += revisions(v, path + k + ".")
    elif isinstance(r, list):
        for i, v in enumerate(r):
            out += revisions(v, "%s%d." % (path, i))
    return out


def dig(obj, path):
    for part in [p for p in str(path).split(".") if p != ""]:
        if isinstance(obj, list):
            obj = obj[int(part)]
        elif isinstance(obj, dict):
            obj = obj[part]
        else:
            raise KeyError(part)
    return obj


def check_expect(exp_path, results):
    bad, n_ok = [], 0
    for e in json.load(open(exp_path, encoding="utf-8")):
        try:
            if "i" in e:
                res = results[int(e["i"])]["result"]
            else:
                res = [x for x in results if x["name"] == e["name"]][-1]["result"]
            got = dig(res, e.get("path", ""))
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            bad.append("UNAVAILABLE %s (%s)" % (json.dumps(e), exc))
            continue
        want, tol = e.get("value"), e.get("tol")
        if tol is not None and isinstance(got, (int, float)) and isinstance(want, (int, float)):
            good = abs(got - want) <= tol
        else:
            good = got == want
        if good:
            n_ok += 1
        else:
            bad.append("MISMATCH %s: got %s" % (json.dumps(e), json.dumps(got)[:200]))
    return n_ok, bad


def preflight(board):
    return [
        {"name": "check_kicad_ui", "arguments": {"timeout_seconds": 10}},
        {"name": "open_project", "arguments": {"path": board}},
        {"name": "get_board_info", "arguments": {"board": board}},
        {"name": "get_netclasses", "arguments": {"board": board, "board_source": "live"}},
    ]


def run_batch(argv):
    batch = os.path.abspath(argv[0])
    full = "--full" in argv
    mx = int(argv[argv.index("--max") + 1]) if "--max" in argv else 300
    board = os.path.abspath(argv[argv.index("--board") + 1]) if "--board" in argv else None
    spec = json.load(open(batch, encoding="utf-8"))
    calls = list(spec.get("calls", []))
    load = list(spec.get("load", []))
    if board:
        calls = preflight(board) + calls
        load = load + PREFLIGHT_TOOLSETS
    out = os.path.splitext(batch)[0] + ".out.jsonl"
    n_run = 1
    while os.path.exists(out):  # keep the record of an earlier run of the same batch
        n_run += 1
        out = os.path.splitext(batch)[0] + ".out.%d.jsonl" % n_run
    results, stopped, n_check = [], None, 0
    k = Konnect(cwd=os.path.dirname(board) if board else None)
    try:
        ok, r = k.load(load)
        if not ok:
            print("load_toolset failed: %s" % json.dumps(r)[:500])
            return 1
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            for i, c in enumerate(calls):
                args = c.get("arguments", {})
                ok, r = k.call(c["name"], args)
                rec = {"i": i, "name": c["name"], "ok": ok, "result": r}
                results.append(rec)
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                verdict = (gate(c["name"], args, r) if ok else None) or flags(c["name"], ok, r)
                if verdict.startswith("CHECK"):
                    n_check += 1
                print("%3d %-30s %s" % (i, c["name"], verdict))
                body = json.dumps(r, ensure_ascii=False)
                if full or verdict != "ok":
                    print("    " + (body if full else body[:mx]))
                if c["name"] == "update_pcb_from_schematic" and isinstance(r, dict):
                    print("    status %s coverage %s" % (r.get("status"), json.dumps(r.get("coverage"))[:600]))
                    for kp, v in revisions(r):
                        print("    plan revision %s = %s" % (kp, v))
                if verdict.startswith(STOP):
                    stopped = (i, verdict)
                    break
    finally:
        k.close()
    print("calls %d, results %d, saved %s" % (len(calls), len(results), out))
    if stopped:
        print("STOPPED at call %d (%s): calls %d..%d were NOT sent. A write may have applied before "
              "the error: inspect the board before any retry." % (
                  stopped[0], stopped[1], stopped[0] + 1, len(calls) - 1))
        return 1
    rc = 1 if n_check else 0
    exp = os.path.splitext(batch)[0] + ".expect.json"
    if os.path.exists(exp):
        if board:  # expect indices refer to the batch's own calls
            results = [dict(x, i=x["i"] - 4) for x in results[4:]]
        n_ok, bad = check_expect(exp, results)
        print("expect check vs %s: %d ok, %d bad" % (os.path.basename(exp), n_ok, len(bad)))
        for b in bad:
            print("  " + b)
        if bad:
            rc = 1
    return rc


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    if argv[0] == "--toolsets":
        k = Konnect()
        try:
            print(json.dumps(k.call("list_toolboxes")[1], ensure_ascii=False, indent=1))
        finally:
            k.close()
        return 0
    if argv[0] == "--schemas":
        k = Konnect()
        try:
            k.load(argv[1:])
            tools = k.req("tools/list", {})["tools"]
            print(json.dumps([{"name": t["name"], "inputSchema": t.get("inputSchema", {})} for t in tools],
                             ensure_ascii=False, indent=1))
        finally:
            k.close()
        return 0
    if argv[0].startswith("-") or not os.path.isfile(argv[0]):
        print("the batch file comes first: konnect_batch.py NNN_<what>.json [--board ...]")
        return 2
    return run_batch(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
