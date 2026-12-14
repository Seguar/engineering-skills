"""lcsc_match.py - LCSC / JLC assembly part numbers for every BOM MPN, from the JLC parts database (read-only).

Usage:
    python3 lcsc_match.py --db <jlcpcb parts>.sqlite --bom <bom>.csv --out <lcsc_parts>.csv
                          [--boards N] [--mpn-col mpn] [--qty-col qty_board] [--lcsc-col dist_pn]

Any Python 3.9+ (`py -3` on Windows), standard library only.

Database: the kicad-jlcpcb-tools parts cache (SQLite, table `components` with columns LCSC, MFR_Part,
Package, Manufacturer, Library_Type, Price, Stock, Description), for example as fetched by Konnect
download_jlcpcb_database. It is opened read-only (file:...?mode=ro). Konnect's search_jlcpcb_parts reads
only its default path, so a copy elsewhere is queried here directly.

Input: a CSV with one row per MPN. --mpn-col names the MPN column, --qty-col the quantity per board
(optional), --lcsc-col an existing LCSC C-number column (optional; empty or missing is fine).

Match order:
  1. the C-number already in the BOM, if the database has it
  2. exact MFR_Part (case-insensitive), highest stock first
  3. MFR_Part with a packaging / ordering suffix dropped (#PBF, #TRPBF, -TR, /TR, reel letters), LIKE stem%
     -> flagged in the note; check it is the same part.
Output columns: mpn, qty_board, lcsc, library, stock, jlc_unit, package, match, db_mfr_part, note.
The Price column is copied as stored in the database (its format depends on the cache version).
Exit code 0; a summary and the lines that need attention go to stdout.
"""
import argparse
import csv
import re
import sqlite3
import sys

COLS = "LCSC, MFR_Part, Package, Manufacturer, Library_Type, Price, Stock, Description"
SUFFIXES = (r"#(TR)?PBF$", r"#TRMPBF$", r"[-/](TR|T|R|RL|TP|T1|E3)$", r"(TR|R|T)$", r"-?TR$")


def stems(m):
    out = []
    for pat in SUFFIXES:
        s = re.sub(pat, "", m, flags=re.I)
        if s != m and len(s) >= 5 and s not in out:
            out.append(s)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", required=True, help="kicad-jlcpcb-tools parts SQLite file")
    ap.add_argument("--bom", required=True, help="CSV, one row per MPN")
    ap.add_argument("--out", required=True, help="output CSV")
    ap.add_argument("--boards", type=int, default=1, help="number of boards, for the stock check (default 1)")
    ap.add_argument("--mpn-col", default="mpn")
    ap.add_argument("--qty-col", default="qty_board")
    ap.add_argument("--lcsc-col", default="dist_pn")
    a = ap.parse_args()

    db = sqlite3.connect("file:%s?mode=ro" % a.db.replace("\\", "/"), uri=True)

    def by_lcsc(c):
        return db.execute("select %s from components where LCSC = ?" % COLS, (c,)).fetchone()

    def by_mpn(m):
        return db.execute("select %s from components where MFR_Part = ? collate nocase order by Stock desc"
                          % COLS, (m,)).fetchall()

    def by_stem(s):
        return db.execute("select %s from components where MFR_Part like ? order by Stock desc" % COLS,
                          (s + "%",)).fetchall()

    with open(a.bom, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        sys.exit("empty BOM: %s" % a.bom)
    if a.mpn_col not in rows[0]:
        sys.exit("column %r not in %s (columns: %s)" % (a.mpn_col, a.bom, ", ".join(rows[0])))

    res = []
    for r in rows:
        mpn = (r.get(a.mpn_col) or "").strip()
        if not mpn:
            continue
        qty = (r.get(a.qty_col) or "").strip()
        hit, how = None, ""
        c = (r.get(a.lcsc_col) or "").strip()
        if re.fullmatch(r"C\d{3,9}", c):
            hit = by_lcsc(c)
            how = "BOM C-number" if hit else ""
        if not hit:
            h = by_mpn(mpn)
            if h:
                hit, how = h[0], "exact MPN"
        if not hit:
            for s in stems(mpn):
                h = by_stem(s)
                if h:
                    hit, how = h[0], "MPN stem %s*" % s
                    break
        if hit:
            lc, mp, pkg, _mfr, lib, price, stock, _desc = hit
            note = "" if str(mp).lower() == mpn.lower() else "database part %s differs from the BOM MPN" % mp
            res.append({"mpn": mpn, "qty_board": qty, "lcsc": lc, "library": lib, "stock": stock,
                        "jlc_unit": price, "package": pkg, "match": how, "db_mfr_part": mp, "note": note})
        else:
            res.append({"mpn": mpn, "qty_board": qty, "lcsc": "", "library": "", "stock": "",
                        "jlc_unit": "", "package": "", "match": "none", "db_mfr_part": "",
                        "note": "not in the JLC parts database: global sourcing or consigned"})

    if not res:
        sys.exit("no row of %s has a value in column %r" % (a.bom, a.mpn_col))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0].keys()))
        w.writeheader()
        w.writerows(res)

    lib = {}
    for x in res:
        k = x["library"] or "none"
        lib[k] = lib.get(k, 0) + 1
    print("MPNs %d: %s" % (len(res), ", ".join("%s %d" % kv for kv in sorted(lib.items()))))

    def enough(x):
        try:
            return int(x["stock"]) >= a.boards * int(float(x["qty_board"] or 0))
        except ValueError:
            return False
    short = [x for x in res if x["lcsc"] and not enough(x)]
    print("in stock for %d board(s): %d of %d found" % (a.boards, sum(1 for x in res if x["lcsc"]) - len(short),
                                                       sum(1 for x in res if x["lcsc"])))
    for x in res:
        if x["match"] == "none" or x["note"] or x in short:
            print("  %-28s qty %-5s %-10s stock %-8s %s" % (x["mpn"], x["qty_board"] or "-", x["lcsc"] or "-",
                                                          x["stock"] if x["stock"] != "" else "-", x["note"]))
    print("wrote %s" % a.out)


if __name__ == "__main__":
    main()
