# Logo editor

A logo in progress (jester's hat + impossible object + triskele) and the one-page editor that draws it. No build, no dependencies.

## Files

- `editor.html`: the editor, one file with plain JavaScript.
- `logo.svg`: the latest logo, shown in the README. A plain copy of the newest file in `history`, update both together.
- `history/`: `v1.svg` to `v4.svg`. v1 to v3 are finished, do not change them.
- `arts/`: extra files, such as other ideas and `v2 explain.html`, a page that explains `v2.svg`.
- `LICENSE` (MIT) is for code, `LOGO-LICENSE` (all rights reserved) is for every drawing.

## Inside editor.html

- Search for `// ----------` to jump between sections: state, picture, side panel, colours, versions, shuffle, buttons, code.
- `P` holds the settings, `START` the defaults. `clean()` checks settings, `changed()` returns what differs from `START`.
- `build(P)` returns `{svg, why}`: the SVG as text, or the reason why it is not possible.
- `BASES` has the exact shapes of v4, v2 and v1, `VERSIONS` the settings that draw v1 to v4.
- Paints are shades from 0 (white) to 100 (black): `flat`, `line`, `round` or `along`.
- Saved SVGs keep their settings in `data-v4='...'`. Keep that name and the `v4-editor-` keys in localStorage, or old files and kept versions stop opening.

## Rules

- Keep saved SVGs readable: comments, line breaks, whole numbers.
- The repo is public: no names, emails, local paths or outside links in the files.
- The user pushes, never Claude.
