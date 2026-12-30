# Changelog

## Unreleased

- **Brief: an open question no longer stops the whole row in away mode** (12/30/2026). The brief told
  a side session to record its question with a recommendation and stop. It now also records what would
  make the recommendation wrong, and goes on with the parts that don't depend on the answer. Changed:
  `skills/crew-chief/references/brief.md`.
  User experience: before, one question could end a side session's night; after, it stops only when
  nothing independent is left, and the question is quicker to answer in the morning. Likelihood:
  uncertain (not measured). Token cost: about 20 tokens more in each away-mode brief. Tests: none
  added; this is wording in a template.

- **build_slot: a waiting run names the run it waits for** (12/28/2026). A waiter said "all 1 slot(s)
  busy" and its place in the line, so its log did not show what held it up. The line now adds
  `(running: <label> since HH:MM)` and is printed again when another run takes the slot. The names
  are read without locking, so asking can never keep a slot from the next waiter.
  User experience: before, a queued session looked stuck unless someone ran `build_slot.py status`;
  after, its own log says what it waits for. Likelihood: Probable (every time) for a run that waits.
  Token cost: about 15 tokens per line, one more line for each run that goes first. Tests: 1 added.

- **build_slot: each record says which code the run was for** (12/28/2026). The waits record held
  times and outcomes but nothing about the code, so "was this run out of date when it started?" and
  "did we already test exactly this?" could only be estimated from transcripts. Each record now has
  `code_dir` and a fingerprint of the checkout when the run asked, started and ended (`code_ask`,
  `code_start`, `code_end`): a hash of every file git would commit, uncommitted and new files
  included, Markdown and ignored files left out. `build_slot.py waits` adds `code=`, and
  `changed-while-waiting` or `changed-while-running` when they differ. It reads through a temporary
  index and object folder, so the repository is never written to, and it never stops or fails a run:
  outside git, or past 10 seconds, the value is null and `code_unread` says why. New option `--code
  DIR` for a wrapper script whose command does not name its project.
  User experience: no change to how builds run (under 0.2 s for each reading, measured on a
  2,392-file project); a later report can count wasted runs instead of estimating them. Likelihood:
  n/a (a measurement, not a defect). Token cost: none; no text in SKILL.md, a brief or a script's
  normal output. Tests: 8 added.

- **Brief: use a project's shared simulators, and delete your own** (12/27/2026). The brief told
  every side session to use one simulator named after itself and to shut it down at READY. Nothing
  told it to delete the simulator, so each one stayed on the disk after its session ended. The
  brief now has the coordinator copy the project's shared-simulator rule in place of that paragraph
  when the project has one, and otherwise has the side session delete its own simulator once its
  work has landed or was dropped. Changed: `skills/crew-chief/references/brief.md`.
  User experience: before, the disk filled a few gigabytes per session and someone had to work out
  which simulators were safe to delete; after, a project with shared simulators gets no new ones,
  and in any other project they go when the work does. Likelihood: Probable (every time) for a
  project whose side sessions test on simulators, measured in a consuming project on 12/26/2026
  (five leftover simulators, 29 GB). Token cost: about 60 tokens more in each brief, no new step or
  wake. Tests: none added; this is wording in a template.

- **break_check: a trial or check that never ran is not a catch** (12/20/2026). A consuming
  project's side session built each `--trial` as a quoted prefix with `-only-testing:…/<test>()`
  appended unquoted; `/bin/sh` failed on the `(` with exit 2 in 5 of 5 controls, and break_check
  read every non-zero exit as the break being caught. The full `--check` runs did run and fail
  correctly, so no landed result was wrong, but the trial gave no evidence. Changes, all in
  `scripts/break_check.py`:
  - Every command given (`--build`, `--trial`, `--check`) is parsed with `sh -n` first; one the
    shell cannot parse is refused with exit 2 before the break is applied, the way a bad `--patch`
    already is. Nothing changes and no attempt is recorded.
  - Exit 126 or 127 (the shell could not start the command) is `not-run`, at any step. A build
    command that was not found was counted as a malformed break against the budget; it is not now.
  - A positive signal when there is one: a command that gives xcodebuild an absolute
    `-resultBundlePath` is a catch only if that bundle was written by this run and records at least
    one failed test (read with `xcresulttool get test-results summary`). No new bundle (including an
    older one left at the path, which xcodebuild will not overwrite), zero tests run, or no failed
    test is `not-run`. Zero tests with exit 0 is `not-run`, not `passed-broken`. An unreadable
    bundle falls back to the exit code and says so.
  - Records name their evidence: `<step>_evidence` is `"result bundle"` or `"exit code"`, and
    `<step>_bundle` holds the path and counts. The result values are unchanged (`not-run` already
    meant "nothing tested; not a catch and not counted against the budget"), so `status` and the
    budget read old and new records alike; the final line now names why a run was not run, and a
    catch judged by exit code alone says so.
  - The brief tells side sessions to quote each argument whole and to give each xcodebuild trial
    and check its own absolute `-resultBundlePath`.
  User experience: before, a negative control whose trial never ran printed "caught", and a session
  or coordinator reading only the result line took a fast test's proof that did not exist; after, a
  command the shell cannot parse is stopped before the build with the quoting to use, and one that
  never ran its tests says "not-run" and why, so a "caught" means a test failed. Likelihood: Likely
  (reproduced in 5 of 5 controls on 12/20/2026, in a consuming project's side session) for the
  quoting route; Rare, mine, reasoned, for a command not found or a run with zero tests. Token cost:
  slightly higher, about 70 tokens in each side session's brief and one stderr line per step that
  has a bundle; a refused command saves a wasted build and a rerun. Tests: 10 new in
  `BreakCheckTests` (27 in the class); a negative control that put back the old script failed all
  10.

- **Item claims: one running session per row** (12/13/2026). New `scripts/claim.py` (`claim`,
  `check`, `release`, `who`) keeps one append-only file in the repository's git common dir, so every
  worktree sees the same claims and nothing is committed. A claim records the session, its title,
  worktree and branch, and the Claude Code process with its start time; the holder blocks while
  that process runs, and a stopped holder only gets its branch named. Step 2.1 runs `claim.py check`
  before choosing a row, the brief has a side session claim its row before its first commit (a new
  `BRIEF_REQUIRED` line), and step 6 releases the claim at landing on the user's words. A row and
  its parts are one row (`A415` and `A415-impl`). Only the user's words move a claim to a running
  session (`--take-over --said`). `references/claims.md` has the detail. *Why:* a coordinator
  started a side session on three rows that a session outside its family already held, with 19
  commits and three review rounds; titles and branches named none of the rows, so step 2.1 saw no
  owner, and the second session replayed the same commits. User experience: before, a second
  session duplicated or raced the first and the user found out only by asking; after, the second
  session stops before its first commit and names the holder, and the user picks which continues.
  Token cost: higher by about one short command per row (two lines of output), against a duplicated
  session's whole run. Tests: `tests/test_claim.py` (12), including the replayed collision; a
  negative control that made every holder non-blocking failed 6 of them.

- **Coordinator wake-ups cost less, with nothing added for the user** (12/10/2026). Measured over
  the week 12/03 to 12/10/2026 (6,087M tokens in all), coordinator sessions used 1,765M: wake-ups
  339M (5.6% of the week), timer firings and other task notifications 236M (3.9%), messages from
  side sessions 501M (8.2%). The session report's "32.9% wake-ups" counted side sessions' own runs,
  which also begin with the "Linked sessions now" reminder. Changes:
  - **One notice per READY note.** A side session whose coordinator is the session that started it
    ends its turn with the READY path as the first line of its last message and sends no
    SendMessage; the app's turn-end notice carries it. Before, every READY note woke the
    coordinator twice (97 pairs in the week; the second notice cost 86M). After a coordinator
    hand-off, or when told of another coordinator, the side session still sends it by SendMessage.
    Questions always go by SendMessage. `measure_ready.py brief` checks the new wording.
  - **No message that only acknowledges.** Step 4's "Hold what can wait" now holds
    acknowledgements of reports and READY notes, and sends "your coordinator is now" at once. About
    one in three non-READY wakes followed a coordinator message the side session did not need.
  - **A timer firing reads in one step.** Step 4a makes `timer_check.py --fired`, `list_sessions`
    and `get_usage` parallel calls in one message, then writes the run-state file and starts the next
    timer in one more. Firings took a median of 5 steps; the same checks now take 2.
  - **carry-on 0.2.1+ (85569a0):** the break-even line counts the successor's takeover (about 10
    times the baseline) plus the outgoing hand-off (about 25 steps at full context). Step 8 says so
    and, for a side session's next round, counts the takeover alone.
  - **Coordinator hand-off defaults unchanged** (500,000 and 850,000). Replayed at 250k they saved
    1.3% of the week in raw tokens, nothing cache-weighted, and added 14 hand-offs. `config.md`
    records the measurement.
  User experience: nothing new to click or answer; timer firings finish about 15 to 25 seconds
  sooner, and a prompt typed to a coordinator waits behind fewer wake turns. Token cost: lower,
  estimated 140M to 235M a week (2.3% to 3.9%), reasoned from the week's step counts; after-figure
  pending a comparable run's `/session-report`.

- **Decisions first.** Before its first edit, a side session scans its brief, what it reads first,
  its files and the tests that cover them for decisions the user will have to make (a landed
  assertion encoding the behaviour the row changes, open behaviour, a scope edge, a product or
  wording choice). It sends them to the coordinator as one numbered list with a recommendation each,
  or "none found", and goes on with the parts no decision blocks. The coordinator answers what is
  already decided and asks the rest as one batch: a list and one "Take every recommendation?"
  question in present mode, one morning-file block in away mode. A decision found later is marked
  "found mid-run" in the READY note. Builders had ended PARTIAL on decisions found mid-run, asked
  one at a time near the end (second insights report, 12/09/2026). `BRIEF_REQUIRED` gains three
  lines, so a brief built before this change fails the brief check.
- **Provisional, kept apart.** A part blocked on a decision other than a product or wording choice
  is built with the recommended answer as its own provisional patch, made in a scratch worktree on
  top of the main patch; neither the main patch nor the worktree carries it. The READY note lists
  it with the decision it waits on, `measure_ready.py check` checks it like the Patch row, and the
  coordinator lands it only on the user's answer for that decision, dropping it on any other.
  The user's choice for blocked parts (12/09/2026).
- **No coordinator marker in a side-session title.** Before every start or card, the coordinator
  checks the title against the literal words of `coordinator_title_pattern` (for the default,
  "Crew-Chief"; case, hyphens and spaces ignored). A side-session title that contains them is
  replaced with the next title from `session_title_pattern`, and the start's line says so. Only a
  coordinator, a successor coordinator included, carries the marker. A `session_title_pattern` that
  itself contains the marker stops side-session starts until the user changes one of the patterns,
  and step 0 says so. A hand-typed worker title carried the marker on 12/09/2026, and the user, who
  finds coordinators in the sidebar by that word, could no longer tell them from workers. The
  user's decision (12/10/2026): keep "Crew-Chief" as the marker and enforce it in the skill.
  The brief template now calls `session_title_pattern` the side-session title pattern, not the
  coordinator's.

## 1.0.3 (12/09/2026)

Released 12/09/2026. Six changes the user decided by card on 12/09/2026, from the friction an
insights report traced in earlier runs (checked against `64bcc4f`). No counted test run covers this
release: the user tagged it directly ("tag it v1.0.3"), and the last counted run, run 6, confirmed
1.0.1.

- **A disk short of space gets a freeable list (C1).** `machine_gate.py freeable` lists, read-only,
  what could be freed, with sizes and the command that would free each: kept worktrees of archived
  sessions, build and DerivedData folders of landed or archived rows, subfolders of a DerivedData
  folder, simulators Xcode marks unavailable, and Time Machine local snapshots. It deletes nothing.
  When the load watch finds a disk short, a standby is held on the disk gate, or a side session's
  gate fails on a disk, the coordinator asks the user once which to free and gives them the commands
  for the items they name (`references/builds.md`, "A disk short of space"). One run lost about 3
  hours to a disk gate while freeable space sat unlisted (E42).
- **A `preflight` config key (C2).** Checks a side session runs on its own change before its first
  build or test of round 1, printed word for word as the brief's "Before round 1" step and answered
  in the READY note's Checks section. `measure_ready.py brief --config` fails a brief that lacks one.
  Round-one compiles kept failing on errors a read before the first build catches (E51).
- **Commit, compare, then push (C3).** Every landing relay has the side session commit, run
  `measure_ready.py commit-check <worktree> --patch <patch>...`, and push only when the commit's
  tree equals the recorded patches applied on its parent. A difference (a pre-commit hook's edit, for
  example) holds the push and goes to the user with the extra diff; a standing approval never covers
  it. The check works in a temporary index and writes nothing.
- **A chunked row's start offers a standing landing approval (C4).** Pre-filled with the row, the
  chunk range and the paths, for the user to accept, edit or skip; only the user's own answer is
  recorded, and every covered landing is still measured, relayed and committed by the side session.
  The user declined an autonomous lander: commits stay on the user's word.
- **An empty patch fails the READY check (C5).** `measure_ready.py check` fails a 0-byte patch or one
  with no `diff --git` section; the brief has the side session paste `git diff --stat` and
  `git status --short` in the note first, and write the Patch row as "none" rather than an empty
  file.
- **Live state before acting on a named session, row or release (C6).** Step 4 reads it
  (`list_sessions`, the run-state file, git, the remote) and says first if the thing is already
  done. A request had asked to promote a session already promoted.

The brief template gained three fixed lines (the commit-check push rule, the `git diff --stat` step,
"never an empty file"); `BRIEF_REQUIRED` carries them, so a brief built before this change fails
`measure_ready.py brief` and is patched by message as `references/brief.md` describes.

## 1.0.2 (12/07/2026)

Released 12/07/2026. Built in a copy of `c09c0a2` on 12/06/2026. No counted test run covers this release: the release gate was waived (the last counted run, run 6, confirmed 1.0.1).

**Renamed: Orchestrator is now Crew Chief.** The name "orchestrator" is already used by another
Claude Code skill, so the skill is now `crew-chief`: command `/crew-chief`, folder `skills/crew-chief/`,
suggestion hook `hooks/suggest_crew_chief.py`, display name "Crew Chief". It was briefly named
`session-herder` on 12/06/2026 (unreleased); that name keeps working too. Dated history (`revisits/`,
`references/history.md`, entries below) keeps the old name. Kept working under the earlier names:
- the project config: `scripts/find_config.py` (new) reads `.claude/crew-chief.json` or
  `.crew-chief.json`, and in the same folder falls back to the `session-herder` and then the
  `orchestrator` names, saying so. Outside the home folder it stops at the project's git root (a
  worktree's is its main checkout's, and only when that checkout contains the worktree), and it skips,
  naming it, a link, or a file someone else could change: owned by another user, or it or a folder
  up to the project writable by others (two security reviews, 12/06/2026);
- the suggestion hook reads `CREW_CHIEF_SKILL_DIR`, then `SESSION_HERDER_SKILL_DIR` and
  `ORCHESTRATOR_SKILL_DIR`, then `~/.claude/skills/crew-chief` and the earlier names' folders, and
  stays quiet on a prompt starting with `/session-herder` or `/orchestrator`;
- build slots keep the lock folder default `~/.claude/orchestrator-locks`, so runs under any of the
  names share the same slots.
The README's Install section says how to move an existing install.

**Fixed: run 6's known issues in 1.0.1 (W-2 to W-5).**
- The file watch no longer reads FAIL `outside` on a worktree's untracked `.claude/` files (W-2).
  `measure_ready.py overlap` leaves them out by default and counts them on an INFO line; a tracked
  file under `.claude/` still counts, and `--no-default-ignore` counts the untracked ones too.
  `discard-check` keeps no such default, since it guards against losing work.
- Build slots keep two runs of one kind apart (W-3). `build_slot.py run --kind macos-test` (and
  `break_check.py --kind`, passed to every step): at most one run of a kind holds a slot at once,
  however many slots there are. The check and the record happen under one lock, so two runs that
  start together cannot both pass. The brief asks every run for its kind; `status` shows it.
- A Likelihood cell may cite another row's rating by naming it (W-4, the user's choice of option a):
  `per A858`, `same as W-3 and W-4`, `rated in CX-1` pass, and each citation is listed for the
  coordinator to check; "per those rows" names no row and still fails. Step 5's "record nothing on
  a FAIL" stays as it was.
- The timer text says to start the wait as a tracked background command, never with `&` (W-5).

**New.**
- Coordinator titles (the user's decisions, 12/06/2026): a config key `coordinator_title_pattern`,
  default `"{project} Crew-Chief R{n}"`, titles the coordinating session at step 0 with one more
  than the highest number in use, so a successor coordinator takes the next number. The skill still
  calls itself Crew Chief, and the status line still reads `Crew Chief: on`; the pattern decides
  only titles. Titles already given are not renamed.
- `measure_ready.py check` warns when the worktree, against the note's Base, removes a test
  definition or adds a skip marker (config `test_patterns`; Swift, Python and JavaScript defaults).
  A WARN, never a FAIL on its own; step 5 asks the side session why and records the answer.
- `measure_ready.py trial-merge <worktree> --ref <remote>/<main>` merges the row's work (uncommitted
  changes included) onto the remote's main with `git merge-tree`, in a temporary index and object
  folder, and names any conflicting file. Step 7 runs it before asking for a landing and again
  before relaying one; a standing approval requires it clean.
- Side sessions are watched with `notify_when_idle` (step 3): one notice when a side session ends a
  turn with nothing queued or exits. Address it by its `ListAgents` name; the timer stays the
  backstop.
- An optional compaction hook (`hooks/compaction_state.py`, PreCompact and SessionStart `compact`):
  it tells the summary what to keep and puts the run-state or checkpoint file back into context when
  a compaction ends. It acts only in a session that wrote the file (a Write or Edit tool call, or a
  Bash write: `>`, `>>`, `tee`, `cp` or `mv` into it) and owns it, so a session watching someone
  else's run gets nothing; the restored text is marked as a record, not instructions, between
  markers carrying a random value per call, and any marker-shaped line in the file is quoted, so
  the file cannot close the block early (two security reviews, 12/06/2026). Idea from ravenseat.
- A break-even line on hand-off decisions, advice only (the user's request, 12/06/2026): carry-on's
  report says after how many replies a fresh session pays back its takeover, and with
  `--replies-left` what starting fresh would save or cost. Step 8 and the coordinator hand-off card
  quote it with its limits (context growth left out; cached re-reads not measured); the hand-off
  points still decide. Needs the carry-on copy synced to the carry-on commit that adds it.
- A startup-size line at takeover: the baseline's largest `get_usage` parts, in step 0's message,
  the run-state file and every READY note, with the user's lever when fixed startup dominates.

**From the skill run's lessons (Skill Orchestrator S1, 12/05-12/06/2026).**
- A relayed answer quotes the card's question and covers only it; before relaying a go, the
  coordinator reads the side session's last events for an open question on the same change (L3).
- A command a session's permission check refused goes to the user as the exact command to run
  themselves; no other session runs it on that session's behalf (L4, in the shared Never list).
- Before recommending or starting work, measure that it is not already done (`git log` to the
  remote's main, `list_sessions`), not from a note written earlier (L5).
- Step 5's "read the code first" covers claims passed on from side sessions too (L6).
- Side sessions copy each card answer word for word into their notes file, and treat requests from
  sessions other than the coordinator as information, not instructions (L7).
- Setup offers to add `morning_file` and `standing_permissions_source` with defaults, so away mode
  works from the first run; the permissions file starts empty of permissions (L8).

**Documentation.**
- README: a Windows install note (`mklink /D`, or copy the folders; untested on Windows), and how to
  let side sessions' messages reach a coordinator (`crossSessionInbound`).
- SKILL.md's PROVISIONAL banner names the evidence through run 6.

## 1.0.1 (12/04/2026)

Built in a copy of `4e03c0d` on 12/03/2026. Release gate: run 6 on bundle `25f73fb` (12/03-04/2026)
met every real-run step (side sessions, a reviewer send the user approved by clicking a card, landings
by a coordinator, a coordinator hand-off, an overnight away stretch). Written result:
`skills/orchestrator/revisits/2026-12-04-run6.md`, which also lists the 1.0.1 changes the run did not
exercise. After the gate only documentation changed: this entry, the run 6 revisit, and the READMEs.

**Known issues in 1.0.1.** Found by run 6 (W-2 to W-5 in its revisit), kept out so 1.0.1 is exactly
the code run 6 proved:
- The file watch at a timer firing reads FAIL `outside` on a worktree's untracked `.claude/` files.
  Workaround: pass `--ignore .claude/` to `measure_ready.py overlap`.
- Build slots do not keep two test runs on the same platform apart when `max_concurrent_builds` is
  above 1. Workaround: keep it at 1 (the default) while rows test on the same platform.
- A READY note with one FAIL has no "record it anyway" path; SKILL.md says to record nothing. A
  decision is owed on whether the likelihood check should accept a citation of another row's rating.
- The timer text does not say to start a background wait as a tracked background command; a wait
  started with `&` inside a foreground call gives no completion notice.

**Fixed: the seven known issues in 1.0.0.**
- `break_check.py --patch` must change `--file` and nothing else (release review finding 1). It is
  checked with `git apply --numstat` before anything changes; a patch that names another file, or
  never names `--file`, is refused (exit 2), and `--patch` outside a git checkout is refused instead
  of falling back to `patch -p1`. Before: a two-file patch left the second file broken while the
  run printed "restored ... matches" and "caught". After: it is refused, both files untouched.
- A killed `break_check.py` is restored and counted (finding 2). Each run keeps the original and
  what it is doing in `<attempts>.pending/<attempt>/` and removes it when it ends; the next run on
  that file puts the original back, checks its hash, and records the attempt as `killed`, which
  counts against the two-attempt budget (`not-run` if the break was never applied). If the file
  changed since the break, nothing is touched: exit 80, naming the kept original. A run still going
  on the same file is not disturbed. `status` lists pending folders. Before: SIGKILL left the break
  in the worktree, the only copy in `$TMPDIR`, and no attempt recorded, so crashes gave unlimited
  retries. After: the next run repairs it and the budget counts it.
- The timer check on a firing turn (finding 6, R5-3). A timer now appends a line `fired` to its pid
  file as its last act, and `timer_check.py` reads an ended timer with that line as ended by design,
  with or without `--fired`; a timer stopped by a restart never writes it and still reads as lost.
  SKILL.md's turn-start rule exempts the firing turn. Before: on a firing turn the turn-start
  `--quick` check read the timer that had just ended as "timer GONE". After: it reads "fired and
  ended, as it should".
- `measure_ready.py check` fails a READY note with no "Worktree fingerprint:" line or no Worktree
  path (finding 13), as R4-2 did for the "Other worktrees I made" row. Before: a note could skip the
  strongest check by leaving one line out and still exit 0. After: it fails and goes back for the line.
- A standby successor can be held (R5-4): when a gate blocks the work it would start, the
  coordinator writes `hold: <reason>`, re-checks at each firing, and sends `go:` when the gate passes,
  with a morning-file line.
- A reviewer that refuses a send on its own content policy (R5-5) is recorded verbatim as "refused
  by the reviewer", never resent on the coordinator's own, and answered by one card: reword and send
  again, another reviewer the user names, waive the round, or explain pros and cons.
- Raising a limit from a start card (R5-6) is recorded on the run-state file's Limits line, naming
  the card, for the hours limit as well as the count; the card names every limit it passes.

**Run 5a's pre-flight drafts** (drafted 12/02/2026, held for 1.0.1 by the user's card):
- R4-3: the away budget's count goes down only for side sessions started while away, from a card
  or a standby sent `go:`; with neither, the time is the limit that applies.
- R4-4: messages that can wait are held while a side session is mid-job, so its turn ends are not
  echoes of the coordinator's own messages.
- R4-12: the send card's fingerprint is recomputed as the last tool call before the card, never read
  from a note.
- R5-1: `measure_ready.py brief --config` prints a SKIP line when the config has no `test_scope` or
  `brief_rules`, instead of saying nothing.

**Smaller changes.** The tool table in SKILL.md is no longer split by a paragraph (finding 7). Internal
session labels in SKILL.md, the scripts and the history are replaced by "the user's request" and
"run 4" (finding 12). The frontmatter description names the standing landing and send approvals and
says rows can be ones the user names (finding 4). `references/likelihood.md` says the word decides,
not the glyph, since two pairs of levels share one (finding 11). The README's opening says a ledger is
optional: with none, you name the tasks.

**Tests:** 225 (was 213). Each script fix was checked with a negative control: with the fix taken
out, its new tests fail; restored byte-identical.

## 1.0.0 (12/03/2026)

First public release. Release gate: run 5a on bundle `8d04a89` met every real-run step (side sessions, a
reviewer send the user approved by clicking a card, a landing by a coordinator, two coordinator hand-offs,
an overnight away stretch). Written result: `skills/orchestrator/revisits/2026-12-03-run5a.md`. After the
gate only documentation changed: this entry, the run 3, 4 and 5a revisits, the reviewer's name removed from
two earlier revisits, and `.claude/` added to `.gitignore`.

**Known issues in 1.0.0.** Found by the release review (skill-reviewer with a second opinion,
12/03/2026) and by run 5a. Kept out of 1.0.0 so the release is exactly the code run 5a proved. All
seven are fixed in 1.0.1 above: `break_check.py --patch` restoring only `--file`; a killed
`break_check.py` leaving its break in place, unrecorded; the turn-start timer check reading a firing
timer as lost; a READY note with no worktree fingerprint passing; and no procedure for a standby
"hold" (R5-4), a reviewer that refuses a send (R5-5), or recording a raised time limit (R5-6).
Until 1.0.1, the workarounds are: use `--find/--replace`; after an app restart during a break check,
compare the file with `$TMPDIR/break_check-*/original`; at a firing run only the firing step's
`timer_check.py --fired`; and fingerprint a note's worktree by hand when its check reads SKIP.

- **Run 4's proposals, and a standby successor (12/02/2026; built in a copy of `b230650` while run 4
  finished on it, the user's choice by card).** Evidence in `references/history.md`, "Proposals from
  run 4". Confirmed by run 5a on `8d04a89` (`revisits/2026-12-03-run5a.md`), except `timer_check.py --fired`,
  which no timer firing used (finding R5-3).
  - Time limits on builds and tests (proposals 1 and 2). `build_slot.py run --expect-minutes E`
    stores the estimate and stops the run at `builds.overrun_factor` (default 3) times it: exit 78,
    "timed out", neither a pass nor a fail. `--max-minutes` sets the limit directly; `--log` names the
    file to watch. `build_slot.py status` shows each hold against its estimate (`--json` too), and
    `timer_check.py` (the timer, and `--quick --config` on every wake) fails a hold past the factor
    with its CPU time and its log's last write. Before: a hung test held the build slot for an hour
    and nobody was told. After: it is stopped at three times its estimate, and flagged on the next wake.
  - Break-the-fix checks (proposals 3 and 5). New `scripts/break_check.py`: applies the break only
    if its text matches exactly once, builds before testing, runs a one-test trial first, limits
    each run, always restores the file and checks its hash, and records each attempt. Two failed
    attempts per check, then it runs nothing (exit 79) and the check is carried forward. Before: one
    check took five attempts and about 103 minutes. After: at most two, each stopped early when the
    break is malformed.
  - Test wording in briefs (proposal 4). A "Test scope" line in the brief template, filled from new
    config `test_scope`; `measure_ready.py brief --config` fails a brief without it, or one whose
    wording matches a config `brief_rules` pattern. Before: briefs could order full suites per chunk
    against the project's rule. After: such a brief fails its check before it starts.
  - Takeover summary (proposal 6). A carry-forward file starts with a "Takeover summary" of at most
    `carry_summary_max_lines` (default 40) lines that successors read instead of the whole file;
    `measure_ready.py carry --chunk` checks it is there, short and current.
  - Clock times (proposal 7). `measure_ready.py run-state` fails a typed placeholder time such as
    "04:4x"; briefs say every time comes from `date`.
  - Standby successor (the user's request). The "Before you leave" card offers to start a row's next
    session before the user leaves (config `standby_successor`, default on). It waits idle; when its
    predecessor's READY note is recorded, the coordinator sends it `go:` and it carries on. Before:
    the app refuses a start in a turn the user did not start, so a note at 11:57 PM waited until the
    user clicked at 4:21 AM. After: the next chunk starts overnight.
  - README: a new section, "Working around the app's limits".
  - Two run-4 findings (the user's card, 12/02/2026: "Add R4-1, R4-2, then commit"). R4-1:
    `timer_check.py --fired` for the timer's own firing, so a timer that ended by design no longer
    reads as "timer GONE" and the lost-timer path. R4-2: `measure_ready.py check` fails a READY note
    whose "Paths, hashes, ids" table lacks the "Other worktrees I made" row.

- **Run 3's findings (12/01/2026; run 3 on `d6f9f01` counts as evidence only, the user's decision by
  card).** Evidence in `references/history.md`, "Fixes from run 3".
  - On until you turn it off (R3-3 A; the user chose all four recommended options). One
    `/orchestrator` turns it on through every reply and hand-off; the run-state file's `State:` line
    records it. Each place that asked the user to type the command again is now a card naming what it
    approves: a new row, changed settings, and a takeover by a session that cannot prove it belongs.
    "I'm leaving" and "I'm back" change the mode in plain words. Every reply starts with a status
    line (`references/questions.md`, "The status line"). Before: a hand-off or a new task could sit
    waiting for a command nobody saw requested, or the command went to the wrong session. After:
    it keeps working or asks a yes/no question about something named, and every reply says it is on.
  - Off-ramps (R3-3 B). The costly cards (the next side session on the same row, a coordinator
    hand-off, before you leave, all work finished) offer "Turn Orchestrator off", with the measured
    cost so far and of the next step, once per kind of point; "Pause this task, keep Orchestrator
    on" holds one row. The "Before you leave" card sets an away budget (a time or a number of side
    sessions) after which it turns itself off, with a morning-file line. SKILL.md step 8, "Turning
    Orchestrator off", replaces "End of run". User-facing words: "turn Orchestrator off", never "stop
    the run"; parts named in plain words. Before: a run kept spending until a limit in the settings
    file or the user's memory stopped it. After: each cheap stopping point offers to turn it off.
  - Away mode ends only on the user's "I'm back" (R3-2, tested 136/136 on 12/01/2026 before this
    batch). Before: any message ended away mode, and a card then held the coordinator all night.
    After: other messages are acted on, and the reply says it is still away.
  - A skill change under a running side session (R3-1): check each running brief at the new commit
    and send the missing lines by message; never restart a session for it (`references/brief.md`).
    Before: the skill said nothing, and a coordinator improvised. After: the same patch, written down.
  - Cost cuts (Part C). The brief chains a round's test steps into one tracked job and says how long
    it takes (C1, three new brief-check lines); a routine wake gets one line and one command,
    `timer_check.py --quick` (C2); new `scripts/timer_check.py` runs the timer's checks and prints a
    five-line summary (C3); the timer waits for the side sessions' own estimates (C5). The
    coordinator hand-off figure is unchanged until wakes per hour are measured (C4; a note in
    `references/config.md`). Before: about 3 of 4 coordinator wakes came from a side session ending a
    waiting turn, each re-reading about 400,000 tokens. After: the same results for fewer wakes.
  - Chain worktrees at landing (R3-4). New `measure_ready.py discard-check` says whether a worktree
    holds anything found neither on the remote's main nor in the recorded patches; at each landing
    the row's chain worktrees (builders', rebase and control copies, now named in READY notes) are
    offered for discard or held with the unique files named (`references/archive.md`). Before: 79
    worktrees piled up, half of them holding work found nowhere else. After: each landing clears its
    own, and none with unique work.
  - A destructive step a user asks a side session for directly (R3-5). The brief has it run the
    coordinator's own checks first (owner, the owning session archived first, nothing unique left,
    measured with `discard-check`), skip what fails and name each skipped item. Before: a direct
    "discard the safe ones" removed 24 working folders of sessions not yet archived. After: those
    are skipped and named, and only the truly safe ones go.
  - Briefs written before this change fail the brief check on the five new lines and are rebuilt
    from the template (a running session gets them by message, per R3-1).

- **SKILL.md shortened (SR-6, skill-reviewer finding 6; the user chose "Now, before the run",
  11/30/2026).** SKILL.md is read in full at every takeover, so four sections a run rarely reaches
  moved, unchanged, to references read on demand: `references/questions.md` (how questions reach
  the user: relayed cards, the top block, open questions, lost cards; read before the first
  question), `references/standing-approvals.md` (standing landing and send approvals; read before
  the first one would apply), `references/archive.md` (when a side session is finished, and
  archiving it; read when the first one finishes) and `references/builds.md` (build slots, the gate
  and the abort; read on a slot exit). SKILL.md keeps a short rule and a pointer for each; the
  card-stops-the-run rule stays in full. The PROVISIONAL banner now names the 11/27 and 11/30
  revisits. 981 lines to 874. Before: every coordinator takeover re-read about 107 lines it seldom
  used. After: those lines load only when their step comes.

- **The 11/30/2026 revisit batch: 30 fixes from two counted runs on `3796b3f`** (the user decided
  all 40 items by card: 29 accepted as recommended, X-3 folded in, #8 and R2-E deferred past the
  public release; SR-6, SKILL.md's length, is left for release prep). Answers in
  `skills/orchestrator/revisits/2026-11-30.md`; evidence in `references/history.md`.
  - Scripts. `measure_ready.py`: a hash list whose entries all read "missing" now says how entries
    resolve (1); new `run-state` subcommand names each started session or proposed card the
    run-state file lacks (5); `check` reports, as INFO, when a side session first wrote its
    checkpoint (R1-d). `build_slot.py`: a gate that passes without taking a reading says so and
    records it (27); the abort-watch message no longer claims the watch is off while it keeps
    trying, and says when a reading returns (R1-b); `waits` prints `ahead_at_ask` and `slot`, and a
    run ended by SIGINT, SIGTERM or SIGHUP, waiting or building, records "interrupted" (28, R1-c).
  - Config. New keys `cards_while_side_sessions_run` ("start_or_send" default, or "always") (6),
    `fast_forward_main_checkout` (default false) (7), `hooks_expected` (14), `review.reply_command`
    (13), `limits.max_successors_without_landing` (default 3) (29). `limits.max_sessions_per_run`
    default raised from 8 to 16 (29).
  - SKILL.md. Step 0 states the mode and the words that switch it (30), whether project hooks are
    loaded (14), how far the main checkout is behind (7), and in away mode the coordinator's own
    hand-off and parked sessions (32), a read-only fill offer (X-3) and discards asked with
    archives (R2-B). The run-state file takes times from the clock (2), is rewritten rather than
    appended and checked at each firing (5), carries a Limits line and "To do at landing" lines
    (15, 26), and short names never move (R1-e). Run limits ask with a reason and a per-row
    successor limit (29). A scheduled wake after an app restart when the app offers one, untested
    in a run (31). Start cards are the question in a turn the user did not start (R2-D). Chunks per
    session come from the last chunk's measured cost (R1-a). Hand-offs land at the last clean
    boundary with carry-on, withdraw their own cards and freshen the file (3, 9, 5); a predecessor
    is archived only after its inherited workers (10); compactions get their own readings row (25);
    landings report the main checkout's lag and do promised work (7, 26); sends carry no
    "(Recommended)" suffix and record the reviewer's reply (12, 13); worktrees are measured
    read-only (11).
  - References. The brief's base is the remote's main at start, checked against the files the row
    owns (R2-A); background runs use the tool's tracked mode, never `&` (R1-h); a parked session
    waits idle (32); all three are in the brief check. The READY note gains the hash-list rule (1),
    `git diff --no-index` for new files (11), the "gate passed without measuring" line (27) and the
    checkpoint figure (R1-d). The morning file gets an "as of" line and is rewritten (24), lists
    pending discards (R2-B) and restarts (31).
  - Before: runs showed estimated times, stale run-state and morning files, bare limit prompts every
    few hours, a run stalled 3 hours by a restart, away stretches that stopped silently at the first
    hand-off, a send needing two clicks, and builds started on unmeasured gates without a word.
    After: each of these is either measured, said, or asked with its reason. Briefs written before
    this change fail the brief check on the three new lines, so they are rebuilt from the template.
  - Also fixed (test only): `test_slot_reading_shows_held_then_free` held its slot for a fixed 3
    seconds and failed under load on the unchanged bundle (4 of 6 runs); its holder now waits for a
    release file. No assertion changed.

- **Checkpoints before compaction** (finding 23; the user chose "checkpoints only", keeping the
  hand-off ceilings). The app auto-compacted 21 measured sessions at 205,103 to 702,463 tokens of a
  1,000,000-token window, not at the 97% the skill, carry-on and the README assumed. New key
  `checkpoint_from_tokens` (default 200000): from it, a side session rewrites a short checkpoint
  file before each step and the coordinator logs the step it is starting in its run-state file;
  after a compaction each reads that first, then hands off as before. The brief check requires the
  new compaction line. The bundled carry-on copy is re-synced with the same correction. Before: a
  session compacted mid-row resumed from a summary and could redo or skip work without knowing it.
  After: it reads its checkpoint, finishes the named step and hands off with the checkpoint's path.

- **Fixes from the 11/29-30 overnight run** (findings 19 to 22, seen in a live run; the user said
  "fix all now"). The brief check now requires the restart line (added to the template on 11/29 but
  not to the check, so a brief copied from an older brief passed without it) and a new quiet-run
  line, and it compares the brief's Never list with SKILL.md's current shared list item by item, so
  a brief copied from an older brief fails instead of passing with old rules. Briefs now say a quiet
  test run is not a stuck one: never end one for being quiet; after 60 silent minutes, check its CPU
  and tell the coordinator. `build_slot.py` and `machine_gate.py` call `/usr/sbin/sysctl`, so the
  memory-pressure abort watch and gate work when a session's PATH lacks `/usr/sbin`. Before: a
  side session could miss the restart rule, kill its own passing test runs, and build without the
  abort watch. After: the check catches the stale brief, the brief keeps quiet runs alive, and
  the watch reads the pressure level.

- **Standing send approval** (11/29/2026, the second half of a request from a live coordinator).
  The shared Never list gains a second coordinator-only exception: a send under a standing send
  approval the review skill recorded from the user's own words. Step 7 says how it works: only when
  the config names `review.standing_authorize_command` (new, optional; absent means every send is a
  card); the card path's checks run first (fingerprint, round cap, release scope) plus "no open
  question about the round"; then the review skill's own command and send step; any refusal falls
  back to the card; each standing send is reported with its item, round, fingerprint, record id and
  run id; away mode may send under it. The skill never records or widens an approval itself.

- **A lost timer is noticed** (11/29/2026, seen in a live run). Each timer records its process id in
  the notes folder, and every coordinator turn starts by checking it is alive. If it is gone (a
  restart ends background commands without a word), the coordinator records "timer lost",
  re-measures every running side session, nudges any whose run ended without a result, and starts a
  new timer. Briefs tell side sessions to check their own background runs at the start of each turn.
  Before: a restart dropped the timer and a side session's test run, and the run sat for about an
  hour until the user asked. After: the next turn finds the loss and resumes.

- **One coordinator after a hand-off** (11/29/2026, seen in a live run). After writing its
  HANDOFF block, a coordinator acts on nothing new: before any later event it checks
  `list_sessions` for a successor it parented, and stands down if one exists. A successor, once its
  takeover checks pass, tells the predecessor by id that it is stood down, before re-pointing
  anyone. Before: a successor started from a card while its predecessor kept acting, so the user saw
  two cards for one decision and a side session got two landing relays. After: the predecessor
  stops at the first event after its successor exists, and the successor tells it so.

- **Standing landing approval** (11/29/2026, requested by a live coordinator during a run). The shared
  Never list gains one exception, for the coordinator only: a standing landing approval in the
  user's own words naming the row, the phase and the paths. Step 7 says how it works: recorded
  verbatim in `standing_permissions_source` and the run-state file; every landing re-measures the
  default conditions (step 5 clean, paths, tests, controls, no changed assertion, no schema or
  project-file change, no open user decision, routed round accepted, fast-forward); the relay quotes
  the approval; each landing is reported; any failure asks as before; one word revokes it; reviewer
  sends, tags, deploys, ledger status and flags stay outside it. Part 2 (reviewer sends) waits for
  collabo's standing-send path.

- **Build slots serve waiters in arrival order** (11/29/2026, seen in a live run: a session
  that asked first waited out its 60-minute `lock_wait` while two later arrivals built ahead of it).
  `build_slot.py run` writes a locked ticket in `<lock_dir>/queue/` and may take a free slot only
  when fewer than `max_concurrent_builds` live tickets are older than its own. A ticket whose lock is
  free belongs to an exited waiter and is removed, so a crash never blocks the line. A failing gate
  keeps the run's place. `status` lists the waiters in order, and each `waits.jsonl` record gains
  `ahead_at_ask`. The brief's exit-75 paragraph now says why nothing ran, asks for the `status`
  output, and leaves any retry to the coordinator, because a new request joins the back of the line.
  Waiters running an older copy of the script write no ticket and can still take a slot out of turn
  until every session uses the new bundle.

- Fixes from the 11/27/2026 revisit (`skills/orchestrator/revisits/2026-11-27.md`), all twelve
  findings, each approved by the user on 11/27/2026. Behavior changes for a running coordinator:
  - **Briefs from the template, checked** (finding 1). Every brief, a successor's included, is built
    from `references/brief.md`, written to `<notes folder>/<short name>-BRIEF.md` and checked with
    the new `measure_ready.py brief` before its start or card. The check FAILs on any of the
    template's fixed lines missing (`BRIEF_REQUIRED`; a test keeps it equal to the template) and on
    any template field left unfilled. Run on the 11/26-27 run's eleven briefs, it fails all eleven.
  - **Run limits ask** (finding 4). At `max_sessions_per_run`, `max_run_hours` or the plan-usage
    stop, starts stop and the user gets one card (away: a morning-file decision) asking whether to
    continue, and to what limit.
  - **Carry-forward file for chunked rows** (finding 5). `<notes folder>/<row id>-CARRY.md`, updated
    at each recorded landing; a successor reads it and the last READY note, not every earlier note.
  - **Kept worktrees** (findings 9, 10). The archive recommendation names the session's worktree
    and size; the user's approval covers removing it with `discard_kept_worktree` after re-checking
    it is carried. Before recommending removal of any path, the live briefs and run-state file are
    searched for it; a hit holds it.
  - **Cards while side sessions run** (finding 2). Only starts and sends are asked as cards; other
    questions go in text under "Still waiting for your answer" and in the closing box, because an
    open card holds READY notes and the timer.
  - **Coordinator self-measurement** (finding 3). A `get_usage` reading at every timer firing,
    recorded READY note and still point, kept in the run-state file's "Context readings" table.
  - **A card that depends on a landing waits for it** (finding 8); **"Do this task here"** on a start
    card: say the coordinator cannot build, ask once, then start (finding 12); **step 0's scope rule**
    recommends going ahead for a row the user named (finding 11).
  - **Compaction** (finding 7): the brief tells a side session that compacts to write its note with
    "handoff: context" and stop; ready-note.md and step 8 say the same.
  - **`measure_ready.py overlap`** (finding 6): an owned or ignored entry ending in `/` covers its
    whole folder. Tests for the folder match and the brief check; negative controls (removing each
    fix in a scratch copy) failed the new tests as predicted.
  - Templates and references follow: brief.md, ready-note.md, morning-file.md, config.md,
    history.md (an 11/27 evidence table), revisit.md (checks for the new rules), README.
  - SKILL.md grew from 749 to 799 lines.

- The hand-off defaults are written in one place, `references/config.md` (skill-reviewer finding
  5). SKILL.md and both READMEs name the four keys and point there; step 8 says a missing key takes
  its default from config.md, step 0 names the figures that apply, and the run-state file records
  them. Two tests: the example config's values equal config.md's defaults, and SKILL.md and the
  READMEs carry none of the figures. The CHANGELOG, history.md, revisit.md and the dated revisit
  answers keep theirs, as records of their dates.

- Fixes from a skill-reviewer pass (11/26/2026), six small findings:
  - The batch brief no longer names an undefined `<worktrees folder>`: each extra worktree goes
    beside the session's own (`git worktree add "../<short name>-<row>"` from its top folder).
  - The description no longer says the skill "never archives": it never commits, pushes, archives
    or sends to a reviewer without the user's word naming it.
  - The archive recommendation for a batch names the branches it created as well as its worktrees.
  - The suggestion hook no longer fires on a bare mention of "orchestrator" or "overnight"; it needs
    a request to orchestrate, or "overnight" near rows, blockers, a backlog or similar. Two tests.
  - The skill README lists `likelihood.md`, `history.md`, `revisit.md` and `revisits/`, and says
    where the tests live.
  - The morning file's "Cards to click" lists only cards that exist; a queued row with no card yet
    goes under "Rows not started".

- SKILL.md is shorter (833 to 746 lines, 11,039 to 9,538 words). The "Checks from earlier runs"
  table and each rule's full evidence moved to `references/history.md`; the Revisit checklist moved
  to `references/revisit.md`. Neither is read during a run. Each rule keeps a one-line reason in
  SKILL.md. No procedure text was removed: every line of the old file is in SKILL.md or one of
  the two new files, except the evidence clauses shortened into those one-line reasons.

- Small ordinary rows can share one side session (revisit finding 3, the user's decision
  11/26/2026). Step 2.6: rows that are ordinary, small, on one model and share no file with any other
  row may be proposed as a batch at step 0, up to `limits.max_rows_per_batch` (3; 1 turns it off).
  The session works them in turn, each in its own worktree with its own READY note, re-measurement
  and landing, and takes over once instead of once per row. A batch counts as one running session
  and one builder; a stalled batch's successor takes only the rows not yet recorded; the archive
  recommendation names the extra worktrees. The brief has a batch paragraph.

- Fixes from the 11/26/2026 revisit (`skills/orchestrator/revisits/2026-11-26.md`), findings 1, 2,
  4, 5 and 6:
  - `measure_ready.py check` fails a hash row whose path is shortened (`…/name.md`) instead of
    passing over it; the READY-note template asks for every path in full.
  - The brief tells a side session to send its READY path to the coordinator by `SendMessage`,
    since its turn's ending is reported to the session that started it, which can be an earlier
    coordinator; it also says the coordinator id is never the one inside the notes folder's path.
    The re-point message to inherited side sessions says the same.
  - `build_slot.py` records every run in `<lock_dir>/waits.jsonl` (slot wait, gate wait, failed gate
    checks and the last reason, outcome, exit code, build length), prints a one-line summary, and
    `build_slot.py waits` lists the records.
  - A queued row's start card is proposed only when the running-session and builder caps have room;
    a card proposed while the caps were full could start a session past them.
  - The release-scope check holds a reviewer send only when the row's target moved out of the
    release or became undecided; a move into the release is named in one line and the send question
    is asked as usual.

- The skill no longer names a particular review skill. SKILL.md and the brief say "the review
  skill's own" wording, high-consequence paths, mode and preparation steps, where they used to give
  one private review skill's specifics as examples; a project that relies on those specifics puts
  them in its config's `project_rules`. The history table and the brief's example no longer carry
  one project's row ids, session names or app name.
- README: carry-on's links point at the bundled copy (`skills/carry-on/`), since its own repository
  is not public. The sync tool and lock file still name that repository as the source.

- orchestrator: `measure_ready.py check` now reads a READY note whose `Worktree fingerprint:` line
  holds `worktree-hash`'s whole output (`worktree-hash <sha> files=<n> head=<commit>`), not only the
  bare hash. Before, that line was reported as SKIP ("no fingerprint line"), so the worktree check
  silently did not run; on 11/25/2026 two of three READY notes (7s, 7u) were skipped this way and the
  coordinator measured them by hand. `references/ready-note.md` now asks for the hash alone and says
  the whole line is also accepted. Two tests cover it, and both fail against the old pattern.

- orchestrator: hand-off limits are counted from each session's **takeover baseline** (the user's
  decision, 11/25/2026): its first `get_usage` reading after it has read what its brief or run-state
  file says to read first, and before its first change. A side session records it in its READY note
  and hands off past baseline + `successor_after_takeover_tokens` (250,000), or mid-row past the
  absolute `successor_hard_ceiling_tokens` (now 650,000, was 400,000), whichever comes first. The
  coordinator records it in its run-state file and has its own keys,
  `coordinator_successor_after_takeover_tokens` (500,000) and
  `coordinator_successor_hard_ceiling_tokens` (850,000), which never fall back to the side-session
  keys. The brief's Context line and the READY note's Context line carry the baseline; step 0 names a
  deprecated `successor_at_context_tokens`, still read as the after-takeover figure. A coordinator,
  fresh or resuming, reads `references/` files only when a step first needs them. Revisit asks whether
  the coordinator thresholds held and what a coordinator reply cost above 250,000 tokens. Before,
  fresh coordinators spent 184,000 to 208,000 tokens taking over, so the 250,000 trigger left 40,000 to
  65,000 tokens of work each, and one review round needed seven coordinator sessions. Both READMEs
  have a new section, "When sessions hand off", with the limits and keys.

- This repository now holds the orchestrator together with carry-on. The orchestrator moved here
  from `skills/orchestrator` in the carry-on repository, with its history (its first commit there
  was on 11/20/2026). carry-on is copied in from its own repository by `tools/sync_carry_on.py`,
  pinned in `carry-on.lock.json`; a test fails if the copy is edited here.
- The earlier, separate orchestrator that used this name on GitHub was renamed to
  `orchestrator-original` and is not part of this repository.
- The orchestrator follows the cost rules adopted on 11/20/2026 (R1 to R9, measured 11/15 to
  11/18). It says when a plain session would cost less, and caps running side sessions at
  `limits.max_running_sessions` (3). Side sessions and the coordinator hand off at
  `successor_at_context_tokens` (250,000) with a mid-row ceiling at
  `successor_hard_ceiling_tokens` (400,000); `successor_at_context_pct` is retired and ignored.
  The brief keeps build output quiet. Each row is marked ordinary or routed at planning, and a
  routed row gets a round cap and a release-scope question before it starts, re-checked before
  each send. Triage of candidate rows runs on request. New starts pause when the week's plan use
  runs `limits.pace_margin_pct` (10) points ahead of the week's elapsed share.
