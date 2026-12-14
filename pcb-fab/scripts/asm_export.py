"""asm_export.py - assembler BOM and CPL (JLCPCB columns) from a KiCad netlist and position file,
with one place that decides fitted / not fitted, and self-checks.

Usage:
    kicad-cli sch export netlist --format kicadxml -o netlist.xml <root>.kicad_sch
    kicad-cli pcb export pos --format csv --units mm --side both -o pos.csv <board>.kicad_pcb
    python3 asm_export.py --netlist netlist.xml --pos pos.csv --out <dir>
        [--mpn-fields MPN,"Manufacturer Part Number"] [--manf-fields Manufacturer,MANUFACTURER]
        [--lcsc-fields LCSC,"LCSC Part #",JLC] [--lcsc <table>.csv] [--rot <corrections>.csv]
        [--feature-prefix Jumper:,TestPoint:] [--allow-missing-lcsc]

Do NOT pass --exclude-dnp to the position export: this script needs every footprint to check
the markings. Use the same origin flag as the Gerbers (--use-drill-file-origin or none).

Not fitted (left out of BOM and CPL, listed in not_fitted.csv with the reason):
  - native DNP: <property name="dnp"/> in the netlist (exact lowercase name)
  - native Exclude from BOM: <property name="exclude_from_bom"/>
  - a text field named DNP / Dnp / DNF (any case except the native 'dnp' property) with a value:
    accepted, but reported as a warning, because KiCad's own exports do not see it
  - footprints whose library id starts with a --feature-prefix (solder jumpers, test pads, ...)
  - board-only footprints: in the position file but not in the netlist (mounting holes, logos)
Error: a part whose value says DNP / DNF / NOFIT / "not fitted" without any of the markings above.

Inputs:
  --lcsc   CSV with columns mpn,lcsc (for example the output of lcsc_match.py); used when the symbol
           carries no LCSC field.
  --rot    CSV with columns pattern,delta[,side]: a regex matched against the footprint name
           (Package column of the position file); the first match adds delta degrees. side top /
           bottom / both (default both). These are corrections to verify in the assembler's
           placement preview, not facts.

Outputs in --out:
  bom_jlc.csv    Comment, Designator, Footprint, LCSC Part #   (one row per part type)
  cpl_jlc.csv    Designator, Mid X, Mid Y, Layer, Rotation      (Layer Top / Bottom)
  bom_lines.csv  qty, refs, value, footprint, mpn, manufacturer, lcsc (purchase view)
  not_fitted.csv ref, value, footprint, mpn, reason, footprint_on_board
  check.json     inputs with sha256, counts, checks, warnings, scope line
Exit 1 when a check fails.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import OrderedDict, defaultdict

DNP_TEXT_RE = re.compile(r"^\s*(dnp|dnf|nofit|no fit|not fitted|do not (populate|fit|place))\b", re.I)
DNP_FIELD_NAMES = {"dnp", "dnf"}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ref_key(r):
    m = re.match(r"([A-Za-z_#]*)(\d*)(.*)", r)
    return (m.group(1), int(m.group(2)) if m.group(2) else -1, m.group(3))


def split_list(s):
    return [x.strip() for x in s.split(",") if x.strip()] if s else []


def first_field(props, names):
    low = {k.lower(): v for k, v in props.items()}
    for n in names:
        v = props.get(n)
        if v is None:
            v = low.get(n.lower())
        if v and v.strip() and v.strip() not in ("~", "-"):
            return v.strip()
    return ""


def read_netlist(path):
    parts = OrderedDict()
    root = ET.parse(path).getroot()
    for c in root.iter("comp"):
        ref = c.get("ref")
        props = {}
        native = set()
        for fl in c.findall("fields/field"):
            props[fl.get("name")] = (fl.text or "")
        for p in c.findall("property"):
            name, val = p.get("name"), p.get("value")
            if val is None:
                native.add(name)            # flag properties carry no value: dnp, exclude_from_bom, ...
            else:
                props.setdefault(name, val)
        parts[ref] = {"ref": ref, "value": c.findtext("value", "") or "", "footprint": c.findtext("footprint", "") or "",
                      "props": props, "flags": native}
    return parts


def read_pos(path):
    rows = OrderedDict()
    dups = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        need = {"Ref", "PosX", "PosY", "Rot", "Side"}
        if not need <= set(rd.fieldnames or []):
            sys.exit("%s is not a kicad-cli CSV position file (need %s; pass --format csv --units mm)"
                     % (path, ", ".join(sorted(need))))
        for r in rd:
            if r["Ref"] in rows:
                dups.append(r["Ref"])
            rows[r["Ref"]] = r
    return rows, dups


def read_rot(path):
    out = []
    if not path:
        return out
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            out.append((re.compile(r["pattern"]), float(r["delta"]), (r.get("side") or "both").strip().lower()))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--netlist", required=True)
    ap.add_argument("--pos", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mpn-fields", default="MPN,Manufacturer Part Number,Part number,MFR_PN")
    ap.add_argument("--manf-fields", default="Manufacturer,MANUFACTURER,Manf,MFR")
    ap.add_argument("--lcsc-fields", default="LCSC,LCSC Part #,LCSC Part,JLC,JLCPCB")
    ap.add_argument("--lcsc", default="", help="CSV mpn,lcsc used when the symbol has no LCSC field")
    ap.add_argument("--rot", default="", help="CSV pattern,delta[,side] rotation corrections")
    ap.add_argument("--feature-prefix", default="", help="comma list of footprint library-id prefixes to leave out")
    ap.add_argument("--allow-missing-lcsc", action="store_true", help="a fitted line without LCSC number is a warning, not a failure")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    parts = read_netlist(a.netlist)
    placed, dup_refs = read_pos(a.pos)
    rots = read_rot(a.rot)
    features = tuple(split_list(a.feature_prefix))
    mpn_f, manf_f, lcsc_f = split_list(a.mpn_fields), split_list(a.manf_fields), split_list(a.lcsc_fields)
    lcsc_table = {}
    if a.lcsc:
        with open(a.lcsc, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("mpn") and r.get("lcsc"):
                    lcsc_table[r["mpn"].strip().lower()] = r["lcsc"].strip()

    fitted, not_fitted, warnings, errors = OrderedDict(), OrderedDict(), [], []
    for ref, p in parts.items():
        p["mpn"] = first_field(p["props"], mpn_f)
        p["manf"] = first_field(p["props"], manf_f)
        p["lcsc"] = first_field(p["props"], lcsc_f) or lcsc_table.get(p["mpn"].lower(), "")
        text_dnp = [k for k, v in p["props"].items() if k.lower() in DNP_FIELD_NAMES and k != "dnp" and v.strip()]
        reason = ""
        if "dnp" in p["flags"]:
            reason = "DNP (native)"
        elif "exclude_from_bom" in p["flags"]:
            reason = "Exclude from BOM (native)"
        elif text_dnp:
            reason = "DNP by text field %s" % text_dnp[0]
            warnings.append("%s is DNP only by the text field %r; KiCad's exports and KiCost do not see it" % (ref, text_dnp[0]))
        elif features and p["footprint"].startswith(features):
            reason = "feature footprint (%s)" % p["footprint"].split(":")[0]
        if reason:
            not_fitted[ref] = reason
            continue
        if DNP_TEXT_RE.search(p["value"]):
            errors.append("%s value %r says not fitted but carries no DNP marking" % (ref, p["value"]))
        fitted[ref] = p
    board_only = [r for r in placed if r not in parts]

    # BOM grouped by (value, footprint, mpn, lcsc)
    groups = defaultdict(list)
    for ref, p in fitted.items():
        if ref in placed:
            groups[(p["value"], p["footprint"], p["mpn"], p["manf"], p["lcsc"])].append(ref)
    lines = sorted(groups.items(), key=lambda kv: ref_key(sorted(kv[1], key=ref_key)[0]))
    with open(os.path.join(a.out, "bom_jlc.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (val, fp, mpn, manf, lcsc), refs in lines:
            w.writerow([val, ",".join(sorted(refs, key=ref_key)), fp.split(":")[-1], lcsc])
    with open(os.path.join(a.out, "bom_lines.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["qty", "refs", "value", "footprint", "mpn", "manufacturer", "lcsc"])
        for (val, fp, mpn, manf, lcsc), refs in lines:
            w.writerow([len(refs), ",".join(sorted(refs, key=ref_key)), val, fp, mpn, manf, lcsc])
    missing_lcsc = [",".join(refs) for (v, fp, mpn, manf, lcsc), refs in lines if not lcsc]
    missing_mpn = [",".join(refs) for (v, fp, mpn, manf, lcsc), refs in lines if not mpn]

    # CPL
    cpl_refs, rotated = [], 0
    with open(os.path.join(a.out, "cpl_jlc.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for ref in sorted(placed, key=ref_key):
            if ref not in fitted:
                continue
            r = placed[ref]
            side = r["Side"].strip().lower()
            rot = float(r["Rot"])
            for pat, delta, rside in rots:
                if pat.search(r.get("Package", "")) and rside in ("both", side):
                    rot += delta
                    rotated += 1
                    break
            rot %= 360.0
            w.writerow([ref, "%.4f" % float(r["PosX"]), "%.4f" % float(r["PosY"]),
                        "Top" if side == "top" else "Bottom", "%g" % round(rot, 3)])
            cpl_refs.append(ref)

    with open(os.path.join(a.out, "not_fitted.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ref", "value", "footprint", "mpn", "reason", "footprint_on_board"])
        for ref, why in sorted(not_fitted.items(), key=lambda kv: ref_key(kv[0])):
            p = parts[ref]
            w.writerow([ref, p["value"], p["footprint"], p.get("mpn", ""), why, ref in placed])
        for ref in sorted(board_only, key=ref_key):
            r = placed[ref]
            w.writerow([ref, r.get("Val", ""), r.get("Package", ""), "", "board only (no symbol)", True])

    bom_refs = {r for refs in groups.values() for r in refs}
    checks = OrderedDict([
        ("no_not_fitted_ref_in_bom", not (bom_refs & set(not_fitted))),
        ("no_not_fitted_ref_in_cpl", not (set(cpl_refs) & set(not_fitted))),
        ("bom_refs_equal_cpl_refs", bom_refs == set(cpl_refs)),
        ("every_fitted_part_has_a_board_footprint", not (set(fitted) - set(placed))),
        ("no_duplicate_refs_in_position_file", not dup_refs),
        ("no_value_says_not_fitted_without_marking", not errors),
        ("every_fitted_line_has_an_lcsc_number", a.allow_missing_lcsc or not missing_lcsc),
    ])
    if missing_lcsc and a.allow_missing_lcsc:
        warnings.append("%d fitted lines without an LCSC number (allowed by --allow-missing-lcsc)" % len(missing_lcsc))
    if missing_mpn:
        warnings.append("%d fitted lines without an MPN: %s" % (len(missing_mpn), "; ".join(missing_mpn[:10])))
    report = OrderedDict([
        ("scope", "Engineering export for an assembler order. Check every rotation group in the assembler's "
                  "placement preview. Not a release until the user orders."),
        ("inputs", {k: {"path": os.path.abspath(v), "sha256": sha256(v)} for k, v in
                    (("netlist", a.netlist), ("pos", a.pos)) + ((("rot", a.rot),) if a.rot else ())
                    + ((("lcsc", a.lcsc),) if a.lcsc else ())}),
        ("counts", OrderedDict([
            ("symbols", len(parts)), ("fitted", len(fitted)), ("not_fitted", len(not_fitted)),
            ("board_only_footprints", len(board_only)), ("bom_lines", len(lines)), ("cpl_rows", len(cpl_refs)),
            ("cpl_rows_rotation_corrected", rotated),
            ("cpl_rows_bottom", sum(1 for r in cpl_refs if placed[r]["Side"].strip().lower() != "top")),
        ])),
        ("checks", checks),
        ("fitted_parts_without_footprint", sorted(set(fitted) - set(placed), key=ref_key)),
        ("lines_without_lcsc", missing_lcsc),
        ("errors", errors + (["duplicate refs in position file: %s" % ", ".join(dup_refs)] if dup_refs else [])),
        ("warnings", warnings),
    ])
    with open(os.path.join(a.out, "check.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)

    c = report["counts"]
    print("symbols %d, fitted %d, not fitted %d, board-only %d; BOM lines %d, CPL rows %d (bottom %d, rotation-corrected %d)"
          % (c["symbols"], c["fitted"], c["not_fitted"], c["board_only_footprints"], c["bom_lines"], c["cpl_rows"],
             c["cpl_rows_bottom"], c["cpl_rows_rotation_corrected"]))
    for k, v in checks.items():
        print("  %-45s %s" % (k, "OK" if v else "FAIL"))
    for e in report["errors"]:
        print("  error: " + e)
    for wn in warnings[:20]:
        print("  warning: " + wn)
    if len(warnings) > 20:
        print("  ... %d more warnings in check.json" % (len(warnings) - 20))
    print("wrote %s" % os.path.abspath(a.out))
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
