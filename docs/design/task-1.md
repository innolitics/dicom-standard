# Task 1 — Update DICOM standard and parse Annex B

Detailed design. Status: proposed, awaiting review.

## 1. Scope

1. **Publish regenerated data through a reviewed pull request.** The monthly `update-standard` workflow regenerates
   the JSON but its "Publish to master" step has been commented out since `c670936`. As a result the shipped
   `standard/*.json` is still from rev2024b/2024e.
2. **Sync to DICOM 2026e.** Commit the 2026e source HTML and the regenerated JSON, and update the standard workarounds
   that 2026e has made obsolete.
3. **Parse the non-retired normalized IODs in PS3.3 Annex B** into `ciods.json` / `ciod_to_modules.json`.
4. **Parse the PS3.4 information models** (Query/Retrieve, Worklist and similar C-FIND/C-MOVE/C-GET models) into
   `ciods.json` plus a new attribute relationship file.
5. **Add an `iodType` field** to every `ciods.json` entry that separates the three kinds.

## 2. Findings that shape the design

I checked these against the live standard on 2026-12-15. `current` is 2026e; the PS3.3 title reads
"DICOM PS3.3 2026e".

| # | Finding | Consequence |
|---|---|---|
| F1 | `https://dicom.nema.org/medical/dicom/2026e/...` returns **404**. NEMA publishes the newest edition only under `current`; `2026a`–`2026d` resolve. | The sync must use `VERSION=current` and check the revision string in the downloaded HTML. The workflow reads the revision from the HTML rather than trusting `VERSION`. |
| F2 | A trial run (`make updatestandard && make -j`) on 2026e with **no parser changes** succeeds. The unit and e2e suites (e2e run against the regenerated JSON) give 64 passed, 2 skipped, **2 failed**: `test_extra_words_in_table_a_89_4_1` and `test_miscapitalized_word_in_table_b_5_1`. | NEMA fixed both typos in 2026e. Those workarounds move to "Fixed workarounds", following the repo's existing convention. The JSON diff is about +798k / −492k lines across all 11 files. |
| F3 | Table F.3-1 (Basic Directory) now **has** an IE column. The "no IE column" branch in `extract_ciod_module_tables.ciod_table_to_dict` is dead, and the 2026e output for F.3 is already correct. | Retire that workaround. |
| F4 | Annex B has 30 sections. 13 are retired stubs with no tables; 17 are non-retired, each with exactly one `… IOD Modules` table of **3 columns**: Module, Reference, Module Description (B.30 says "Description"). There is no IE column and no Usage column. | The current column heuristic (`'href' in table[0][1]`) would match B tables and shift *Description* into `usage`, so B tables need explicit column titles. Normalized IODs have no usage (see §5, D2). |
| F5 | All modules referenced by Annex B (SOP Common, C.13 print modules, C.4 MPPS, C.30 UPS, C.38 Inventory, …) are **already present** in `modules.json` / `module_to_attributes.json`. | No module-side changes. FK integrity tests extend naturally. |
| F6 | No Annex B IOD name collides with an Annex A id. **Six** PS3.4 model base names collide with existing composite IOD ids (Hanging Protocol, Color Palette, Implant Assembly Template, Implant Template Group, Protocol Approval, Inventory). | Information-model names keep the "Information Model" suffix, e.g. `color-palette-information-model`. |
| F7 | PS3.4 information models are **not module tables**. They are attribute/key tables in three shapes: (a) Q/R level tables `Attribute Name / Tag / Type` (C.6, Y.6, Z.6); (b) `Description / Module / Tag / Matching Key Type / Return Key Type / Remark` with module group-header rows (K, Q, U, V, X, BB, HH, II); (c) JJ.2-1 `Name / Tag / Matching / Return / Remark`. They use nested `>` hierarchy, `Include Table 8-2a/8-3a/C.6-2a…` macro rows, and tagless "All other Attributes of …" rows. | They need their own attribute relationship file, since module links would lose the key types. Shape is described in §4.3. |
| F8 | Study Root Q/R reuses the Patient Root Series and Instance level tables **by prose** ("same as … Section C.6.1.1.4"), not by a table reference. The BB.6.1 section holds three models (BB.6-1/2/3). | Model → table mapping is an explicit registry in code, plus a test that flags any information-model table the registry does not cover. |
| F9 | `get_short_standard_link`, `SHORT_DICOM_URL_PREFIX` and `resolve_href_url` assume **part03** for relative links. | They need a `part` argument so that PS3.4 links resolve to `chtml/part04/…`. |
| F10 | The e2e fixture `make_standard` runs `make all` from the repo root, where there is no Makefile, so it silently does nothing. The e2e tests check the committed `standard/*.json`, not a fresh build. | The test plan runs make explicitly. Fixing the fixture is proposed as a follow-up. |
| F11 | Upstream PR innolitics/dicom-standard#130 (open) proposes the same publishing fix using `peter-evans/create-pull-request`, tested on a fork. It ships JSON only, not HTML. | Adopt its approach and extend it to ship the source HTML (see §3). |

## 3. Part A — publishing as a reviewed PR (`.github/workflows/update-standard.yml`)

The trigger stays as `schedule: '0 0 1 * *'` plus `workflow_dispatch`, with `DICOM_VERSION: 'current'`.

**Job `make`** (changed):
- After `make updatestandard`, read the revision:
  `grep -o -m1 'DICOM PS3.3 20[0-9][0-9][a-z]' standard/part03.html | awk '{print $3}'`. Expose it as job output
  `revision`, and fail if it is empty.
- Upload two artifacts: `new_standard` (`dicom_standard/dist/*.json`, as today) and `new_standard_html`
  (`dicom_standard/standard/*.html`).

**Job `test-and-commit` → `test-and-open-pr`** (changed):
- Remove `continue-on-error: true`. It currently makes a failing run look green.
- Add `permissions: { contents: write, pull-requests: write }`.
- Download both artifacts. Move the JSON into `standard/` and the HTML into `dicom_standard/standard/`. Running the
  workaround tests (`standard_workarounds_test.py`) against the **new** HTML is the point: today they test stale HTML.
- Set `diff_lines` as today, but over both directories.
- Run `tox`, which gates the next step.
- Open the PR with `peter-evans/create-pull-request` (latest major, pinned), if there is any diff:
  - `branch: update-standard/<revision>`, `delete-branch: true`, `base: master`
  - `add-paths: standard/*.json, dicom_standard/standard/*.html`
  - `title: Update standard to rev<revision>`. The body says the data was generated and `tox` passed, and asks for
    review before merge.
- **Nothing is pushed to `master` directly.**

**One-time repo setting (human/admin action):** Settings → Actions → General → "Allow GitHub Actions to create and
approve pull requests". Without it the final step fails with a clear message. This goes in the PR description and
the README.

**README:** Change the "automatically pushed to `master`" sentence to say the workflow opens a PR for review. Update
the "Updating the Standard" section to cover `VERSION=current` vs. a pinned revision (F1).

## 4. Parts B–D — data changes

### 4.1 2026e sync

- Run `make updatestandard VERSION=current` (F1). Assert the revision is 2026e, run `make -j`, and copy `dist/*.json`
  into `standard/`. Commit the HTML (including `part10.html`, which the Makefile already downloads and
  `extract_sections.py` reads, but which was never committed).
- Retire the three workarounds that 2026e fixed (F2, F3):

  | Workaround | Code change | Test change | README |
  |---|---|---|---|
  | A.89.4-1 "Photoacoustic Reconstruction Algorithm Macro Attributes" | Remove the name fix in `process_ciod_func_group_macro_relationship.py` if the output is unchanged without it | Comment out `test_extra_words_in_table_a_89_4_1` (repo convention) | Move to Fixed (2026e) |
  | B.5-1 "Pseudo-color" capitalization | Remove the branch in `extract_sops.generate_ciod_id` | Comment out `test_miscapitalized_word_in_table_b_5_1` | Move to Fixed (2026e) |
  | F.3-1 has no IE column | Remove the branch in `ciod_table_to_dict` (replaced by per-annex column titles, §4.2) | n/a (it had no test) | Move to Fixed (2026e) |

  The *other* A.89.4-1 workaround (the "Photoacoustic" → "Photoacoustic Image" title fix) still applies: its test
  passes on 2026e. It stays.
- Change "Current standard workarounds (as of rev.2024e)" to 2026e.
- Commit this **separately**, before any parser feature change. That commit is a pure data refresh, so reviewers can
  tell regeneration churn apart from new-feature output.

### 4.2 `iodType` and Annex B normalized IODs

**`extract_ciod_module_tables.py`**
- Replace `CHAPTER_IDS = ['chapter_A', 'chapter_F']` with a per-chapter configuration:
  ```python
  CHAPTERS = [
      ('chapter_A', 'Composite', COLUMN_TITLES_WITH_IE),
      ('chapter_F', 'Composite', COLUMN_TITLES_WITH_IE),
      ('chapter_B', 'Normalized', COLUMN_TITLES_NORMALIZED),  # ['module', 'referenceFragment', 'description']
  ]
  ```
  Basic Directory (Annex F) counts as `Composite`: it is the Media Storage Directory object and is listed with the
  composite IODs today.
- Skip retired IODs: exclude any table whose enclosing section title ends in "(Retired)". Today they have no tables
  anyway; this guards against future editions.
- `get_table_with_metadata` adds `'iodType'` to the raw table record.
- `get_table_description` is expected to work unchanged: B.n.1 "IOD Description" / B.n.2 "IOD Modules" has the same
  layout as Annex A. This is confirmed by a vertical-sample test (§7).

**`process_ciods.py`**: Passes `iodType` through. It strips only `modules`.

**`process_ciod_module_relationship.py`**: For rows with no `usage` key (normalized), set `usage: null` and
`conditionalStatement: null`. `informationEntity` falls back to the IOD name, using the logic that already exists.
The A.85.1-1 `KeyError` workaround must not trigger for these rows, so the check for a missing usage key comes first.

### 4.3 PS3.4 information models

**New stage `extract_information_models.py`** (input `tmp/part04.html`) → `tmp/raw_information_models.json`.

A registry fixes which models are parsed and how their tables map to levels (F8):

```python
INFORMATION_MODELS = [
    # (section id for description/link, model name, [(table id, level or None), ...])
    ('sect_C.6.1.1', 'Patient Root Query/Retrieve Information Model',
        [('table_C.6-1', 'Patient'), ('table_C.6-2', 'Study'), ('table_C.6-3', 'Series'), ('table_C.6-4', 'Composite Object Instance')]),
    ('sect_C.6.2.1', 'Study Root Query/Retrieve Information Model',
        [('table_C.6-5', 'Study'), ('table_C.6-3', 'Series'), ('table_C.6-4', 'Composite Object Instance')]),
    ('sect_K.6.1.2', 'Modality Worklist Information Model', [('table_K.6-1', None)]),
    ('sect_Q.4.3.1', 'Relevant Patient Information Model', [('table_Q.4-1', None)]),
    ('sect_U.6.1', 'Hanging Protocol Information Model', [('table_U.6-1', None)]),
    ('sect_V.6.1.2', 'Product Characteristics Query Information Model', [('table_V.6-1', None)]),
    ('sect_V.6.2.2', 'Substance Approval Query Information Model', [('table_V.6-2', None)]),
    ('sect_X.6.1', 'Color Palette Information Model', [('table_X.6-1', None)]),
    ('sect_Y.6.1.1', 'Composite Instance Root Retrieve Information Model',
        [('table_Y.6-1', 'Composite Instance'), ('table_Y.6-2', 'Frame')]),
    ('sect_Z.6.1.1', 'Composite Instance Retrieve Without Bulk Data Information Model', [('table_Z.6-1', 'Composite Instance')]),
    ('sect_BB.6.1', 'Implant Template Information Model', [('table_BB.6-1', None)]),
    ('sect_BB.6.1', 'Implant Assembly Template Information Model', [('table_BB.6-2', None)]),
    ('sect_BB.6.1', 'Implant Template Group Information Model', [('table_BB.6-3', None)]),
    ('sect_HH.6.1', 'Defined Procedure Protocol Information Model', [('table_HH.6-1', None)]),
    ('sect_II.6.1', 'Protocol Approval Information Model', [('table_II.6-1', None)]),
    ('sect_JJ.2', 'Inventory Q/R Information Model', [('table_JJ.2-1', None)]),
]
```

That makes 16 non-retired models. The retired ones are excluded: Patient/Study Only Q/R (C.3.3), Study Management
(F.1.3), and General Purpose Worklist. Names are taken from the standard's table and section titles. Names and ids
keep "Information Model" (F6).

Row handling:
- Column mapping by header shape (F7): `Type` → `matchingKeyType` (PS3.4 C.1.2 defines these as key types R/U/O);
  `Matching Key Type` / `Return Key Type` → same-named fields; `Remark…` / `Condition` → `description`.
- **Group-header rows** (a single cell, no tag, e.g. "Scheduled Procedure Step", "SOP Common") set the `module` value
  for the rows that follow.
- **Hierarchy** uses the existing `hierarchy_utils` helpers (`get_hierarchy_level`, `update_hierarchy_position`) to
  build `path`, rooted at the model id, in the same format as `module_to_attributes.json` paths.
- **`Include Table …` rows** are expanded recursively from PS3.4 macro tables (`table_8-2a/2b/3a/3b`,
  `table_C.6-2a/2b`, and any other `Include` target found in the registered tables). Expanded rows take the included
  table's key types and are nested at the include row's level. An include whose target is not a PS3.4 table raises,
  rather than being dropped silently.
- **Tagless rows** ("All other Attributes of …", "All other Attributes at Patient Level") are skipped. That matches
  how the module pipeline treats only tag-bearing rows as attributes. They are kept in the description of their
  parent row's path if one exists; otherwise they are dropped (see §5, D4).
- Descriptions go through `clean_html`, with links resolved against part04 (F9).

**New stage `process_information_models.py`** → appends to `dist/ciods.json` (see Makefile below), and
**`process_information_model_attribute_relationship.py`** → `dist/information_model_to_attributes.json`.

**Makefile**
```make
core_tables: … dist/ciods.json …
relationship_tables: … dist/information_model_to_attributes.json

dist/ciods.json: tmp/raw_ciod_module_tables.json tmp/raw_information_models.json
	$(PYTHONPATH_PREFIX) python3 process_ciods.py $^ > $@
dist/information_model_to_attributes.json: tmp/raw_information_models.json
	$(PYTHONPATH_PREFIX) python3 process_information_model_attribute_relationship.py $< > $@
tmp/raw_information_models.json: tmp/part04.html
	$(PYTHONPATH_PREFIX) python3 extract_information_models.py $< > $@
```
With this, `process_ciods.py` takes an optional second input and does not need a separate stage.

**Shared library changes**
- `parse_lib`: add `part: str = 'part03'` to `resolve_href_url`, `get_short_html_location`, `get_long_html_location`,
  `clean_html` and `resolve_relative_resource_urls`. Same for `table_utils.get_short_standard_link`. The defaults keep
  every existing call site byte-identical.

**Packaging**: Add `standard/information_model_to_attributes.json` to `setup.cfg` `[options.data_files]`.

## 5. Interface changes (published JSON)

All changes are additive, in line with the README's "JSON Data Guarantees" (new fields may be added; none removed).

**`ciods.json`**: a new field on every entry, and new entries.
```json
{ "name": "Basic Film Session", "id": "basic-film-session", "description": "<p>…</p>",
  "linkToStandard": "http://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_B.7.2.html#table_B.7-1",
  "iodType": "Normalized" }
{ "name": "Modality Worklist Information Model", "id": "modality-worklist-information-model", "description": "<p>…</p>",
  "linkToStandard": "http://dicom.nema.org/medical/dicom/current/output/chtml/part04/sect_K.6.html#table_K.6-1",
  "iodType": "Information Model" }
```
`iodType` ∈ {`"Composite"`, `"Normalized"`, `"Information Model"`}. Existing entries get `"Composite"`. The file
gains 17 normalized entries and 16 information-model entries.

**`ciod_to_modules.json`**: 17 normalized IODs add 52 rows of the existing shape, with
`"usage": null, "conditionalStatement": null, "informationEntity": "<IOD name>"`. Information models add **no** rows.

**New `information_model_to_attributes.json`**: one row per tag-bearing attribute occurrence.
```json
{ "ciodId": "modality-worklist-information-model",
  "path": "modality-worklist-information-model:00400100:00400001",
  "tag": "(0040,0001)",
  "level": null,
  "module": "Scheduled Procedure Step",
  "matchingKeyType": "R",
  "returnKeyType": "1",
  "description": "<p>Scheduled Station AE Title shall be retrieved with …</p>",
  "linkToStandard": "http://dicom.nema.org/medical/dicom/current/output/chtml/part04/sect_K.6.html#table_K.6-1" }
```
`ciodId` follows the repo's FK naming, since the models live in `ciods.json`. `path` ends in an attribute id from
`attributes.json`. `level` and `module` are each `null` when the table shape does not have them. `returnKeyType` is
`null` for Q/R level tables.

**Python stage interfaces**: The new scripts follow the extract/process convention: files in, JSON on stdout.
`parse_lib` and `table_utils` gain only optional `part` parameters.

### Decisions for the reviewer (my recommendation is marked ★)

- **D1 — `iodType` values.** ★ `"Composite" | "Normalized" | "Information Model"`, title case like `moduleType`.
  The alternative is camelCase tokens.
- **D2 — usage for normalized IOD modules.** ★ `null`. PS3.3 Annex B defines no module usage, and Mandatory would
  invent data. The alternative, `"M"`, keeps the field a string for consumers such as the Standard Browser, at the
  cost of fidelity. If `null` is chosen, the README documents it.
- **D3 — where information models live.** ★ In `ciods.json` with `iodType`, which is what the task asks for, plus a
  new relationship file. The alternative is a separate `information_models.json`, which avoids putting non-IODs in an
  IOD table but splits lookup.
- **D4 — tagless "All other Attributes of …" rows.** ★ Skip them. The alternative is to emit them with `tag: null`,
  which would break the "path ends in an attribute id" invariant.
- **D5 — ship source HTML in the automated PR.** ★ Yes. Workaround tests then run against the HTML that produced
  the JSON, and the repo stays reproducible. The cost is larger PRs; `part16.html` is about 72 MB, under GitHub's
  100 MB per-file limit.

## 6. Risks

| Risk | Likelihood / impact | Mitigation |
|---|---|---|
| `current` moves to 2027a before this merges, so a rebuild no longer reproduces 2026e | Medium / Low | The 2026e HTML is committed. Once NEMA posts `/2026e/`, `make updatestandard VERSION=2026e` reproduces it. The workflow names PRs by the revision it actually read. |
| Existing consumers (e.g. the DICOM Standard Browser) assume every `ciods.json` entry is composite, or that `usage` is a string | Medium / Medium | Changes are additive. `iodType` lets consumers filter. D2 lets the reviewer choose `"M"`. Release notes and README call it out. |
| Exact-dict e2e assertions (`test_ciod in ciods`) break when `iodType` is added | Certain / Low | Update the expected dicts in `end_to_end_test.py` in the same commit. |
| `get_table_description` picks the wrong paragraph for Annex B or PS3.4 layouts | Low / Low | Vertical-sample tests assert the exact description for one B IOD and one information model. |
| PS3.4 include targets or table shapes vary (e.g. JJ.4-2 has no `th`) | Medium / Low | The registry limits parsing to known tables. Unknown include targets raise. A coverage test flags new "Information Model" tables. |
| Huge data diff (~1.3M lines) hides parser regressions | High / Medium | Sequence the commits: (1) workflow, (2) pure 2026e regeneration with workaround retirements, (3) `iodType` + Annex B, (4) information models. Each feature commit's JSON diff is then only that feature's output. The PR description gives row counts per file per commit. |
| `create-pull-request` cannot open PRs without the repo setting | Certain until set / Low | Documented. The step fails loudly; it no longer passes silently because `continue-on-error` is removed. |
| ID collisions between new and existing entries | Known (F6) / High if missed | Keep the "Information Model" suffix. `TestUniqueIds.test_no_duplicate_ciods` enforces it. |
| Workflow changes cannot be run end to end from this environment | Certain / Medium | Validate with `actionlint` locally. The upstream fork run of the same pattern (PR #130) is evidence. A maintainer triggers `workflow_dispatch` once after merge. |

## 7. Verification and test plan

**Automated (tox: flake8, mypy, pytest)**

Unit tests (new or changed; HTML fixtures in `tests/html_snippets.py` / `standard_snippets.py`):
1. `ciod_table_to_dict` / Annex B: a 3-column B table maps to `module`/`referenceFragment`/`description`, and no cell
   lands in `usage`.
2. `define_ciod_module_relationship` for a normalized row gives `usage is None`, `conditionalStatement is None`, and
   `informationEntity == ciod name`, without hitting the A.85.1-1 workaround path.
3. `iodType` is set per chapter (A/F → Composite, B → Normalized). A retired-section table is skipped.
4. Information-model row parsing, one test per table shape (Q/R level, Description/Module with group headers, JJ),
   covering:
   - group header → `module`
   - `>`/`>>` hierarchy → `path`
   - `Include Table` expansion, including nested includes
   - tagless rows skipped
   - unknown include target raises
5. The `parse_lib` link helpers with `part='part04'` produce `chtml/part04/…`. The default stays part03 (regression).

Standard-HTML tests (`standard_workarounds_test.py` style, against the committed 2026e HTML):
6. **Registry coverage:** every PS3.4 table whose title matches `Information Model$` and whose section is not
   retired appears in `INFORMATION_MODELS`, and every registered table id exists.
7. **Annex B coverage:** every non-retired `chapter_B` `h2` has exactly one parsed IOD.
8. The two retired workaround tests are commented out, per repo convention.

End-to-end (`end_to_end_test.py`, run after an explicit build; see F10):
9. Every existing ciod gets `iodType` (existing expected dicts updated). Every entry's `iodType` is one of the three
   values.
10. FK integrity: `ciod_to_modules.moduleId ∈ modules` (now including normalized rows);
    `information_model_to_attributes.ciodId ∈ ciods` and has `iodType == "Information Model"`; the last segment of
    `path` ∈ `attributes`.
11. Vertical samples:
    - `basic-film-session` → `sop-common`, `basic-film-session-presentation`, `basic-film-session-relationship`
      with `usage: null`
    - `unified-procedure-step` has 10 modules
    - `modality-worklist-information-model` contains `…:00400100:00400001` with `module: "Scheduled Procedure Step"`,
      `matchingKeyType: "R"`, `returnKeyType: "1"`
    - `study-root-query-retrieve-information-model` has Series-level rows identical in tag/keys to Patient Root's
12. Counts: 17 normalized IODs, 16 information models; `TestUniqueIds` passes.

**Manual / reviewer checks**
- `cd dicom_standard && make clean && make -j && cp dist/*.json ../standard/ && cd .. && tox`. All green, attached
  as an artifact log.
- Revision check: `grep -o 'DICOM PS3.3 2026e' dicom_standard/standard/part03.html`.
- Per-commit JSON diff stats in the PR description. For the feature commits, only the intended files and rows change.
- `actionlint .github/workflows/update-standard.yml` passes. After merge, a maintainer runs the workflow via
  `workflow_dispatch` and confirms either "no diff, no PR" (data already 2026e) or an `update-standard/<rev>` PR
  opens.

## 8. Out of scope (follow-ups to propose)

- Fix the no-op `make_standard` e2e fixture (F10) and add a CI test workflow for PRs (upstream #100).
- Link normalized SOP Classes (e.g. Basic Film Session SOP Class) and Q/R SOP Classes to these new entries in
  `sops.json`.
- Run the reference pipeline (`externalReferences`, `references.json`) on information-model descriptions.
- Parse PS3.4 DIMSE attribute-usage tables (N-CREATE/N-SET/N-GET usage for normalized SOP Classes).
