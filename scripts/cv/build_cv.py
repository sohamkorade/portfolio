#!/usr/bin/env python3
"""Build the CV PDF from assets/json/resume.json.

Renders cv.tex.j2 with Jinja2, compiles it with lualatex in a
temporary directory, and writes the result to the path given by --out.

Usage:
    python3 build_cv.py --out PATH

Requirements (Python, LuaLaTeX, fonts) are listed in README.md.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from jinja2 import Environment, FileSystemLoader
except ImportError:
    sys.exit("Missing Python dependency: jinja2 (pip install -r requirements.txt). "
             "See README.md.")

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
    "\u03c1": r"$\rho$",   # Greek rho; Charter has no Greek
}


def tex_escape(value):
    """Escape a string so it is safe to place in LaTeX text mode."""
    if value is None:
        return ""
    out = []
    for ch in str(value):
        if ch in LATEX_SPECIAL:
            out.append(LATEX_SPECIAL[ch])
        elif ch == "+":
            out.append(r"\textplus{}")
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
    """Join author names as 'A, B, and C' and underline the CV owner's name."""
    names = []
    for author in authors or []:
        escaped = tex_escape(author)
        names.append(rf"\underline{{{escaped}}}" if author in SELF_NAMES else escaped)
    if len(names) <= 2:
        return " and ".join(names)
    return ", ".join(names[:-1]) + ", and " + names[-1]


def linkify_tex(text, links=None):
    """Escape text for LaTeX, turning each link's text into a \\cvlink."""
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
        out.append(rf"\cvlink{{{url_escape(link['url'])}}}{{{tex_escape(text[start:end])}}}")
        pos = end
    out.append(tex_escape(text[pos:]))
    return "".join(out)


# FontAwesome 4.7 code points (hex) for the header contacts, keyed by lowercase
# network name. "location" and "email" are used for the non-profile contacts.
ICONS = {
    "location": "F041",
    "email": "F003",
    "github": "F09B",
    "personal website": "F015",
}

# Profile networks (lowercase) shown in the PDF header; all others are skipped.
CONTACT_NETWORKS = {"github", "personal website"}


# (category value in resume.json "work", section heading), in display order.
# Entries with any other category, or none, are listed under Industry Experience.
WORK_GROUPS = [
    ("research", "Research Experience"),
    ("industry", "Industry Experience"),
]

# (category value in resume.json "projects", subsection heading), in display order.
PROJECT_GROUPS = [
    ("music", "Music, Audio & Music Information Retrieval"),
    ("machine-learning", "Machine Learning & Data Visualisation"),
    ("systems", "Systems, Algorithms & Software Engineering"),
]

# (category value in resume.json "awards", group heading), in display order.
ACHIEVEMENT_GROUPS = [
    ("funding", "Funding and Grants"),
    ("award", "Awards"),
    ("honor", "Other Honors"),
]


def short_url(url):
    """'https://www.github.com/me/' -> 'github.com/me'."""
    for prefix in ("https://", "http://"):
        if url.startswith(prefix):
            url = url[len(prefix):]
    if url.startswith("www."):
        url = url[4:]
    return url.rstrip("/")


def group_work(entries):
    """Split work entries into Research and Industry sections, newest start date first."""
    groups = []
    for key, title in WORK_GROUPS:
        if key == "industry":
            selected = [w for w in entries if w.get("category") != "research"]
        else:
            selected = [w for w in entries if w.get("category") == key]
        selected.sort(key=lambda w: w.get("startDate", ""), reverse=True)
        if selected:
            groups.append({"title": title, "entries": selected})
    return groups


def group_projects(projects):
    """Group projects by their 'category', keeping the order in resume.json."""
    known = {key for key, _ in PROJECT_GROUPS}
    unknown = {p.get("category") for p in projects} - known
    if unknown:
        sys.exit(f"Unknown project category {sorted(map(str, unknown))} in resume.json; "
                 f"expected one of {sorted(known)}.")
    groups = []
    for key, title in PROJECT_GROUPS:
        entries = [p for p in projects if p.get("category") == key]
        if entries:
            groups.append({"title": title, "entries": entries})
    return groups


def group_achievements(awards):
    """Group awards by their 'category' (default: honor), newest first, skipping empty groups."""
    known = {key for key, _ in ACHIEVEMENT_GROUPS}
    groups = []
    for key, title in ACHIEVEMENT_GROUPS:
        entries = [a for a in awards
                   if a.get("category", "honor") == key
                   or (key == "honor" and a.get("category") not in known)]
        entries.sort(key=lambda a: a.get("date", ""), reverse=True)
        if entries:
            groups.append({"title": title, "entries": entries})
    return groups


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
        return f"{s} - {e}"
    return s or e


def pdf_visible(items):
    """Drop entries marked "hideInPdf": true. The website still shows them."""
    return [item for item in items if not item.get("hideInPdf")]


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
    place = location.get("address") or ", ".join(
        x for x in [location.get("city"), location.get("region")] if x)

    contacts = []
    if place:
        contacts.append({"icon": ICONS["location"], "url": "", "label": place})
    if basics.get("email"):
        contacts.append({"icon": ICONS["email"], "url": f"mailto:{basics['email']}",
                         "label": basics["email"]})
    for profile in basics.get("profiles", []):
        network = profile.get("network", "").lower()
        if profile.get("url") and network in CONTACT_NETWORKS:
            contacts.append({"icon": ICONS[network], "url": profile["url"],
                             "label": short_url(profile["url"])})

    work = with_dates(pdf_visible(data.get("work", [])),
                      lambda w: fmt_range(w.get("startDate", ""), w.get("endDate", "")))
    education = with_dates(pdf_visible(data.get("education", [])),
                           lambda e: fmt_range(e.get("startDate", ""), e.get("endDate", "")))
    volunteer = with_dates(data.get("volunteer", []),
                           lambda v: fmt_range(v.get("startDate", ""), v.get("endDate", "")))
    publications = with_dates(
        sorted(data.get("publications", []), key=lambda p: p.get("releaseDate", ""), reverse=True),
        lambda p: fmt_month(p.get("releaseDate", "")))
    talks = with_dates(
        sorted(pdf_visible(data.get("talks", [])), key=lambda t: t.get("date", ""), reverse=True),
        lambda t: fmt_month(t.get("date", "")))
    awards = with_dates(pdf_visible(data.get("awards", [])),
                        lambda a: fmt_month(a.get("date", "")))

    # Spoken languages are listed as the last skills row, like the model CV.
    skills = list(data.get("skills", []))
    spoken = [f"{l['language']} ({l['fluency']})" if l.get("fluency") else l["language"]
              for l in data.get("languages", [])]
    if spoken:
        skills.append({"name": "Languages", "keywords": spoken})

    return {
        "name": basics.get("name", ""),
        "role": basics.get("label", ""),
        "summary": basics.get("summary", ""),
        "contacts": contacts,
        "education": education,
        "work_groups": group_work(work),
        "publications": publications,
        "talks": talks,
        "achievement_groups": group_achievements(awards),
        "project_groups": group_projects(data.get("projects", [])),
        "volunteer": volunteer,
        "skills": skills,
        "interests": data.get("interests", []),
        "references": data.get("references", []),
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
    if shutil.which("lualatex") is None:
        sys.exit("lualatex not found on PATH. Install TeX Live with LuaLaTeX; "
                 "see README.md.")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        (tmp_dir / "cv.tex").write_text(tex_source, encoding="utf-8")
        # Two passes so hyperref and page references settle.
        for _ in range(2):
            proc = subprocess.run(
                ["lualatex", "-interaction=nonstopmode", "-halt-on-error", "cv.tex"],
                cwd=tmp_dir, capture_output=True, text=True)
            if proc.returncode != 0:
                log_path = tmp_dir / "cv.log"
                log = log_path.read_text(errors="replace") if log_path.exists() else proc.stdout
                print("\n".join(log.splitlines()[-40:]), file=sys.stderr)
                sys.exit("lualatex failed; see the log tail above. A missing package "
                         "or font is the usual cause: see README.md.")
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
