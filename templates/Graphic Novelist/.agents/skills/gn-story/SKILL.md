---
name: gn-story
description: Turn a story idea into the files a graphic novel episode needs, which are the cast, clothes, places, story rules, art styles, and page scripts. Use when the user has an idea for a comic or graphic novel, wants to add or change a character, outfit, place, style, page, or episode, or asks for page scripts.
---

# Graphic novel story files

Write the story files that every later step reads. Run every command from the project
folder. EP means the episode folder, for example `stories/my-story/ep1`.

## 1. Agree on the story

Ask at most three short questions, and only about what the user has not said: who it is
about, what happens, and who will read it. Then propose, in a few lines:

- a title and a one-sentence story,
- two to four characters, each with a look that is easy to tell apart (hair, build, age,
  one bold item of clothing or color),
- a page list, one line per page. Suggest a title page and 4 to 8 story pages to start.

Write the files after the user agrees.

## 2. Write the story files

Make `stories/<story>/` and `stories/<story>/ep1/`. Use short lowercase folder names with
hyphens and no spaces. Read the files in `stories/the-last-lamp/` first and copy their
format exactly, because the script reads them line by line. Do not reuse their content.
Copy only `render.conf` as it is.

**cast.md**, one section per character:

```
## Odile
tag: the lamplighter with the silver braid
facts: woman in her sixties; long silver braid over her left shoulder; brass spectacles, always on
block: Odile is a short, sturdy woman in her sixties with deep brown skin and dark brown eyes. ...
```

- The heading is a one-word name. The tag starts with `the`. The block starts with the name.
- The block goes word for word into every prompt, so describe only what never changes: age,
  build, skin, hair, eyes, face, and marks. Use 2 to 4 plain sentences. Leave out clothes,
  mood, and backstory.

**wardrobe.md**, one section per set of outfits. Every character on a page needs a line in
that page's set. Write `Name: none` when there is nothing to describe:

```
## fog-night
Odile: Odile wears a long mustard-yellow oilcloth coat and tall black rubber boots.
Odile tag: in the mustard-yellow coat
```

**locations.md**, one section per place: 2 to 4 sentences on the place, its light, and a few
props. Add that there are no signs or lettering.

**rules.md**: a short list of things that must stay true, including who the readers are.

**styles.txt**: two or three art styles that fit the story, each a `# Name` line and then one
line that starts with `Style:`. Describe line, color, texture, and shadow. Do not name an
artist or a published work.

**render.conf**: copy it from the sample story unchanged.

## 3. Write the page scripts

`EP/episode.md` looks like this:

```
# My Story, Episode 1: The Title
size: 832x1216

## Page 0 - Title page
layout: title
cast: Odile, Bram
wardrobe: fog-night
location: harbor-front
Composition: what the picture shows.

## Page 1 - Lights Out
layout: 3
cast: Odile, Bram
wardrobe: fog-night
location: harbor-front
Top panel: what happens, in one or two plain sentences.
- Caption: "The night the great lamp died, the fog came in."
Middle panel: what happens.
- Bram: "The boats are still out there!"
Bottom panel: what happens.
- Odile (thought): "Then we need a light."
```

| layout | panel labels, in this order |
| --- | --- |
| `title` or `1` | Composition |
| `2` | Top panel, Bottom panel |
| `3` | Top panel, Middle panel, Bottom panel |
| `4` | Top panel, Middle-left panel, Middle-right panel, Bottom panel |

- One clear action per panel. Vary the layouts.
- `cast:` lists everyone who is seen on the page. More than four is hard for image models.
- One wardrobe set and one place per page. Start a new page to move somewhere else.
- Put dialogue under its panel, starting with `- Name:`. A name can be followed by
  `(thought)`, `(whisper)`, or `(off-panel)`. Keep it to two lines of dialogue per panel and
  about 15 words per line, so that the balloons stay small.

## 4. Check the files

```bash
python3 tools/gn.py check-story EP
```

If it prints FIX, correct every line it lists and run it again. When it prints STORY OK, show
the user the cast and the page list in a few lines, ask what they would change, and stop. The
next step is `gn-page-prompts`.

## Changes later

- New episode: make `ep2` beside `ep1` with only an `episode.md`. It uses the same story
  files. Add new outfits and places to them.
- Changed page script: after you edit `episode.md`, run `python3 tools/gn.py reset EP N` for
  that page. It clears the page's prompt and moves its old images to an `old` folder.
- Changed character, outfit, or place: run `python3 tools/gn.py check EP`. For each page it
  says no longer matches, run `python3 tools/gn.py save EP N` to rebuild the prompt. Images
  already made stay as they are until the user asks for new ones; then run `reset`.
