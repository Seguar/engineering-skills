# Datasheets

Read this when a project wants datasheet PDFs in the repo, or when you register,
validate or re-fetch them.

## Ask first

Downloading datasheet PDFs into a project needs the user's OK for that project; until
then the Datasheet field holds the URL. Answers differ per project: one approval came with
conditions (manufacturer sites only, a manifest with URL, size and sha256), another left
out resistors, capacitors and inductors. So in a new project ask once whether to fetch,
and which parts (all, or actives and connectors only), and record the answer in the
project map.

## Rules

- **Manufacturer's own site only.** No distributor copies or mirrors, nothing behind a
  login, CAPTCHA or bot wall. Exception: the user names a distributor page as the source;
  record that.
- **Never script past a bot check.** Where a site refuses plain fetches, the user saves the
  file (below).
- **Validate every file**: it starts with `%PDF-` and is larger than 20 kB. An error page
  saved as `.pdf` fails both.
- **Read the vendor's redistribution terms before committing.** Some vendors allow their
  data sheets in a repo but forbid redistribution of other data (an S-parameter archive,
  for example). Do not commit what the terms forbid; keep it local and list it.
- **Leave the user's own files alone.** The datasheet folder may hold the user's
  untracked downloads or a PDF they edited. Never stage, revert or delete them.

## Fetching

1. Try plain `curl -L -o <file> <url>` on the manufacturer's URL. In 2026-11 this worked
   for several large semiconductor and passive makers.
2. If the download hangs after connecting, or an HTML page comes back instead of the PDF
   (a CDN bot wall), retry over HTTP/1.1 with browser headers:

   ```bash
   curl -s --http1.1 -L -m 40 \
     -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0" \
     -H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8" \
     -H "Accept-Language: en-US,en;q=0.5" -H "Accept-Encoding: identity" -o <file> <url>
   ```

   In 2026-11 this fetched analog.com, infineon.com and ti.com data sheets that hung on
   HTTP/2. Their eval-board pages and design-support zips stayed blocked, and
   datasheet mirror sites returned HTML or 403.
3. Where the server answers 403, 406 or resets the connection (seen on several
   manufacturer sites), open the same manufacturer URL in a browser the user can see (for
   example an agent's browser pane, where the setup has one). It shows a native Save
   dialog that only the user can click; the pane itself cannot save. Batch these and ask
   the user once (about ten dialogs were accepted in one session).
4. Clean the URL first: protocol-relative `//host/...` becomes `https://host/...`; unwrap
   redirect wrappers such as `?gotoUrl=<real url>`.
5. Validate (`%PDF-`, size), hash (`sha256`), and register.
6. A part with no datasheet any more (discontinued, obsolete) goes into the "Not fetched"
   table and is a sourcing risk: tell the user.

Package drawings (outline, land pattern, stencil) are often separate documents from the
part's data sheet; fetch them when a footprint or paste decision depends on them.

## Registering

- One PDF per part family. Map every MPN and its family aliases to the file. A key may
  not map to two files; check that when you build the map.
- Never key a datasheet on a generic symbol name, or on a symbol placed and re-valued
  for another part: the name would attach the wrong PDF.
- The Datasheet field holds `${KIPRJMOD}/<ds folder>/<file>`; the web URL moves to a
  second field (for example `Datasheet_URL`). Field edits go through `pcb-kicad`. An
  "update PCB from schematic" with footprint fields updated carries the paths onto the
  footprints.
- On a hammerola hub, a Datasheet field with `${KIPRJMOD}/ds/<file>` plus a hidden
  document opens the PDF in a window; a web URL shows only as a link. See
  `hammerola/references/boards.md`.

## Manifest template

`<project>/<ds folder>/MANIFEST.md`:

```
# Datasheets
Rules: manufacturer sites only; validated %PDF- and > 20 kB; sha256 per file.

| file | title | MPNs / keys covered | source URL (how obtained) | size bytes | sha256 | fetched |

## Not fetched
| part | keys | URL tried | reason |

## Parts whose spec gave no datasheet URL
| part | what the spec gave |
```

The "Not fetched" table stops the next session from retrying blindly.
