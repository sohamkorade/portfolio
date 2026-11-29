# CV PDF generator

Builds a CV PDF from `assets/json/resume.json`, the same data the `/cv/` page
on the site uses.

```
scripts/cv/build_cv.py   # reads the JSON, renders the template, runs lualatex
scripts/cv/cv.tex.j2     # LaTeX template (Jinja2, with <% %> and << >> delimiters)
```

## Usage

From the repo root:

```sh
pip install -r scripts/cv/requirements.txt
python3 scripts/cv/build_cv.py --out path/to/cv.pdf
```

`--out` is required. The PDF is a build artifact and is not meant to be
committed.

## Requirements

1. **Python 3** with **Jinja2** (`scripts/cv/requirements.txt`).
2. **TeX Live with LuaLaTeX.** The template uses these LaTeX packages:
   `fontspec` (which needs `luaotfload`), `charter` (Bitstream Charter, with
   its font files), `geometry`, `fancyhdr`, `hyperref` and `color`. A full TeX
   Live install includes all of them.
3. **Two fonts installed on the system** (not TeX packages), loaded by name:
   `FontAwesome` (Font Awesome **4.7**, used for the header icons) and
   `Liberation Serif` (used for the plus sign, because Charter's own plus is
   a cap-height operator).

   The icon code points in `ICONS` in `build_cv.py` are Font Awesome 4.7 code
   points, so a different icon font needs different codes. The body font is
   the TeX `charter` package; to change it, edit the `\usepackage{charter}`
   line in `cv.tex.j2`.

The first build is slow (up to a minute or so) because LuaTeX indexes the
system fonts. Later builds are faster.

## Installing the requirements

### Debian / Ubuntu

```sh
sudo apt install python3-jinja2 \
    texlive-luatex texlive-latex-recommended texlive-fonts-recommended \
    fonts-font-awesome
```

`texlive-luatex` provides `luaotfload`, `texlive-latex-recommended` provides
`fontspec`, and `texlive-fonts-recommended` provides Charter. You do not need
`texlive-fonts-extra`.

### Other systems

Install a full TeX Live (<https://tug.org/texlive/>), MacTeX or MiKTeX, then
install Font Awesome 4.7 with your system's font manager. With an upstream TeX
Live that is missing packages:

```sh
tlmgr install fontspec luaotfload psnfss charter
```

### About `tlmgr` on Debian / Ubuntu

The `tlmgr` shipped by Debian always runs in "user mode". It will fail with
`tlmgr: user mode not initialized` until you run `tlmgr init-usertree` as your
normal user (not with `sudo`, which points it at `/root/texmf`). Even then,
Debian recommends against it: user-mode packages are installed into
`~/texmf` and override the system ones. Use `apt` as above, or install
upstream TeX Live. See `/usr/share/doc/texlive-base/README.tlmgr-on-Debian.md`.

## Troubleshooting

| Message                                                        | Fix                                                                 |
| -------------------------------------------------------------- | ------------------------------------------------------------------- |
| `lualatex not found on PATH`                                   | Install TeX Live with LuaLaTeX (`texlive-luatex` on Debian/Ubuntu). |
| `File 'fontspec.sty' not found`                                | Install `fontspec` (`texlive-latex-recommended`).                   |
| `luaotfload ... not found`                                     | Install `luaotfload` (`texlive-luatex`).                            |
| `I can't find file 'bchr8t'` or `Font T1/bch/... not loadable` | Install Charter (`texlive-fonts-recommended`).                      |
| `The font "FontAwesome" cannot be found`                       | Install Font Awesome 4.7, then check `fc-list \| grep -i awesome`.  |
| `Missing Python dependency: jinja2`                            | `pip install -r scripts/cv/requirements.txt`.                       |

## What the JSON drives

- **Header:** `basics` (name, label, email, location; `location.address` is shown
  if set, otherwise `city, region`). Only the profiles listed
  in `CONTACT_NETWORKS` in `build_cv.py` are shown.
- **Links:** links are not colored in the PDF; each one gets a small grey
  external-link mark after its text (header contacts do not). An entry can carry
  `links: [{text, url}]`; the first occurrence of each `text` in the entry
  becomes a link. For work, grouped into Research Experience and Industry
  Experience by `category` (`research` or `industry`; anything else counts as
  industry), that covers the position, each highlight, and each
  `topics` entry (`{title, highlights}`, shown as a bold title with bullets)
  Research entries also print `summary` after the position (for example the
  supervisor); industry entries do not print it, so text only there is not shown.
  Locations are printed in italics on the right of each entry's subtitle line.
  Education links its highlights. A project's `url` links its name. `links`
  still apply to the summary, and a link whose text appears in neither the
  name nor the summary is printed after the name.
- **Projects:** grouped into subsections by `category` (`music`, `machine-learning`,
  or `systems`, see `PROJECT_GROUPS` in `build_cv.py`). An unknown category stops the build.
- **Publications:** `url` links the title, `venueUrl` links the venue, and
  `authors` is optional. Names matching `SELF_NAMES` in `build_cv.py` are underlined.
- **Achievements:** `awards` entries are grouped by `category`: `funding`
  (Funding and Grants), `award` (Awards), or `honor` (Other Honors, also the
  default).
- **Skills:** `skills`, followed by a `Languages` row built from `languages`.
- **References:** `references` entries with `name`, `reference` (affiliation),
  `email` and `url`.
- **Hiding entries from the PDF only:** `education` and `awards` entries with
  `"hideInPdf": true` are left out of the PDF. The website still shows them.
