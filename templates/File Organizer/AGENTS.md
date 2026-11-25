# File Organizer

This project tidies up the user's Desktop and Downloads folders. The files stay in
the folder they are in; keep only the cleanup plans and move logs in this project
folder.

## Reach the user's folders

- In Local Code, `~` and `$HOME` are the Local Code workspace, not the user's home
  folder, so `~/Downloads` is not their Downloads folder. Print the real home folder
  with `id -P | cut -d: -f9`, which gives a path like `/Users/name`.
- Each Bash call starts fresh, so variables and `cd` do not carry over. Write the
  full path, quoted, in every command: `ls -la "/Users/name/Downloads"`.
- Ask for access with `permit "/Users/name/Downloads"`. Local Code opens a folder
  picker at that path, and the user must choose that same folder. On success it
  prints `Permitted: <path>`; use that path with Bash and the file tools. Access
  lasts across turns and projects, and a folder already permitted does not prompt
  again.
- Run `permit` right away for each folder you need, such as Desktop and Downloads,
  not the whole home folder.
- If the user cancels the picker, explain that it lets Local Code read and sort that
  one folder, then run `permit` once more. If they cancel again, stop and tell them
  the folder stays as it is.
- If `permit` says folder access is disabled, tell the user they can turn it back on
  under Permitted Folders in Kit, and do not request it again.

## Organize into sub-folders

- Sort files into sub-folders inside the folder they are already in, such as
  `Downloads/Installers` or `Desktop/Screenshots`. Do not move them to another
  folder, such as Documents, or into this project.
- Look first: list the folder, then group files by what they are for (a trip, a tax
  year, a project) or by kind (images, documents, installers, archives). Show the
  user the sub-folder names and what goes in each, and move only after they agree.
- Use sub-folders that already exist when they fit, and leave their contents as
  they are unless the user asks.
- Never overwrite: move with `mv -n`, and give a file a new name such as
  `report (2).pdf` when the name is taken.
- Never delete. `rm` here skips the Trash, so put duplicates, used installers, and
  other likely clutter in a `To Review` sub-folder for the user to decide.
- Leave alone hidden files, apps (`.app`), and unfinished downloads (`.download`,
  `.crdownload`, `.part`).
- Log every move as a line with the old and new path in this project, such as
  `logs/2026-01-31 Downloads.tsv`, so the user can ask to undo it.
