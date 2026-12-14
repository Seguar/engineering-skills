# BOM prices without distributor API keys

Read this when the BOM needs prices and nobody has Digi-Key / Mouser / Element14 / TME /
Nexar keys, or when a CAD hub view should show prices.

Never create a distributor account or type a key yourself. KiCost has no `--price` flag:
its distributor pricing (the default, unless `--no_price`) goes through APIs that need the
user's own keys in its config file (`-c`, typically `~/.config/kicost/config.yaml`, on
Windows `%USERPROFILE%\.config\kicost\config.yaml`); without them it prices nothing.
Asking for keys is asking for something behind the user's sign-in: ask, do not assume.

## Pipeline

1. **Export the purchase BOM from the copy.**
   `kicad-cli sch export python-bom -o <bom>.xml "$SCH"` gives KiCad's legacy XML BOM
   (Exclude-from-BOM parts already left out, native DNP kept as `<property name="dnp"/>`).
   Group by MPN; quantity per board and for the order (`qty_board`, `qty_n`).
2. **Look prices up on public pages, one JSON per part group** (for example
   `<project>/out/bom/pricing/batch_<group>.json`, groups listed in a `batches.json` with
   mpn, manufacturer, qty_board, qty_n). Per MPN record:
   - `unit_usd` at the break you would buy for n boards, and `order_qty`;
   - `breaks` as `[[qty, usd], ...]`;
   - `distributor`, `dist_pn`, `url`, `stock`, `date`;
   - `basis`: live (read today), project (earlier price), estimate;
   - `notes`.

   Append each MPN as soon as it is priced, so a restart skips what is done. Do it in
   one agent: a fan-out of parallel lookup agents burned about 1 M tokens in 9 minutes
   and stopped on the usage limit.

   Sources that answered without a login (seen 2026-11): the manufacturer's own store,
   then LCSC (`lcsc.com/product-detail/C<nr>.html`), then Digi-Key search pages
   (`digikey.com/en/products/result?keywords=<MPN>`). Findchips and Octopart returned 403
   to fetches.
3. **Choose the packaging per line.** For each packaging the order quantity is
   max(need, MOQ, first tier); the unit price is the tier price at that quantity; take the
   packaging with the smallest extended cost. Skip Digi-Reel-style custom reels, whose
   reeling fee is not in the tier price. Compare stock with need x boards; below that,
   mark "backorder" with the lead time.
4. **In-stock alternatives.** For resistors and capacitors a distributor substitute of
   type Direct, Upgrade, Similar or Parametric Equivalent is acceptable to propose; for
   ICs and connectors only a packaging-suffix variant of the same MPN. Rank the same
   manufacturer first, then the type, then price. Propose; the user decides.
5. **Merge** into one price table (`prices.csv`: mpn, manufacturer, qty_board, qty_n,
   unit_usd, order_qty, breaks as `q:p;q:p`, distributor, dist_pn, url, stock, date,
   basis, verified, notes). Use earlier project prices only as a fallback. Exit non-zero
   if any MPN has no price.
6. **Total with KiCost** (optional but gives a spreadsheet the user knows). Inject the
   prices as a local distributor into a **KiCost copy** of the XML and run:

   ```
   kicost -q -w -i <bom>_kicost.xml -o <bom>.xlsx -n <boards> \
     --translate_fields MPN manf# Manufacturer manf \
     --ignore_fields datasheet Datasheet_URL Price --no_price
   ```

   Treat the run as failed when the return code is non-zero, when any output line holds
   "ERROR", or when the xlsx is missing.
7. **Write `BOM.md`**: a header with generation date, source and price basis ("prices:
   <distributor> public pages read on <date>, smallest-MOQ packaging, break for n boards;
   other columns are search links, not checked"); totals per board and for n boards
   ("priced lines only" if any are missing); the ten largest lines; a "Not in stock"
   table (MPN, need, stock, lead time, in-stock alternative); and an Attention list for
   OBSOLETE, NRND, OUT OF STOCK, NOT FOUND, MISMATCH and parts marked DNP only by text.

Write any schematic field edits the pricing suggests as a plan (JSON per sheet) for
Konnect to apply through `pcb-kicad`; the BOM tool never edits the schematic.

## KiCost traps (KiCost v1.1.21)

| Symptom | Cause | Fix |
|---|---|---|
| No local distributor column; debug log "Distributors after local discovery: []" | Field named `<dist>:pricing`; only names behind the `kicost:` prefix reach the local-distributor parser (`kicost/edas/eda.py`) | Name the fields `kicost:<dist>:pricing`, `kicost:<dist>:cat#`, `kicost:<dist>:link` |
| A line below the first break gets no price | Pricing string starts at the distributor's MOQ | Write `USD 1:<p>;10:<p>;...` with a qty-1 tier at the first break's price |
| One MPN becomes two lines, one unpriced | KiCost splits manf# at `,` `;` `\|` | Escape with a backslash in the KiCost copy only |
| A part vanishes; xlsx total below BOM.md | A field named `Variant` (or `Version`, translated to variant) is KiCost's variant filter | Rename it (for example `Variant_note`) in the KiCost copy |
| DNP parts priced | KiCost reads only its own `dnp` field; KiCad's native flag lives in `<property>`, which its KiCad reader ignores | Inject `dnp` = 1 for natively-DNP parts in the copy; a non-numeric `dnp` text also counts as DNP |
| Mounting holes and test points listed unpriced | No MPN, not DNP | Mark them `dnp` = 1 in the copy |
| Quantities 100x | `-n/--board_qty` defaults to 100 | Always pass `-n` |
| `--no_price` still shows prices | Expected: it skips the web distributors but prices the local one | Keep `--no_price` so KiCost does not try the API distributors |

`nopop` is also translated to `dnp`. Check other translations in `kicost/edas/eda.py`
under the KiCost install (see SKILL.md, "What your setup needs") when a field behaves oddly.

Make the xlsx and `BOM.md` agree before you report a number. Read the xlsx with
`openpyxl`, or with `zipfile` + XML where openpyxl is missing, and compare per MPN.

## A Price field for a CAD hub BOM view

KiCad has no price field of its own. The hammerola hub's schematic BOM view reads a
symbol field named exactly `Price`: a plain number, USD per piece; schematic first, the
footprint property as fallback; Sum = qty x Price and a footer total; DNP parts left out.
It never reads the price table or the xlsx. See the `hammerola` skill
(`hammerola/references/boards.md`, the paragraph about pricing a part).

- Write the fields through `pcb-kicad` (Konnect `batch_edit_schematic_components` with
  `create_missing: true`, one call per sheet file). The field is created hidden, so the
  drawing does not change.
- In a sheet instanced several times, pass the symbol's own reference of the first
  instance; all instances share the field.
- Use the same value `BOM.md` uses (the tier price at the order quantity), not the
  order-rounded unit price, or the two totals differ.
- Skip DNP parts and copper-pad footprints; the hub still counts as "without a price"
  the parts that are DNP only by text, the mounting holes and the test points.
- Prices and Price fields drift: refresh both together and have the BOM script report
  missing and differing fields ("0 missing, 0 differing" before you commit).

## Committing

Other sessions keep uncommitted files in shared trees. `git add` only the BOM and
schematic paths you changed, never `git add -A`. Push according to the project map.
