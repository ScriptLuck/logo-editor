# Logo editor

A logo in progress (triskele + jester's hat + impossible object) and the one-page editor that draws it. No build, no dependencies.

## Files

- `editor.html`: the editor, plain JavaScript in one file.
- `logo.svg`: a copy of the newest file in `history`, update both together.
- `history/`: all versions. v1 to v3 are finished, do not change them.
- `arts/`: extra files worth keeping, the editor does not use them.
- `LICENSE`: MIT for the code, the images are protected by copyright.

## Inside editor.html

- Search for `// ----------` to jump between sections.
- `P` holds the settings, `START` the defaults, which draw v4.
- `build(P)` returns `{svg}`, or `{why}` if it is not possible.
- `BASES` has the exact shapes. Do not round or refit those curves.
- Saved SVGs keep their settings in `data-sets`, plain v4 has none.
- Keep that name and the `v4-editor-` keys in localStorage, or old files stop opening.

## Check after a change

The default settings must draw exactly `history/v4.svg`. Everything above `// ---------- state` runs in Node, without a browser.

## Rules

- Keep saved SVGs readable: comments, line breaks, whole numbers.
- The repo is public: no names, emails or other private data.
- The user pushes, never Claude.
