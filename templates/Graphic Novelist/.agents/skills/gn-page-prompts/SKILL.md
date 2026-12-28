---
name: gn-page-prompts
description: Turn the page scripts in a graphic novel episode.md into image prompts, one page at a time, and collect the dialogue for lettering. Use when the user asks to write, make, or continue the page prompts for an episode.
---

# Graphic novel page prompts

You write ONE thing: the panel lines for one page at a time. The script `tools/gn.py`
does everything else. It pastes the cast and clothing text word for word, adds the blank
speech balloons, and checks your work. Never write a full prompt yourself.

EP below means the episode folder, for example `stories/the-last-lamp/ep1`. Run every
command from the project folder. If `episode.md` does not exist yet, use `gn-story` first.

## Rules

- In this skill, write only `EP/work/pNN.panels.txt` (NN is the page number with two
  digits). Do not edit `gn.py`, the story files, or anything in `prompts/`.
- Work on one page at a time, in the order the script gives.
- Do not change the story. The script for each panel says what happens. You only describe
  it as a picture.
- If a command prints ERROR, show it to the user and stop. If it says the story files have
  gaps, go back to `gn-story`, step 4.

## The loop

Repeat these steps until the script says ALL PAGES DONE.

1. Run:

   ```bash
   python3 tools/gn.py next EP
   ```

2. Read what it prints: the file to write, the panel labels, who is on the page (with the
   exact words to use for each character), the place, and the script.

3. Write the file it names. One line per panel label, in the order given, and nothing else
   in the file. Each line is:

   `<label>: <2 to 4 sentences>`

   - Sentence 1: the shot, always with a camera angle (eye level, low angle, from above).
     Count the characters in the panel before you name the shot: one is a single shot, two
     is a two-shot, three is a three-shot, four or more is a group shot.
   - Sentences 2 and 3: who is where (on the left, in the center, on the right) and what
     they do. Show feelings with the face and body: eyes wide, arms crossed, leaning in.
     The first time a character appears in a panel, write their name, a comma, then the
     exact words the script gave, for example `Bram, the lanky baker with red curls,`.
   - Last sentence: where the light comes from and what it falls on.

   For a `Composition` line, add one more sentence at the end with the mood of the moment,
   for example "The mood is hushed and hopeful."

   Never write dialogue, quote marks, balloons, captions, text, signs, or style and medium
   words such as painting, illustration, photo, or style.

4. Run:

   ```bash
   python3 tools/gn.py save EP N
   ```

   - SAVED: go back to step 1.
   - FIX: read every line, rewrite the same file to fix them all, and run save again.
   - SKIPPED: that page is left for the user after three tries. Go back to step 1.

If the user asked for only some pages, stop after those.

## When all pages are done

```bash
python3 tools/gn.py lettering EP
python3 tools/gn.py status EP
```

Tell the user, in a few lines, how many page prompts are ready, any page marked NEEDS THE
USER and what was wrong with it, and that `EP/out/lettering.md` holds the dialogue. Offer
the check (`gn-consistency`) next. Do not start renders unless the user asks.

To try a skipped page again, rewrite its panels file and run `save`. To rewrite a finished
page, run `python3 tools/gn.py reset EP N`, then start the loop again.

## Example of a good panels file (a three-panel page)

```text
Top panel: a wide single shot from a low angle across the foggy quay. Odile, the lamplighter with the silver braid, stands on the left with one hand on a mooring post, staring up at the dark headland with her mouth slightly open. Soft gold from a street lantern falls on her shoulders while the rest of the quay fades into blue-grey fog.
Middle panel: a medium two-shot at eye level. Bram, the lanky baker with red curls, runs out of the fog on the right with a lit lantern swinging from each hand, his eyes wide with worry. Wick, the little lantern robot, trots at his heels on the left, leaning forward to keep up. The swinging lanterns throw warm light up onto his face and across the wet cobbles.
Bottom panel: a tight single close-up from slightly below. Odile, the lamplighter with the silver braid, fills the center, pushing up her brass spectacles with one finger, her jaw set and her eyes narrowed. Warm lantern light glints on the lenses and catches the edge of her braid.
```
