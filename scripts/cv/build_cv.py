#!/usr/bin/env python3
"""Build the CV PDF from assets/json/resume.json.

Renders scripts/cv/cv.tex.j2 with Jinja2, compiles it with pdflatex in a
temporary directory, and writes the result to assets/pdf/cv.pdf.

Usage (from the repo root):
    python3 scripts/cv/build_cv.py --out PATH

Requires: python3 with jinja2, and pdflatex (TeX Live).
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "assets" / "json" / "resume.json"
TEMPLATE_DIR = Path(__file__).resolve().parent
TEMPLATE_NAME = "cv.tex.j2"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

LATEX_SPECIAL = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}

# Characters that pdfLaTeX cannot typeset with the fonts used here.
LATEX_UNICODE = {
    "\u2013": "--",        # en dash
    "\u2014": "---",       # em dash
    "\u2019": "'",         # right single quote
    "\u2018": "`",         # left single quote
    "\u201c": "``",        # left double quote
    "\u201d": "''",        # right double quote
    "\u00a0": "~",         # non-breaking space
    "\u2022": r"\textbullet{}",
    "\u20b9": "INR~",       # rupee sign
    "\u2070": r"$^{0}$",
    "\u00b9": r"$^{1}$",
    "\u00b2": r"$^{2}$",
    "\u00b3": r"$^{3}$",
    "\u2074": r"$^{4}$",
    "\u2075": r"$^{5}$",
    "\u2076": r"$^{6}$",
    "\u2077": r"$^{7}$",
    "\u2078": r"$^{8}$",
    "\u2079": r"$^{9}$",
}


def tex_escape(value):
    """Escape a string so it is safe to place in LaTeX text mode."""
    if value is None:
        return ""
    out = []
    for ch in str(value):
        if ch in LATEX_SPECIAL:
            out.append(LATEX_SPECIAL[ch])
        elif ch in LATEX_UNICODE:
            out.append(LATEX_UNICODE[ch])
        else:
            out.append(ch)
    return "".join(out)


def url_escape(value):
    """Escape only what hyperref needs inside \\href URLs."""
    if value is None:
        return ""
    return str(value).replace("%", r"\%").replace("#", r"\#")


# Name variants that belong to the CV owner (mirrors scholar.last_name and
# scholar.first_name in _config.yml, which the website uses to highlight them).
SELF_NAMES = {"Soham Korade", "Soham G. Korade"}


def authors_tex(authors):
    """Join author names as 'A, B, and C' and bold the CV owner's name."""
    names = []
    for author in authors or []:
        escaped = tex_escape(author)
        names.append(rf"\textbf{{{escaped}}}" if author in SELF_NAMES else escaped)
    if len(names) <= 2:
        return " and ".join(names)
    return ", ".join(names[:-1]) + ", and " + names[-1]


def linkify_tex(text, links=None):
    """Escape text for LaTeX, turning each link's text into an \\href."""
    text = text or ""
    spans = []
    for link in links or []:
        label = link.get("text")
        if label and label in text:
            start = text.index(label)
            spans.append((start, start + len(label), link))
    out, pos = [], 0
    for start, end, link in sorted(spans, key=lambda s: s[0]):
        if start < pos:
            continue
        out.append(tex_escape(text[pos:start]))
        out.append(rf"\href{{{url_escape(link['url'])}}}{{{tex_escape(text[start:end])}}}")
        pos = end
    out.append(tex_escape(text[pos:]))
    return "".join(out)


def fmt_month(value):
    """'2026-09' -> 'Sep. 2026'; '2026' -> '2026'; '' -> ''."""
    if not value:
        return ""
    parts = value.split("-")
    if len(parts) >= 2 and parts[1].isdigit():
        return f"{MONTHS[int(parts[1]) - 1]} {parts[0]}"
    return value


def fmt_range(start, end, open_ended_is_present=True):
    """Format a date range. An empty end date means 'Present' when requested."""
    s = fmt_month(start)
    if end:
        e = fmt_month(end)
    elif open_ended_is_present and start:
        e = "Present"
    else:
        e = ""
    if s and e and e != s:
        return f"{s} -- {e}"
    return s or e


def with_dates(items, dates_fn):
    out = []
    for item in items:
        entry = dict(item)
        entry["dates"] = dates_fn(item)
        out.append(entry)
    return out


def build_context(data):
    basics = data["basics"]
    location = basics.get("location", {})
    place = ", ".join(x for x in [location.get("city"), location.get("region")] if x)

    contacts = []
    if basics.get("email"):
        contacts.append((f"mailto:{basics['email']}", basics["email"]))
    for profile in basics.get("profiles", []):
        if profile.get("url"):
            contacts.append((profile["url"], profile["network"]))

    work = with_dates(data.get("work", []),
                      lambda w: fmt_range(w.get("startDate", ""), w.get("endDate", "")))
    education = with_dates(data.get("education", []),
                           lambda e: fmt_range(e.get("startDate", ""), e.get("endDate", "")))
    volunteer = with_dates(data.get("volunteer", []),
                           lambda v: fmt_range(v.get("startDate", ""), "", False))
    publications = with_dates(
        sorted(data.get("publications", []), key=lambda p: p.get("releaseDate", ""), reverse=True),
        lambda p: fmt_month(p.get("releaseDate", "")))
    talks = with_dates(
        sorted(data.get("talks", []), key=lambda t: t.get("date", ""), reverse=True),
        lambda t: fmt_month(t.get("date", "")))
    awards = with_dates(data.get("awards", []),
                        lambda a: fmt_month(a.get("date", "")))

    return {
        "name": basics.get("name", ""),
        "role": basics.get("label", ""),
        "place": place,
        "summary": basics.get("summary", ""),
        "contacts": contacts,
        "education": education,
        "work": work,
        "publications": publications,
        "talks": talks,
        "awards": awards,
        "projects": data.get("projects", []),
        "volunteer": volunteer,
        "skills": data.get("skills", []),
        "interests": data.get("interests", []),
        "languages": data.get("languages", []),
    }


def render_tex(context):
    # LaTeX-friendly delimiters so braces in LaTeX never clash with Jinja.
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        block_start_string="<%",
        block_end_string="%>",
        variable_start_string="<<",
        variable_end_string=">>",
        comment_start_string="<#",
        comment_end_string="#>",
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
    )
    env.filters["tex"] = tex_escape
    env.filters["url"] = url_escape
    env.filters["authors"] = authors_tex
    env.filters["linkify"] = linkify_tex
    return env.get_template(TEMPLATE_NAME).render(**context)


def compile_pdf(tex_source, out):
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        (tmp_dir / "cv.tex").write_text(tex_source, encoding="utf-8")
        # Two passes so hyperref and page references settle.
        for _ in range(2):
            proc = subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "cv.tex"],
                cwd=tmp_dir, capture_output=True, text=True)
            if proc.returncode != 0:
                log_path = tmp_dir / "cv.log"
                log = log_path.read_text(errors="replace") if log_path.exists() else proc.stdout
                print("\n".join(log.splitlines()[-40:]), file=sys.stderr)
                sys.exit("pdflatex failed; see the log tail above.")
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(tmp_dir / "cv.pdf", out)


def main():
    parser = argparse.ArgumentParser(description="Build the CV PDF from resume.json.")
    parser.add_argument("--out", type=Path, required=True,
                        help="path to write the PDF to")
    args = parser.parse_args()
    out = args.out.expanduser().resolve()

    data = json.loads(DATA.read_text(encoding="utf-8"))
    tex_source = render_tex(build_context(data))
    compile_pdf(tex_source, out)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
