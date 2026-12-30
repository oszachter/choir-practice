# Source of the choir practice site
The site is in the top folder; this folder makes it. `verovio.js`, `samples.js` and `reader/` are only in `../player/`: copy them into `app/`, then run `python3 build.py OUT`.
- `app/`: the player. `site/` and `mk.py`: the pages in English and Hebrew, the locked choir folder (`folder.js`) and the offline copy (`sw.tmpl.js`).
- `reader_src/`: our changes and additions to homr 1.0.0 (https://github.com/liebharc/homr), and `pack.py`, which packs the reader.
- `verovio.js` is Verovio 6.5.0 (LGPL-3.0) with NUL bytes and `<script` / `<!--` escaped.
- Tests: `t.cjs`, `pdf-off.cjs`, `shots.cjs`.
