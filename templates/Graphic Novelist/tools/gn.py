#!/usr/bin/env python3
"""gn.py: helper for the Graphic Novelist project (Python 3.9+, standard library only).

The assistant writes the story files and, one page at a time, the panel lines. This
script does everything that has to be exact: it copies the cast and clothing text word
for word, adds the blank speech balloons, checks the pages, and runs draw-things-cli.

Folders
  stories/STORY/            cast.md, wardrobe.md, locations.md, rules.md, styles.txt, render.conf
  stories/STORY/EPISODE/    episode.md (the page scripts), and what this script makes:
     work/pNN.panels.txt    panel lines, written by the assistant
     prompts/pNN.txt        finished page prompts, with no style line
     check/                 report.md and pNN.review.txt
     out/lettering.md       all the dialogue, by page and panel
     renders/STYLE/pNN-K.png  images (NN is the page, K the take), and renders.csv

Commands, run from the project folder (EP is the episode folder)
  check-story EP            find gaps in the story files before any prompt is written
  status EP                 what is done and what is left
  next EP                   brief for the next page that needs panel lines
  save EP N                 check work/pNN.panels.txt and build prompts/pNN.txt
  reset EP N                start page N again; its old images move to an "old" folder
  lettering EP              write out/lettering.md
  check EP                  compare every prompt with the story files; writes check/report.md
  review-next EP            brief for the next page to review
  review-save EP N          check the format of check/pNN.review.txt
  render EP --style NAME [--seeds N] [--pages 1,3-5] [--size WxH]
            [--dry-run] [--estimate] [--download]
  render-status EP          images made and failed so far
"""
import csv
import json
import os
import random
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime

LAYOUTS = {
    "title": ("A full-page graphic novel title page: one single full-bleed illustration with no panel "
              "borders and no gutters. The upper third of the page is left as clear, empty space for a "
              "title to be added later. There is no text, lettering, logo or signage anywhere in the image.",
              ["Composition"]),
    "1": ("A full-page graphic novel splash page: one single full-bleed panel with no gutters.",
          ["Composition"]),
    "2": ("A two-panel graphic novel page, laid out as two stacked horizontal panels with thin white gutters.",
          ["Top panel", "Bottom panel"]),
    "3": ("A three-panel graphic novel page, laid out as three stacked horizontal panels with thin white gutters.",
          ["Top panel", "Middle panel", "Bottom panel"]),
    "4": ("A four-panel graphic novel page, laid out as a wide top panel, two side-by-side panels in the "
          "middle row, and a wide bottom panel, with thin white gutters.",
          ["Top panel", "Middle-left panel", "Middle-right panel", "Bottom panel"]),
}
ALL_LABELS = ["Composition", "Top panel", "Middle panel", "Middle-left panel", "Middle-right panel", "Bottom panel"]
SCRIPT_ADDS_THESE = {
    r"\bballoons?\b|\bspeech bubbles?\b": "leave balloons out; the script adds them",
    r"\bcaptions?\b": "leave captions out; the script adds them",
    r"\blettering\b|\btext\b|\bwords\b": "no text in panel lines",
}
NEVER_IN_PANELS = {
    r"\bstyle\b|\billustration\b|\bpainting\b|\bpainterly\b|\bphoto\b|\bphotograph":
        "no style or medium words; the style is added at render time",
    r"\bnude\b|\bnaked\b|\btopless\b|\bundress|\bsex\b|\bsexual": "keep intimacy implied, not shown",
}
MAX_TRIES = 3


# ---------------------------------------------------------------- helpers
def die(msg):
    print("ERROR: " + msg)
    sys.exit(1)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def ep_dir(arg):
    p = os.path.normpath(os.path.expanduser(arg))
    if not os.path.isdir(p):
        die("episode folder not found: %s (run this from the project folder)" % p)
    return p


def command(ep, name, *rest):
    """The command line to show for the next step; quoted, since folder names can have spaces."""
    return " ".join(["python3 tools/gn.py", name, shlex.quote(ep)] + [str(r) for r in rest])


def find_story_file(ep, name):
    """A file in the episode folder wins over the same file in the story folder."""
    for d in (ep, os.path.dirname(os.path.abspath(ep))):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None


def sections(text):
    """Split '## key' sections. Returns a list of (key, body_lines)."""
    out, key, body = [], None, []
    for line in text.splitlines():
        if line.startswith("## "):
            if key is not None:
                out.append((key, body))
            key, body = line[3:].strip(), []
        elif key is not None:
            body.append(line)
    if key is not None:
        out.append((key, body))
    return out


def load_cast(ep):
    p = find_story_file(ep, "cast.md")
    if not p:
        die("cast.md not found in the episode folder or the story folder above it")
    cast = {}
    for name, body in sections(read(p)):
        c = {"tag": "", "facts": "", "block": ""}
        for line in body:
            m = re.match(r"^(tag|facts|block):\s*(.*)$", line.strip())
            if m:
                c[m.group(1)] = m.group(2).strip()
        cast[name] = c
    if not cast:
        die("cast.md has no '## Name' sections")
    return cast


def load_wardrobe(ep):
    p = find_story_file(ep, "wardrobe.md")
    sets = {}
    if not p:
        return sets
    for key, body in sections(read(p)):
        s = {}
        for line in body:
            m = re.match(r"^([^\s:]+)( tag)?:\s*(.*)$", line.strip())
            if m:
                s.setdefault(m.group(1), {})["tag" if m.group(2) else "line"] = m.group(3).strip()
        sets[key] = s
    return sets


def load_locations(ep):
    p = find_story_file(ep, "locations.md")
    if not p:
        return {}
    return {key: " ".join(l.strip() for l in body if l.strip()) for key, body in sections(read(p))}


def load_styles(ep):
    p = find_story_file(ep, "styles.txt")
    styles, name = [], None
    for line in read(p).splitlines() if p else []:
        s = line.strip()
        if s.startswith("#"):
            name = s.lstrip("# ").strip()
        elif s.startswith("Style:") and name:
            styles.append((name, s))
            name = None
    return styles


def load_conf(ep):
    p = find_story_file(ep, "render.conf")
    conf = {"BACKEND": "auto", "MODEL": "", "SIZE": "", "STEPS": "", "CFG": "", "CONFIG_FILE": "",
            "REMOTE_HOST": "", "REMOTE_PORT": "", "REMOTE_TLS": "yes", "CLI": "draw-things-cli"}
    for line in read(p).splitlines() if p else []:
        line = re.split(r"(?:^|\s)#", line, maxsplit=1)[0].strip()
        if "=" in line:
            k, v = line.split("=", 1)
            if v.strip():
                conf[k.strip().upper()] = v.strip()
    conf["_dir"] = os.path.dirname(p) if p else ep
    return conf


def parse_episode(ep):
    p = os.path.join(ep, "episode.md")
    if not os.path.exists(p):
        die("episode.md not found in " + ep)
    text = read(p)
    meta = {"title": os.path.basename(ep), "size": ""}
    m = re.search(r"^# (.+)$", text, re.M)
    if m:
        meta["title"] = m.group(1).strip()
    m = re.search(r"^size:\s*(\S+)", text, re.M)
    if m:
        meta["size"] = m.group(1)
    pages = []
    for head, body in sections(text):
        m = re.match(r"Page (\d+)\s*[-:\u2013\u2014]\s*(.*)$", head)
        if not m:
            die("episode.md: '## %s' should look like '## Page 1 - Title'" % head)
        pg = {"num": int(m.group(1)), "title": m.group(2).strip(), "layout": "", "cast": [],
              "wardrobe": "", "location": "", "panels": []}
        cur = None
        for line in body:
            s = line.strip()
            if not s:
                continue
            km = re.match(r"^(layout|cast|wardrobe|location):\s*(.*)$", s)
            if km:
                k, v = km.group(1), km.group(2).strip()
                pg[k] = [x.strip() for x in v.split(",") if x.strip()] if k == "cast" else v
                continue
            lm = re.match(r"^\**(%s)\**:\**\s*(.*)$" % "|".join(re.escape(l) for l in ALL_LABELS), s)
            if lm:
                cur = {"label": lm.group(1), "script": lm.group(2).strip(), "lines": []}
                pg["panels"].append(cur)
                continue
            dm = re.match(r"^-\s*([^\W\d_][\w' -]*?)\s*(?:\((thought|off-panel|off panel|whisper)\))?\s*:\s*(.+)$", s)
            if dm and cur is not None:
                cur["lines"].append({"speaker": dm.group(1).strip(),
                                     "kind": (dm.group(2) or "speech").replace(" ", "-"),
                                     "text": dm.group(3).strip()})
                continue
            if cur is not None:
                cur["script"] += " " + s
        if pg["layout"] not in LAYOUTS:
            die("page %d: layout must be one of %s" % (pg["num"], ", ".join(LAYOUTS)))
        pages.append(pg)
    if not pages:
        die("episode.md has no '## Page 1 - Title' sections")
    return meta, pages


def find_page(pages, n):
    pg = next((p for p in pages if p["num"] == n), None)
    if not pg:
        die("no page %d in episode.md" % n)
    return pg


def page_file(ep, sub, n, ext):
    return os.path.join(ep, sub, "p%02d.%s" % (n, ext))


def names_in(text, names):
    return [n for n in names if re.search(r"\b%s\b" % re.escape(n), text)]


def is_caption(speaker):
    return speaker.lower() in ("caption", "narration", "narrator")


def balloon_groups(panel):
    """The dialogue under a panel, as {(speaker, kind): number of lines}, in order."""
    groups = {}
    for ln in panel["lines"]:
        kind = "caption" if is_caption(ln["speaker"]) else ln["kind"]
        groups[(ln["speaker"], kind)] = groups.get((ln["speaker"], kind), 0) + 1
    return groups


def balloon_sentences(panel, page_cast):
    out = []
    for (speaker, kind), n in balloon_groups(panel).items():
        num = {1: "one", 2: "two", 3: "three"}.get(n, str(n))
        s, floats, interiors = ("s", "float", "interiors") if n > 1 else ("", "floats", "interior")
        if kind == "caption":
            out.append("In a top corner %s exactly %s blank rectangular caption box%s, %s empty."
                       % ("sit" if n > 1 else "sits", num, "es" if n > 1 else "", interiors))
        elif kind == "off-panel" or speaker not in page_cast:
            out.append("From the edge of the panel %s exactly %s blank white speech balloon%s, %s pointing out of frame, %s empty."
                       % (floats, num, s, "their tails" if n > 1 else "its tail", interiors))
        elif kind == "thought":
            out.append("Beside %s %s exactly %s blank white thought balloon%s with a trail of small bubbles, %s empty."
                       % (speaker, floats, num, s, interiors))
        else:
            out.append("Above %s %s exactly %s blank white speech balloon%s, %s empty."
                       % (speaker, floats, num, s, interiors))
    return " ".join(out)


def load_state(ep):
    p = os.path.join(ep, "work", "state.json")
    return json.loads(read(p)) if os.path.exists(p) else {"attempts": {}, "skipped": []}


def save_state(ep, st):
    write(os.path.join(ep, "work", "state.json"), json.dumps(st, indent=1))


# ---------------------------------------------------------------- the story files
def story_problems(ep, pages, cast, wardrobe, locs):
    probs = []
    for name, c in cast.items():
        if len(name.split()) != 1:
            probs.append("cast.md: '%s' must be a one-word name; put a full name in the block" % name)
        if not c["block"].startswith(name + " "):
            probs.append("cast.md: %s needs a 'block:' line that starts with '%s '" % (name, name))
        if not c["tag"].startswith("the "):
            probs.append("cast.md: %s needs a 'tag:' line that starts with 'the '" % name)
    seen = set()
    for pg in pages:
        where = "page %d" % pg["num"]
        if pg["num"] in seen:
            probs.append("%s is in episode.md twice" % where)
        seen.add(pg["num"])
        for name in pg["cast"]:
            if name not in cast:
                probs.append("%s: %s is not in cast.md" % (where, name))
        if pg["wardrobe"]:
            outfit = wardrobe.get(pg["wardrobe"])
            if outfit is None:
                probs.append("%s: wardrobe '%s' is not in wardrobe.md" % (where, pg["wardrobe"]))
            else:
                for name in pg["cast"]:
                    line = outfit.get(name, {}).get("line", "")
                    if line.lower() != "none" and not line.startswith(name + " "):
                        probs.append("%s: wardrobe '%s' needs a line '%s: %s wears ...' (or '%s: none')"
                                     % (where, pg["wardrobe"], name, name, name))
        if pg["location"] and not locs.get(pg["location"]):
            probs.append("%s: location '%s' is not in locations.md" % (where, pg["location"]))
        want, got = LAYOUTS[pg["layout"]][1], [p["label"] for p in pg["panels"]]
        if got != want:
            probs.append("%s: layout %s needs these panels in order: %s (found: %s)"
                         % (where, pg["layout"], ", ".join(want), ", ".join(got) or "none"))
        for p in pg["panels"]:
            if not p["script"]:
                probs.append("%s, %s: say what happens in the panel" % (where, p["label"]))
            for name in names_in(p["script"], cast):
                if name not in pg["cast"]:
                    probs.append("%s, %s: %s is in the script but not on the page's cast line" % (where, p["label"], name))
            for ln in p["lines"]:
                if ln["speaker"] in cast and ln["speaker"] not in pg["cast"] and ln["kind"] != "off-panel":
                    probs.append("%s, %s: %s speaks but is not on the page's cast line; add them or mark the line (off-panel)"
                                 % (where, p["label"], ln["speaker"]))
    return probs


def load_all(ep, strict=True):
    meta, pages = parse_episode(ep)
    cast, wardrobe, locs = load_cast(ep), load_wardrobe(ep), load_locations(ep)
    if strict:
        probs = story_problems(ep, pages, cast, wardrobe, locs)
        if probs:
            die("the story files have gaps; run %s" % command(ep, "check-story"))
    return meta, pages, cast, wardrobe, locs


def cmd_check_story(ep):
    meta, pages, cast, wardrobe, locs = load_all(ep, strict=False)
    probs = story_problems(ep, pages, cast, wardrobe, locs)
    if not load_styles(ep):
        probs.append("styles.txt: add at least one style (a '# Name' line, then a 'Style: ...' line)")
    if probs:
        print("FIX these in the story files, then run check-story again:")
        for p in dict.fromkeys(probs):
            print("  - " + p)
        return
    print("STORY OK: %s, %d pages, cast: %s" % (meta["title"], len(pages), ", ".join(cast)))
    print("Next: " + command(ep, "next"))


def cmd_status(ep):
    meta, pages = parse_episode(ep)
    st = load_state(ep)
    print("Episode: %s, %d pages" % (meta["title"], len(pages)))
    for pg in pages:
        n = pg["num"]
        flags = ["panels" if os.path.exists(page_file(ep, "work", n, "panels.txt")) else "-",
                 "prompt" if os.path.exists(page_file(ep, "prompts", n, "txt")) else "-",
                 "reviewed" if os.path.exists(page_file(ep, "check", n, "review.txt")) else "-"]
        if str(n) in st["skipped"]:
            flags.append("NEEDS THE USER (%d failed saves)" % MAX_TRIES)
        print("  Page %d %-28s %s" % (n, pg["title"][:28], " | ".join(flags)))


# ---------------------------------------------------------------- page prompts
def cmd_next(ep):
    meta, pages, cast, wardrobe, locs = load_all(ep)
    st = load_state(ep)
    for pg in pages:
        n = pg["num"]
        if os.path.exists(page_file(ep, "prompts", n, "txt")) or str(n) in st["skipped"]:
            continue
        labels = LAYOUTS[pg["layout"]][1]
        outfit = wardrobe.get(pg["wardrobe"], {})
        os.makedirs(os.path.join(ep, "work"), exist_ok=True)
        print("PAGE %d - %s" % (n, pg["title"]))
        print("WRITE THIS FILE: " + page_file(ep, "work", n, "panels.txt"))
        print("It must have exactly %d line%s, in this order, each starting with its label:"
              % (len(labels), "" if len(labels) == 1 else "s"))
        for l in labels:
            print("  %s: ..." % l)
        print()
        print("WHO IS ON THIS PAGE (use these exact words the first time someone appears in a panel):")
        for name in pg["cast"]:
            print("  " + ("%s, %s %s" % (name, cast[name]["tag"], outfit.get(name, {}).get("tag", ""))).strip())
        if not pg["cast"]:
            print("  (nobody)")
        print()
        print("PLACE (for light and props only; do not copy it): " + (locs.get(pg["location"]) or "(none)"))
        print()
        print("THE SCRIPT FOR EACH PANEL:")
        for p in pg["panels"]:
            print("  %s: %s" % (p["label"], p["script"]))
            for ln in p["lines"]:
                kind = "caption" if is_caption(ln["speaker"]) else "%s, %s" % (ln["speaker"], ln["kind"])
                print("     (%s: a blank balloon or box is added for this)" % kind)
        print()
        print("HOW TO WRITE EACH LINE: the label, a colon, then 2 to 4 sentences: the shot and camera angle, who is where")
        print("(left, center, right) doing what, with feelings shown by face and body, then where the light falls.")
        print("Never write dialogue, quotes, balloons, captions, text, style or medium words.")
        print()
        print("When the file is written, run: " + command(ep, "save", n))
        return
    if st["skipped"]:
        print("ALL PAGES DONE except page(s) %s, left for the user after %d failed tries."
              % (", ".join(st["skipped"]), MAX_TRIES))
    else:
        print("ALL PAGES DONE.")
    print("Run: " + command(ep, "lettering"))


def check_panel_text(label, text, page_cast, cast):
    errs = []
    if re.search(r'["\u201c\u201d]', text):
        errs.append("%s: remove all double quote marks" % label)
    for pat, why in list(SCRIPT_ADDS_THESE.items()) + list(NEVER_IN_PANELS.items()):
        m = re.search(pat, text, re.I)
        if m:
            errs.append("%s: '%s' is not allowed (%s)" % (label, m.group(0), why))
    for n in names_in(text, cast):
        if n not in page_cast:
            errs.append("%s: %s is not on this page; only %s" % (label, n, ", ".join(page_cast) or "nobody"))
        elif not re.search(r"\b%s, the\b" % re.escape(n), text):
            errs.append("%s: write %s as '%s, %s' at least once" % (label, n, n, cast[n]["tag"]))
    if len(text) < 120:
        errs.append("%s: too short (%d characters); describe shot, people, action and light" % (label, len(text)))
    if len(text) > 1100:
        errs.append("%s: too long (%d characters); keep it to 2 to 4 sentences" % (label, len(text)))
    return errs


def page_head(pg, cast, wardrobe, locs):
    """Everything above the panel lines, copied word for word from the story files."""
    outfit = wardrobe.get(pg["wardrobe"], {})
    clothes = [outfit[n]["line"] for n in pg["cast"] if outfit.get(n, {}).get("line", "none").lower() != "none"]
    return {"layout": LAYOUTS[pg["layout"]][0],
            "chars": [cast[n]["block"] for n in pg["cast"]],
            "clothes": clothes,
            "setting": "Setting: " + locs[pg["location"]] if pg["location"] else ""}


def cmd_save(ep, n):
    meta, pages, cast, wardrobe, locs = load_all(ep)
    pg = find_page(pages, n)
    path = page_file(ep, "work", n, "panels.txt")
    if not os.path.exists(path):
        die("missing " + path)
    labels = LAYOUTS[pg["layout"]][1]
    lines = [l.strip() for l in read(path).splitlines() if l.strip()]
    errs, texts = [], []
    if len(lines) != len(labels):
        errs.append("the file has %d lines; it needs exactly %d (%s)" % (len(lines), len(labels), ", ".join(labels)))
    for i, label in enumerate(labels[:len(lines)]):
        line = lines[i].replace("**", "")
        if not line.startswith(label + ":"):
            errs.append("line %d must start with '%s:'" % (i + 1, label))
            continue
        body = line[len(label) + 1:].strip()
        errs += check_panel_text(label, body, pg["cast"], cast)
        texts.append((label, body))
    st, k = load_state(ep), str(n)
    if errs:
        st["attempts"][k] = st["attempts"].get(k, 0) + 1
        if st["attempts"][k] >= MAX_TRIES and k not in st["skipped"]:
            st["skipped"].append(k)
            save_state(ep, st)
            print("SKIPPED page %d after %d tries; it is left for the user. Last problems:" % (n, MAX_TRIES))
        else:
            save_state(ep, st)
            print("FIX these, rewrite %s, then run save again:" % path)
        for e in errs:
            print("  - " + e)
        return
    head = page_head(pg, cast, wardrobe, locs)
    parts = [head["layout"]]
    if head["chars"]:
        parts.append("\n".join(["Characters:"] + head["chars"]))
    if head["clothes"]:
        parts.append("\n".join(["Clothing:"] + head["clothes"]))
    if head["setting"]:
        parts.append(head["setting"])
    panels = {p["label"]: p for p in pg["panels"]}
    parts.append("\n".join(("%s: %s %s" % (label, body, balloon_sentences(panels[label], pg["cast"]))).rstrip()
                           for label, body in texts))
    write(page_file(ep, "prompts", n, "txt"), "\n\n".join(parts) + "\n")
    review = page_file(ep, "check", n, "review.txt")
    if os.path.exists(review):
        os.remove(review)  # it was about the previous version of this prompt
    st["attempts"].pop(k, None)
    if k in st["skipped"]:
        st["skipped"].remove(k)
    save_state(ep, st)
    print("SAVED page %d -> %s" % (n, page_file(ep, "prompts", n, "txt")))
    print("Next: " + command(ep, "next"))


def cmd_reset(ep, n):
    find_page(parse_episode(ep)[1], n)
    for path in (page_file(ep, "work", n, "panels.txt"), page_file(ep, "prompts", n, "txt"),
                 page_file(ep, "check", n, "review.txt")):
        if os.path.exists(path):
            os.remove(path)
    st, k = load_state(ep), str(n)
    st["attempts"].pop(k, None)
    if k in st["skipped"]:
        st["skipped"].remove(k)
    save_state(ep, st)
    moved, stamp = 0, datetime.now().strftime("%Y%m%d-%H%M%S")
    renders = os.path.join(ep, "renders")
    for style in sorted(os.listdir(renders)) if os.path.isdir(renders) else []:
        d = os.path.join(renders, style)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if re.match(r"p%02d-\d+\.png$" % n, f):
                os.makedirs(os.path.join(d, "old"), exist_ok=True)
                os.rename(os.path.join(d, f), os.path.join(d, "old", "%s-%s" % (stamp, f)))
                moved += 1
    print("RESET page %d; %d old image(s) moved to an 'old' folder" % (n, moved))
    print("Next: " + command(ep, "next"))


def prompt_files(ep):
    d = os.path.join(ep, "prompts")
    names = os.listdir(d) if os.path.isdir(d) else []
    return sorted((os.path.join(d, f) for f in names if re.match(r"p\d+\.txt$", f)), key=page_num)


def page_num(path):
    return int(re.search(r"p(\d+)", os.path.basename(path)).group(1))


def cmd_lettering(ep):
    meta, pages = parse_episode(ep)
    out = ["# Lettering: %s" % meta["title"], ""]
    for pg in pages:
        out.append("## Page %d - %s" % (pg["num"], pg["title"]))
        for p in pg["panels"]:
            for ln in p["lines"]:
                kind = "" if ln["kind"] == "speech" else " (%s)" % ln["kind"]
                out.append("- %s, %s%s: %s" % (p["label"], ln["speaker"], kind, ln["text"]))
        out.append("")
    path = os.path.join(ep, "out", "lettering.md")
    write(path, "\n".join(out))
    print("WROTE " + path)
    print("Next: " + command(ep, "check"))


# ---------------------------------------------------------------- checks
def parse_prompt(text):
    lines = text.strip().splitlines()
    d = {"layout": lines[0].strip() if lines else "", "chars": [], "clothes": [], "setting": "", "panels": []}
    mode = None
    for line in lines[1:]:
        s = line.strip()
        m = re.match(r"^(%s):\s*(.*)$" % "|".join(map(re.escape, ALL_LABELS)), s)
        if not s:
            mode = None
        elif s == "Characters:":
            mode = "chars"
        elif s == "Clothing:":
            mode = "clothes"
        elif s.startswith("Setting:"):
            d["setting"] = s
        elif m:
            d["panels"].append((m.group(1), m.group(2)))
        elif mode:
            d[mode].append(s)
    return d


def prompt_problems(text, pg, cast, wardrobe, locs):
    d, want, probs = parse_prompt(text), page_head(pg, cast, wardrobe, locs), []
    for key, what in (("layout", "the layout line"), ("chars", "Characters (cast.md)"),
                      ("clothes", "Clothing (wardrobe.md)"), ("setting", "Setting (locations.md)")):
        if d[key] != want[key]:
            probs.append("%s: no longer matches the story files; rebuild the page with save" % what)
    if [l for l, _ in d["panels"]] != LAYOUTS[pg["layout"]][1]:
        probs.append("panel labels do not match the layout")
    if '"' in "".join(b for _, b in d["panels"]):
        probs.append("a panel has double quote marks, which image models tend to draw as lettering")
    if re.search(r"^Style:", text, re.M):
        probs.append("has a Style line; the style is added at render time")
    panels = {p["label"]: p for p in pg["panels"]}
    for label, body in d["panels"]:
        for who in names_in(body, cast):
            if who not in pg["cast"]:
                probs.append("%s: names %s, who is not on this page" % (label, who))
        for pat, why in NEVER_IN_PANELS.items():
            m = re.search(pat, body, re.I)
            if m:
                probs.append("%s: '%s' (%s)" % (label, m.group(0), why))
        balloons = balloon_sentences(panels[label], pg["cast"]) if label in panels else ""
        if not body.endswith(balloons):
            probs.append("%s: its balloons do not match the dialogue in episode.md; rebuild the page with save" % label)
    return probs


def cmd_check(ep):
    meta, pages, cast, wardrobe, locs = load_all(ep)
    if not prompt_files(ep):
        die("no page prompts yet; run " + command(ep, "next"))
    report = ["# Check report: " + meta["title"], "", "Checked: " + datetime.now().strftime("%Y-%m-%d %H:%M"), ""]
    total = missing = reviewed = issues = 0
    for pg in pages:
        n, path = pg["num"], page_file(ep, "prompts", pg["num"], "txt")
        report.append("## Page %d - %s" % (n, pg["title"]))
        if not os.path.exists(path):
            missing += 1
            report += ["- No prompt yet.", ""]
            continue
        probs = prompt_problems(read(path), pg, cast, wardrobe, locs)
        total += len(probs)
        report += ["- " + p for p in probs] or ["- Matches the story files."]
        review = page_file(ep, "check", n, "review.txt")
        if os.path.exists(review):
            reviewed += 1
            found = [l.strip() for l in read(review).splitlines() if l.strip()]
            issues += 0 if found == ["OK"] else len(found)
            report += ["- Review: " + l for l in found]
        else:
            report.append("- Not reviewed yet.")
        report.append("")
    path = os.path.join(ep, "check", "report.md")
    write(path, "\n".join(report))
    print("WROTE %s: %d pages, %d mismatch(es), %d without a prompt, %d reviewed, %d review issue(s)"
          % (path, len(pages), total, missing, reviewed, issues))


def cmd_review_next(ep):
    meta, pages, cast, wardrobe, locs = load_all(ep)
    rules_path = find_story_file(ep, "rules.md")
    for pg in pages:
        n = pg["num"]
        if not os.path.exists(page_file(ep, "prompts", n, "txt")) or os.path.exists(page_file(ep, "check", n, "review.txt")):
            continue
        d = parse_prompt(read(page_file(ep, "prompts", n, "txt")))
        os.makedirs(os.path.join(ep, "check"), exist_ok=True)
        print("REVIEW PAGE %d - %s" % (n, pg["title"]))
        print("WRITE THIS FILE: " + page_file(ep, "check", n, "review.txt"))
        print()
        print("FACTS THAT MUST HOLD:")
        for who in pg["cast"]:
            print("  %s: %s" % (who, cast[who]["facts"] or cast[who]["block"]))
        for c in d["clothes"]:
            print("  Clothing: " + c)
        if rules_path:
            for l in read(rules_path).splitlines():
                if l.strip() and not l.startswith("#"):
                    print("  Rule: " + l.strip().lstrip("- "))
        print()
        print("PANELS TO CHECK:")
        for label, body in d["panels"]:
            print("  %s: %s" % (label, body))
        print()
        print("Write ONLY one of these:")
        print("  OK")
        print("or one line per problem, nothing else:")
        print("  ISSUE | <panel label> | <name> | <what is wrong and what the fact says>")
        print()
        print("Then run: " + command(ep, "review-save", n))
        return
    print("ALL PAGES REVIEWED.")
    print("Run: " + command(ep, "check"))


def cmd_review_save(ep, n):
    path = page_file(ep, "check", n, "review.txt")
    for p in (path, page_file(ep, "prompts", n, "txt")):
        if not os.path.exists(p):
            die("missing " + p)
    labels = [l for l, _ in parse_prompt(read(page_file(ep, "prompts", n, "txt")))["panels"]]
    lines = [l.strip() for l in read(path).splitlines() if l.strip()]
    errs = [] if lines else ["the file is empty; write OK or ISSUE lines"]
    for l in lines if lines != ["OK"] else []:
        parts = [p.strip() for p in l.split("|")]
        if len(parts) != 4 or parts[0] != "ISSUE":
            errs.append("bad line: %s" % l[:80])
        elif parts[1] not in labels:
            errs.append("'%s' is not a panel on this page (%s)" % (parts[1], ", ".join(labels)))
    if errs:
        print("FIX the review file, then run review-save again:")
        for e in errs:
            print("  - " + e)
        return
    print("SAVED review of page %d: %s" % (n, "OK" if lines == ["OK"] else "%d issue(s)" % len(lines)))
    print("Next: " + command(ep, "review-next"))


# ---------------------------------------------------------------- renders
def parse_pages_arg(s):
    out = set()
    for part in s.split(","):
        m = re.match(r"^\s*(\d+)(?:-(\d+))?\s*$", part)
        if not m:
            die("--pages takes numbers and ranges, such as 1,3-5")
        out.update(range(int(m.group(1)), int(m.group(2) or m.group(1)) + 1))
    return out


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "style"


def cli_command(conf, prompt_file, out_path, w, h, seed, download):
    cmd = [conf["CLI"], "generate", "--model", conf["MODEL"], "--prompt-file", prompt_file,
           "--width", str(w), "--height", str(h), "--seed", str(seed), "--disable-preview", "--output", out_path]
    if conf["CONFIG_FILE"]:
        cmd += ["--config-file", os.path.join(conf["_dir"], conf["CONFIG_FILE"])]
    if conf["STEPS"]:
        cmd += ["--steps", conf["STEPS"]]
    if conf["CFG"]:
        cmd += ["--cfg", conf["CFG"]]
    if conf["BACKEND"] == "cloud":
        cmd.append("--cloud-compute")
    elif conf["BACKEND"] == "local":
        cmd.append("--local")
    elif conf["BACKEND"] == "remote":
        cmd += ["--remote", "--remote-url", conf["REMOTE_HOST"]]
        if conf["REMOTE_PORT"]:
            cmd += ["--remote-port", conf["REMOTE_PORT"]]
        if conf["REMOTE_TLS"].lower() in ("no", "false", "off", "0"):
            cmd.append("--no-remote-tls")
    if not download:
        cmd.append("--no-download-missing")
    return cmd


def run_cli(cmd):
    """Run the CLI and wait. No timeout: embedded Python does not support one, and renders can be slow."""
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    except FileNotFoundError:
        die("%s is not available here" % cmd[0])
    return r.returncode, (r.stdout or "").strip()


def cmd_render(ep, args):
    opts, i = {"--seeds": "1"}, 0
    while i < len(args):
        a = args[i]
        if a in ("--dry-run", "--estimate", "--download"):
            opts[a] = True
        elif a in ("--style", "--seeds", "--pages", "--size") and i + 1 < len(args):
            i += 1
            opts[a] = args[i]
        else:
            die("unknown or incomplete render option " + a)
        i += 1
    conf, styles = load_conf(ep), load_styles(ep)
    conf["BACKEND"] = conf["BACKEND"].lower()
    if conf["BACKEND"] not in ("auto", "cloud", "local", "remote"):
        die("BACKEND in render.conf must be auto, cloud, local or remote")
    if conf["BACKEND"] == "remote" and not conf["REMOTE_HOST"]:
        die("set REMOTE_HOST in render.conf")
    if not conf["MODEL"]:
        die("set MODEL in render.conf (an exact id from: draw-things-cli models list)")
    listed = ", ".join(n for n, _ in styles)
    if "--style" not in opts:
        die("pick a style with --style. Styles: " + listed)
    hit = [s for s in styles if s[0].lower().startswith(opts["--style"].lower())]
    if len(hit) != 1:
        die("style '%s' matches %d styles. Styles: %s" % (opts["--style"], len(hit), listed))
    style_line, slug = hit[0][1], slugify(hit[0][0])
    if not re.match(r"^[1-9]\d*$", opts["--seeds"]):
        die("--seeds takes a whole number, 1 or more")
    seeds = int(opts["--seeds"])
    size = opts.get("--size") or parse_episode(ep)[0]["size"] or conf["SIZE"] or "832x1216"
    m = re.match(r"^(\d+)x(\d+)$", size.lower())
    if not m or int(m.group(1)) % 64 or int(m.group(2)) % 64:
        die("size must be WIDTHxHEIGHT in multiples of 64 (got %s)" % size)
    w, h = int(m.group(1)), int(m.group(2))
    files = prompt_files(ep)
    if "--pages" in opts:
        wanted = parse_pages_arg(opts["--pages"])
        files = [f for f in files if page_num(f) in wanted]
    if not files:
        die("no page prompts to render")

    renders = os.path.join(ep, "renders")
    outdir = os.path.join(renders, slug)
    jobs, there = [], 0
    for f in files:
        for k in range(1, seeds + 1):
            out_path = os.path.join(outdir, "p%02d-%d.png" % (page_num(f), k))
            if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
                there += 1
            else:
                jobs.append((f, page_num(f), k, out_path))
    print("RENDER %d image(s): pages %s, %d per page, %dx%d, style %s, backend %s, model %s; %d already there"
          % (len(jobs), ",".join(str(page_num(f)) for f in files), seeds, w, h, slug, conf["BACKEND"], conf["MODEL"], there))
    if "--dry-run" in opts or not jobs:
        return
    if "--estimate" in opts:
        f, n, k, out_path = jobs[0]
        code, out = run_cli(cli_command(conf, f, out_path, w, h, 1, False) + ["--estimate"])
        print("One image: " + out if code == 0 else "ESTIMATE FAILED (exit %s) %s" % (code, out[-400:]))
        return

    os.makedirs(outdir, exist_ok=True)
    csv_path = os.path.join(renders, "renders.csv")
    new_csv = not os.path.exists(csv_path)
    done = failed = in_a_row = 0
    with open(csv_path, "a", newline="", encoding="utf-8") as cf:
        wr = csv.writer(cf)
        if new_csv:
            wr.writerow(["time", "page", "take", "style", "seed", "size", "seconds", "status", "file"])
        for f, n, k, out_path in jobs:
            styled = os.path.join(outdir, "prompts", "p%02d.txt" % n)
            write(styled, style_line + "\n\n" + read(f))
            for attempt in (1, 2):
                seed = random.randint(0, 4294967295)
                print("%s page %d take %d try %d seed %d" % (datetime.now().strftime("%H:%M:%S"), n, k, attempt, seed), flush=True)
                t0 = time.time()
                code, out = run_cli(cli_command(conf, styled, out_path, w, h, seed, "--download" in opts))
                secs = int(time.time() - t0)
                ok = code == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 0
                if ok:
                    used = re.search(r"^Backend: (\S+)", out, re.M)
                    print("   ok in %ds%s -> %s" % (secs, " (%s)" % used.group(1) if used else "", out_path), flush=True)
                    break
                print("   FAILED (exit %s) %s" % (code, " / ".join(out.splitlines()[-6:])[:600]), flush=True)
            wr.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), n, k, slug, seed, "%dx%d" % (w, h), secs,
                         "ok" if ok else "failed", out_path if ok else ""])
            cf.flush()
            done, failed, in_a_row = (done + 1, failed, 0) if ok else (done, failed + 1, in_a_row + 1)
            if in_a_row and (done == 0 or in_a_row == 2):
                print("RENDER STOPPED: %d made, %d failed, %d not tried. Fix the problem above, then run the same command."
                      % (done, failed, len(jobs) - done - failed))
                sys.exit(1)
    print("RENDER FINISHED: %d made, %d failed, %d already there" % (done, failed, there))


def cmd_render_status(ep):
    csv_path = os.path.join(ep, "renders", "renders.csv")
    if not os.path.exists(csv_path):
        print("No renders yet.")
        return
    with open(csv_path, encoding="utf-8", newline="") as f:
        latest = {(r["style"], int(r["page"]), int(r["take"])): r for r in csv.DictReader(f)}
    for style in sorted({key[0] for key in latest}):
        rows = [r for key, r in sorted(latest.items()) if key[0] == style]
        ok = [r for r in rows if r["status"] == "ok"]
        print("%s: %d image(s) made" % (style, len(ok))
              + (", about %d seconds each" % (sum(int(r["seconds"]) for r in ok) // len(ok)) if ok else ""))
        for r in rows:
            if r["status"] != "ok":
                print("  failed: page %s take %s (%s)" % (r["page"], r["take"], r["time"]))


def main(argv):
    plain = {"check-story": cmd_check_story, "status": cmd_status, "next": cmd_next, "lettering": cmd_lettering,
             "check": cmd_check, "review-next": cmd_review_next, "render-status": cmd_render_status}
    paged = {"save": cmd_save, "reset": cmd_reset, "review-save": cmd_review_save}
    if len(argv) < 3 or argv[1] not in list(plain) + list(paged) + ["render"]:
        print(__doc__)
        return
    name, ep, rest = argv[1], ep_dir(argv[2]), argv[3:]
    if name in plain:
        plain[name](ep)
    elif name == "render":
        cmd_render(ep, rest)
    elif rest and rest[0].isdigit():
        paged[name](ep, int(rest[0]))
    else:
        die("%s needs a page number: %s" % (name, command(ep, name, "N")))


if __name__ == "__main__":
    main(sys.argv)
