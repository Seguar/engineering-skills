# Acceptance, write-ups, PDF and the copy into the board repo

## 1. Acceptance

- The question comes first, in the user's words where possible (for example: "what
  simulation shows that this works at the target rate?"). Turn it into criteria before
  any run: quantity, band or rate, limit, basis.
- Check each limit against the ideal circuit before any run. Two 50 ohm sources tied
  together at a summing node give 9.5 dB return loss by construction, so a 10 dB limit
  there fails every layout. A limit the agent proposed, not the user, is labelled so in
  every verdict.
- Verdict words: **PASS**, **PASS at <rate>**, **PASS to <f>**, **FAIL above <f> as built**,
  **about <rate> (parts-limited)**. Each verdict carries its basis tag ([SIM], [CALC],
  [ASSUMED]) and points to its limits.
- A layout change found by the study is a **recommendation** with three columns: change,
  simulated effect (from a `fix` variant), cost. The user decides whether the board
  changes; then the change goes through `pcb-kicad`.
- Tags: [SIM] full-wave result; [CALC] derived from [SIM] (cascade, eye, line model);
  [ASSUMED] not board data and not measured; [datasheet] for a vendor number;
  [SIM-CST] / [SIM-oEMS] when two solvers appear. Put the tag paragraph at the top of
  every write-up: "Nothing below is an estimate presented as a simulation."

## 2. The full record (`REPORT.md`, generated)

`make_report.py` assembles `REPORT.md` from hand-written blocks
`report_text/NN_<name>.md` and tables formatted from `results/*.json`; the run-time table is
built from every `results/*/*_solve_info.json`. A missing block prints
`(text NAME missing)` instead of failing. Edit the blocks and the scripts, never the
output. Structure that worked:

1. Header: date; board and commit (via `git archive`); KiCad version; solver, version and
   machine; how it was driven; work folder.
2. Tags paragraph.
3. Summary: the question; the answer as numbered points with tags; corrections made while
   writing; an item | value | tag table.
4. Method: getting the board into the solver; materials and stack ([ASSUMED] where
   marked); solver set-up (ports, boundaries, mesh, band, stop criterion).
5. One section per block: geometry picture, ports, mesh cells, results with figure and
   an explanation of the figure.
6. Cascade and "what the cascade says".
7. Run times table.
8. Limits and open items: not simulated here; models to replace when available; mesh;
   layout observations from the runs that were not changed on the board.
9. Files table.

## 3. The reader's version (`SI_report.md` + PDF, hand-written)

Short, for the user and reviewers, in the five-part order of `engineering-project`
(tested, how, results, conclusions, ways to resolve):

- Meta line: internal; date; simulated commit; the later commit it is valid for; solver;
  pointer to the full record.
- Tags paragraph.
- 1 Summary: table path or class | verdict | key numbers | basis; then the recommendation
  table (change | simulated effect | cost).
- 2 Set-up: board data; stack table; models table (block | content | ports | mesh cells);
  solver and post-processing; assumptions and simplifications as a numbered plain list.
- 3 Results per class of path, each figure explained in one or two sentences.
- 4 Board context at a later commit: did the changes since the simulated commit touch a
  simulated net? (region probe diff, `references/blocks-and-geometry.md`).
- 5 Recommendations and open items.
- Appendices: method notes, runs.

## 4. Markdown to PDF without the GUI

The study used a stdlib-only `md2pdf.py`: it converts a Markdown subset (`#`-`###`,
lists, tables, bold, code, links, images, `---` as a page break) to HTML and prints it
with headless Edge:

```
msedge.exe --headless=new --disable-gpu --no-pdf-header-footer --allow-file-access-from-files --print-to-pdf=<abs.pdf> file:///<abs.html>
```

- Edge path `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`, or an `EDGE`
  environment variable.
- Run it from the folder of the `.md`: image paths are relative to it.
- If the PDF is open in a viewer the write fails; write a new dated name.
- Headless Edge opens no window, so it fits the background-only rule. The document skills
  (`anthropic-skills:pdf`) are an alternative when installed.

## 5. Copy into the board repo

The study's work folder stays outside the board repo (CST projects are GB). Copy a
curated subset into `<board-repo>/notes/<si>/`:

- the full record and its figures (take the image links out of `REPORT.md`);
- block Touchstone files, without derived or old ones (`_mixedmode`, `_old`, ...), and one
  representative cascade file;
- the summary JSONs, the scripts and the hand-written text blocks;
- no vendor data, no CST projects;
- the reader's version lives only in the repo; the copy script must keep it.

Rules for the copy script: never start by deleting the target; never put a command after a
`#` on the same line (a `mkdir` hidden in a comment left a folder wiped under `set -e`);
copy, then review `git diff --stat` and commit per the project's git rules (`pcb-kicad`).
A cross-check study that the user has not asked to publish stays out of the repo.
