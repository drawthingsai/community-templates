---
name: gn-render
description: Render a graphic novel episode's page prompts as images in a chosen art style, starting with one test page, and report progress. Use when the user asks to render, draw, or generate the pages, wants another take or style, or asks how the renders are going.
---

# Graphic novel renders

`tools/gn.py` puts the chosen style at the top of each page prompt, runs `draw-things-cli`
once per image, skips images that already exist, tries a failed image twice, and logs every
seed. You start it, wait for it, and report.

EP below means the episode folder, for example `stories/the-last-lamp/ep1`. Run every
command from the project folder.

## Rules

- Use the style, takes, and pages the user gives. If they name no style, ask which one; the
  names are in the story's `styles.txt`. Render one take per page unless they ask for more.
- Run one render at a time.
- Never delete or overwrite an image.
- If a command prints ERROR, show it to the user and stop.

## 1. Show the plan

```bash
python3 tools/gn.py render EP --style STYLE --seeds N --dry-run
```

STYLE is the start of a style name, in quotes if it has a space, for example `--style ink`.
Add `--pages 1-3` or `--pages 0,4` for some pages only. The line it prints has the number of
images, their size, the backend, and the model. Tell the user the number of images, the
style, and where they are made:

- `auto`: the app decides. It uses Draw Things cloud compute when the user is signed in and
  the model is available there, and this device otherwise.
- `cloud`, `local`, or `remote`: always that one.

To switch, set `BACKEND=` in the story's `render.conf` when the user asks.

## 2. One test page

```bash
python3 tools/gn.py render EP --style STYLE --seeds 1 --pages FIRST
```

FIRST is the lowest page number in the plan. Run it as one `bash` call with
`refresh_sec: 120`, and wait with `bash_wait` at the same interval. An image can take
minutes, and rendering on this device unloads a local text model while it works, so do not
check more often, start anything else, or restart it.

When it prints `ok`, show the user the image in your reply. If you can view images, first
compare it with the page script and the cast, and say what differs. Then ask whether to
render the rest. Do not start a full run without a yes.

## 3. The full run

```bash
python3 tools/gn.py render EP --style STYLE --seeds N
```

Use the same `--pages` as in the plan, if any. Run it the same way: one `bash` call,
`refresh_sec: 120`, then `bash_wait`. The command works through every image and ends by
itself. Do not add `&` or `nohup`; the run has to stay in the foreground.

If it is interrupted, run the same command again. Finished images are kept and skipped.

## 4. Report

When it prints RENDER FINISHED, show the user the pages in order, or the first few of a long
run, and say:

- where they are: `EP/renders/<style>/pNN-K.png`, NN is the page and K the take,
- which pages failed, if any,
- that the balloons are blank on purpose, and the words are in `EP/out/lettering.md`.

For progress so far, run `python3 tools/gn.py render-status EP`.

## Changes

- Another take: raise `--seeds`. With `--seeds 3`, takes 2 and 3 are added to take 1.
- Another style: run the plan again with the new style. Each style has its own folder.
- A page that looks wrong: decide with the user whether the panel lines or the page script
  need the change, run `python3 tools/gn.py reset EP N`, and write the page again with
  `gn-page-prompts`. Its old images move to an `old` folder.
- Another model or size: change `MODEL=` or `SIZE=` in `render.conf`; a `size:` line in
  `episode.md` wins over `SIZE=`. Choose a model with the `use-draw-things-cli` skill and
  use its exact ID.

## If something goes wrong

- **Missing model files:** the model is not on this device. Say that the download can be
  many gigabytes, and ask first. With a yes, add `--download` to the same command.
- **Not enough balance for cloud compute:** say so. The user can top up with the **Add funds**
  button that appears, render fewer pages, use a smaller size, or switch to `BACKEND=local`.
  To say how large one image is, add `--estimate` to the command; it prints compute units and renders nothing.
  Do not quote prices in currency.
- **Remote server not reached:** check `REMOTE_HOST=` and `REMOTE_PORT=` with the user, and
  that the server is turned on in Draw Things on that computer.
- **RENDER STOPPED:** the script stops when the first image fails, or two in a row, so that
  the same error is not repeated for every page. Fix the cause, then run the same command.
