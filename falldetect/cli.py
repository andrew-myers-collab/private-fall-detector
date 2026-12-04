"""Command line: analyze, generate, evaluate, demo. PRV004: it writes files only to -o (or the generate DIR)."""
import argparse
import csv
import json
import os
import sys

from falldetect.expected import EXPECTED
from falldetect.rules import CalibrationError, Detector
from falldetect.state import Alert
from falldetect import synth

COLS = ["t_s", "ax", "ay", "az"]
RANK = {"none": 0, "fall": 1, "cancelled": 2, "alarm": 3}


class CsvError(ValueError):
    pass


def read_csv(path):
    """Return rows [t, ax, ay, az, button]. Raise CsvError on a bad file."""
    try:
        with open(path, newline="") as f:
            reader = csv.reader(f)
            header = [h.strip() for h in next(reader, [])]
            if header not in (COLS, COLS + ["button"]):
                raise CsvError("%s: header must be t_s,ax,ay,az[,button]" % path)
            rows = []
            for n, rec in enumerate(reader, 2):
                if not rec:
                    continue
                if len(rec) != len(header):
                    raise CsvError("%s:%d: expected %d columns" % (path, n, len(header)))
                try:
                    vals = [float(x) for x in rec]
                except ValueError:
                    raise CsvError("%s:%d: not a number" % (path, n)) from None
                if len(vals) == 4:
                    vals.append(0.0)
                if rows and abs(vals[0] - rows[-1][0] - 0.02) > 0.001 + 1e-9:
                    raise CsvError("%s:%d: time step must be 0.02 s +/- 0.001 (50 Hz)" % (path, n))
                rows.append(vals)
    except OSError as e:
        raise CsvError("%s: %s" % (path, e.strerror)) from None
    if not rows:
        raise CsvError("%s: no data rows" % path)
    return rows


def analyze_rows(rows):
    """Run the detector and the alert state machine over the rows."""
    det, alert = Detector(), Alert()
    events, notes, outcome, current = [], [], "none", None
    for t, ax, ay, az, button in rows:
        for ev in det.update(t, ax, ay, az):
            events.append(ev)
            notes.append("")
            outcome = max(outcome, "fall", key=RANK.get)
            if alert.trigger(t):
                current = len(events) - 1
        change = alert.step(t, button >= 0.5)
        if change == "CAN001":
            notes[current] = " -> CANCELLED at %.2f s" % t
            outcome = max(outcome, "cancelled", key=RANK.get)
        elif change == "ALM001":
            notes[current] = " -> ALARM at %.2f s" % t
            outcome = "alarm"
    if not det.calibrated:
        raise CsvError("file shorter than the calibration time")
    return {"events": events, "notes": notes, "outcome": outcome}


def text_lines(name, res):
    if not res["events"]:
        return ["%s: no fall" % name]
    lines = []
    for ev, note in zip(res["events"], res["notes"]):
        kind = "FALL" if ev["id"] == "FALL" else "LONG LIE"
        lines.append("%s: %s at %.2f s (impact %.1f g, angle %.0f deg, still)%s"
                     % (name, kind, ev["t_s"], ev["peak_g"], ev["angle_deg"], note))
    return lines


def confusion(outcomes):
    """outcomes: {file name: outcome}. Uses EXPECTED for the truth; unknown names are skipped."""
    c = {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
    for name, out in outcomes.items():
        truth = EXPECTED.get(os.path.basename(name))
        if truth is None or out not in RANK:
            continue
        pos = out != "none"
        c[("t" if pos == truth[1] else "f") + ("p" if pos else "n")] += 1
    return c


def cmd_analyze(args):
    files, outcomes, lines = [], {}, []
    for path in args.csv:
        try:
            res = analyze_rows(read_csv(path))
        except CalibrationError as e:
            print("error: %s: %s" % (path, e), file=sys.stderr)
            return 2
        except CsvError as e:
            print("error: %s" % e, file=sys.stderr)
            return 2
        files.append({"file": path, "events": res["events"], "outcome": res["outcome"]})
        outcomes[path] = res["outcome"]
        lines += text_lines(path, res)
    if args.format == "json":
        text = json.dumps({"files": files, "confusion": confusion(outcomes)}, indent=1)
    else:
        text = "\n".join(lines)
    if args.o:
        with open(args.o, "w", newline="\n") as f:
            f.write(text + "\n")
    else:
        print(text)
    return 1 if any(f["events"] for f in files) else 0


def cmd_evaluate(directory):
    if not os.path.isdir(directory):
        print("error: no directory %s" % directory, file=sys.stderr)
        return 1
    names = sorted(n for n in os.listdir(directory) if n.endswith(".csv"))
    outcomes, ok = {}, 0
    for name in names:
        try:
            out = analyze_rows(read_csv(os.path.join(directory, name)))["outcome"]
        except (CsvError, CalibrationError):
            out = "error"
        exp = EXPECTED.get(name, ("?",))[0]
        ok += out == exp
        outcomes[name] = out
        print("%s  %s  expected %s  %s" % (name, out, exp, "OK" if out == exp else "MISMATCH"))
    c = confusion(outcomes)
    print("confusion: tp %d  fp %d  tn %d  fn %d" % (c["tp"], c["fp"], c["tn"], c["fn"]))
    bad = len(names) - ok
    print("%d file(s): %d OK%s" % (len(names), ok, ", %d mismatch" % bad if bad else ""))
    print("Synthetic data only; not real-world accuracy.")
    return 0 if names and not bad else 1


def main(argv=None):
    p = argparse.ArgumentParser(prog="falldetect", description="Local-only fall detector. Not a medical device.")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="run the rules on each CSV")
    a.add_argument("csv", nargs="+")
    a.add_argument("--format", choices=["text", "json"], default="text")
    a.add_argument("-o", metavar="OUT", help="write the report to OUT instead of stdout")
    g = sub.add_parser("generate", help="write the synthetic set")
    g.add_argument("dir")
    g.add_argument("--seed", type=int, default=5)
    e = sub.add_parser("evaluate", help="analyze DIR and print the confusion table")
    e.add_argument("dir")
    sub.add_parser("demo", help="generate demo-out, then evaluate it")
    args = p.parse_args(argv)
    if args.cmd == "analyze":
        return cmd_analyze(args)
    if args.cmd == "generate":
        names = synth.generate(args.dir, args.seed)
        print("wrote %d file(s) to %s" % (len(names), args.dir))
        return 0
    if args.cmd == "evaluate":
        return cmd_evaluate(args.dir)
    synth.generate("demo-out")
    return cmd_evaluate("demo-out")
