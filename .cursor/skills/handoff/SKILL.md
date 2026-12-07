---
name: handoff
description: Write a handoff of the current task to its own file in docs/handoffs/ and print it, so a new chat can continue the thread. Use when the user says "handoff" or "hand off", is moving to a new chat, or a thread is ending.
---

# Handoff

Write for a reader with no memory of this chat: full paths, exact names, no
"as discussed". Report the end state, not a chronological story.

## Steps

1. **Find the previous handoff.** List `docs/handoffs/`; the newest file by name is the previous link. None yet: the thread starts here.
2. **Gather the end state.** `git branch --show-current`, `git log --oneline -1`, `git status --short`, and the last check run in this chat.
3. **Write a new file**, `docs/handoffs/<YYYY-MM-DD>-<topic>.md`, `<topic>`
   in kebab-case naming the task. If the name exists, add `-2`, `-3`.
   Done when every section below that has content is filled.
4. **Print the same text** in one fenced `markdown` block, for the user to paste into the new chat.
5. **Leave the file uncommitted** and say so: committing it needs the
   user's permission, like any other change.

## The archive

- One handoff, one file. Never edit or delete an earlier handoff: each is the record of its chat. A correction goes in the next handoff, under **Decisions**, naming the file it corrects.
- Each file links its predecessor, so the thread reads back from the newest.
- File names sort by date, so the newest is the last listed.

## Template

```markdown
# Handoff — <task> (<YYYY-MM-DD>)

Previous: `docs/handoffs/<file>.md` (or "none: the thread starts here")

- **Goal**: one line, plus what "done" means
- **State**: branch, last commit, pushed or not
- **User constraints**: instructions or preferences from this chat that are not in the rules
- **Decisions**: the choice, its date and a one-line reason; the spec or plan entry that records it
- **Rejected approaches**: what was tried or ruled out, and why, so it is not retried
- **Files changed**: every path, one line each (added, edited or deleted, plus a short note); mark uncommitted files
- **Key locations**: path:line the next step will open first
- **Verification**: commands run, pass or fail; what is still unverified
- **Next step**: the single first action
- **Open issues**: bugs, risks and questions for the user; label guesses "assumption"
```

## Rules

- One line per item. Omit empty sections. A long section keeps only what the
  next step needs; **Files changed** is the exception and lists every path.
- No code, logs or project rules: the new chat loads the rules itself. Point
  to specs, plans and memory instead of copying them.
- Quote an exact error message or identifier only if the next step needs it.
- Scratch files outside the repo do not survive: name the repo file that holds
  their result, or say the result is lost.
