# WordLens architecture

## Current startup path

The entry point parses arguments and configures console logging. Diagnostics query a temporary SQLite connection and close it immediately. The resulting immutable version record feeds both the command-line check and the Qt window. Closing the window ends the process.

## Planned responsibilities

Keep Windows-specific code isolated from the dictionary. Add each module when its phase begins.

| Component | Responsibility |
| --- | --- |
| Windows integration | Register and release the user-selected shortcut. Retrieve selected text on demand from supported controls. |
| Lookup service | Try the exact word before considering normalized forms. Return separate senses in a stable order. |
| Storage | Read dictionary data locally and keep user edits separate from distribution files. |
| Presentation | Display the selected sense and its Hinglish explanation together. Keep Windows and SQL calls out of widgets. |
| Data preparation | Validate source licences, reject duplicate identifiers, and review Hinglish explanations before bundling. |

A selection lookup should begin only on explicit user action. Ignore protected inputs. Make clipboard fallback optional and avoid replacing clipboard data if another program has changed it. Offer manual search when selection is unavailable. Keep selected text out of diagnostic logs.

## Proposed storage model

These are design notes for later phases. Phase 0 creates no tables or database files.

| Store | Table | Keys and purpose |
| --- | --- | --- |
| Dictionary | words | Stable word ID, display text and indexed normalized form |
| Dictionary | meanings | Stable sense ID, word ID, part of speech, definition and display order |
| Dictionary | hinglish | Sense ID, reviewed explanation and review status |
| Dictionary | examples | Example ID, sense ID and sentence |
| Dictionary | relations | Source sense, target sense and relation type such as synonym or antonym |
| Dictionary | word_forms | Indexed surface form and word ID |
| Dictionary | metadata | Dataset version, provenance and attribution |
| User | bookmarks | Bookmark ID, stable sense ID, word snapshot and saved date |
| User | history | Lookup ID, word ID and timestamp when history is enabled |
| User | custom_meanings | Sense ID and personal explanation |
| User | collections, collection_items | Collection IDs and bookmark membership |
| User | review_progress | Bookmark ID, next review and interval |
| User | settings | Preference key and value |

A word such as “bank” may describe a financial institution or land beside a river. Link each Hinglish explanation to a sense so these meanings stay separate. Dictionary upgrades should preserve stable IDs and flag missing references for review. Across separate files, check references in application code.

## Visual guidelines

Use the system UI typeface, 14 px body text, 20 px branding and 27 px setup headings. Use 8 px spacing increments for major groups, a 12 px card radius and visible keyboard focus. The light palette uses indigo `#5045CE`, ink `#1A2139`, muted text `#55617A` and canvas `#F7F8FC`. Later popup work will account for dark mode, display scaling and monitor boundaries.

## Dependencies and data

- [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/) supplies Qt Widgets and SVG support. Before binary distribution, review the [Qt licensing options](https://www.qt.io/licensing/) and notices for the exact modules, plugins and bundled libraries.
- [pytest](https://docs.pytest.org/en/stable/license.html) is an MIT-licensed development dependency. Keep test tooling out of the application bundle.
- [Princeton WordNet](https://wordnet.princeton.edu/license-and-commercial-use) is a proposed English source. Preserve its copyright, terms and disclaimer if the data is incorporated. No data is included in this phase.
- The Hinglish collection needs a documented source and editorial review for each imported batch. No AI service or model is required to run the app.
