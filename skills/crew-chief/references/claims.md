# Item claims: one running session per row

`scripts/claim.py` records which session is working a row, so a second session cannot start the
same row while the first is still running. Its docstring has the full command reference.

## Why names are not enough

Step 2.1 used to find a row's owner from session titles, branch names, notes and the review log.
That fails when the owning session names no row (an overnight session titled by its batch, not its
rows) or sits outside this coordinator's family (`list_sessions` with `linked: true` shows only the
family). On 12/13/2026 a coordinator started a side session on three rows that such a session
already held: 19 commits and three review rounds. The new session replayed the same commits onto
main, and the first nearly rebased its own copy too. A claim names the row explicitly, from
whichever session made it.

## What each part does

| Who | When | Command | On refusal |
|---|---|---|---|
| Coordinator | step 2.1, before choosing a row | `claim.py check <row>` from the git root | skip the row; say which session holds it |
| Side session | before its first commit | `claim.py claim <row> --title "<its title>"` (the brief's line) | no commit; send the coordinator the output and wait |
| Coordinator | step 6 at landing, or when the user drops the row | `claim.py release <row> --said "<the user's words>"` | n/a |
| Any session outside a coordinator | before its first commit for a row | `claim.py claim <row> --title "<its title>"` | stop; ask the user which session continues |
| Review skill | before registering a round | `claim.py check <item>` | refuse to register |

A refusal is the user's to settle: they pick which session continues. Only their words move a claim
to a running session (`claim --take-over --said "<their words>"`, which records the words and the
session it took from). A session never takes over on its own judgement.

## Running, stopped and unknown holders

- **Running:** the Claude Code process the claim recorded (`CLAUDE_PID`) still exists with the same
  start time. It blocks.
- **Stopped:** that process is gone, or its id now belongs to another process. It does not block,
  but every claim, check and listing names its branch and worktree, because its work may be there,
  unlanded. Measure that branch (`git log <main>..<branch>`) before redoing the row.
- **Unknown:** the claim was made outside Claude Code, with no process to watch. It blocks until it
  is released.

A session that stays open after its row lands still holds the claim. That is why the coordinator
releases it at landing; a row reopened later then starts free.

## Where the file is

`<git common dir>/crew-chief-claims.jsonl`, append-only, written under
`crew-chief-claims.lock` beside it. Every worktree of the repository shares the git common dir, so
all sessions see one file, and nothing in it is ever committed. The latest record for an item wins.
A row and its parts are one row: a claim on `A415` blocks `A415-impl`, and the reverse.

## What it does not cover

- Sessions in another clone of the repository (a separate `.git`) see a different file.
- A session that commits without claiming is not stopped by the script; the claim is a rule the
  brief, the project's instruction file and the review skill's gate carry, not a git hook.
- Two sessions working different rows that touch the same files are step 2.3's concern (one writer
  per file set), not this file's.
