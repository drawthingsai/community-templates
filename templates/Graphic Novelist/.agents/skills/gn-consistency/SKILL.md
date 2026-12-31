---
name: gn-consistency
description: Check a graphic novel episode's page prompts against the cast, clothes, places, and story rules, and write a report. Use when the user asks to check or review an episode or its prompts, or wonders whether the characters stay the same from page to page.
---

# Graphic novel consistency check

Two passes. The script `tools/gn.py` compares the exact parts: cast, clothing, and place
text, panel labels, and balloons. You do the judgment pass, one page at a time: does any
panel contradict a character fact or a story rule?

EP below means the episode folder, for example `stories/the-last-lamp/ep1`. Run every
command from the project folder.

## Rules

- In this skill, write only `EP/check/pNN.review.txt` (NN is the page number with two
  digits). Do not edit prompts or story files. You report problems; the user decides the fixes.
- One page at a time, in the order the script gives.
- If a command prints ERROR, show it to the user and stop.

## Step 1: the judgment pass

Repeat until the script says ALL PAGES REVIEWED.

1. Run:

   ```bash
   python3 tools/gn.py review-next EP
   ```

2. It prints the facts for each character on the page, their clothing, the story rules, and
   the panel lines. Read each panel and compare it with the facts. Look only for real
   contradictions:
   - hair, eyes, skin, height, or build that differs from the facts,
   - an item that a fact says is always there, described as missing,
   - clothing that differs from the clothing lines,
   - a character in the panel who is not in the facts,
   - anything that breaks a story rule.

   Do not report wording you would change, the mood, or the story. Do not invent facts. A
   detail that a panel simply does not mention is not a problem.

3. Write the file it names. Write exactly `OK` if nothing contradicts. Otherwise write one
   line per problem and nothing else:

   `ISSUE | <panel label> | <name> | <what the panel says, and what the fact says>`

   Example:

   `ISSUE | Bottom panel | Odile | panel says her spectacles are off; the rules say she always wears them`

4. Run:

   ```bash
   python3 tools/gn.py review-save EP N
   ```

   - SAVED: go back to step 1.
   - FIX: rewrite the same file in the right format and run it again.

## Step 2: the report

```bash
python3 tools/gn.py check EP
```

It compares every prompt with the story files, adds your reviews, and writes
`EP/check/report.md`. Then tell the user in a few lines:

- how many pages are fine and how many have problems,
- the most serious problems, at most three, each in one line with its page and panel,
- where the report is.

Offer to fix them, and stop. If the user agrees, fix a panel problem by correcting
`EP/work/pNN.panels.txt` and running `python3 tools/gn.py save EP N`. When the report says a
prompt no longer matches the story files, running `save` for that page is enough. A saved
page is reviewed again the next time this skill runs. When everything is fine, offer
`gn-render`.
