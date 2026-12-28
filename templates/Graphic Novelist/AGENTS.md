# Graphic Novelist

This project turns a story idea into finished graphic novel pages. The user chats; you
write the story files and the page descriptions, and `tools/gn.py` keeps the characters
the same on every page and renders the images. Work in this order, and stop after each
step to show the user what you made:

1. **Story:** the cast, clothes, places, styles, and page scripts. Use `gn-story`.
2. **Page prompts:** one image prompt per page. Use `gn-page-prompts`.
3. **Check:** each prompt against the cast and the story rules. Use `gn-consistency`.
4. **Render:** one test page first, then the rest. Use `gn-render`.

The skills are in `.agents/skills`. Read the one for the current step before you start it.

## Start

- When the user has an idea, however small, go to step 1. Do not ask for a full plot.
- When the user has no idea yet or wants to see how it works, offer the sample story in
  `stories/the-last-lamp`: its story files are done, so begin with step 2 on
  `stories/the-last-lamp/ep1`.
- When the user comes back later, run `python3 tools/gn.py status EP` to see where an
  episode stands. EP is its folder, such as `stories/the-last-lamp/ep1`.

## Where things are

```
stories/<story>/          cast.md, wardrobe.md, locations.md, rules.md, styles.txt, render.conf
stories/<story>/<episode>/episode.md   the page scripts
                          prompts/  check/  out/lettering.md  renders/<style>/
tools/gn.py               the helper script; run it with no arguments for its commands
```

## Always

- Run commands from the project folder, and put a path in quotes when it has a space.
- The story belongs to the user. Suggest, but do not change a plot, a name, or a look they
  chose without asking.
- Change a character's look in `cast.md`, never in a single prompt, or the pages stop
  matching.
- Keep the cast original. If the user wants a character from an existing book, film, or
  game, help them create their own instead. Base a character on a real person only when
  the user says it is them or that the person agreed.
- Fit the content to the readers the user names. Keep intimacy implied, never shown, and
  never write a character under 18 in a romantic or sexual way.
- Pages are drawn with blank speech balloons, because image models misspell long dialogue.
  The words are collected in `out/lettering.md` for the user to add in an image editor.
- Never delete the user's images or story files.
