---
description: "Check that the task list carries out the plan's Reuse section"
---

# Check the tasks against the Reuse section

Runs after `/speckit-tasks`, and again before `/speckit-implement` and
`/speckit-taskstoissues`, because the session that wrote the tasks may have ended
before they were checked. `/speckit-reuse-plan` decided what is reused, extended
and new; neither planning nor task generation checks that the decision survived.

## User Input

```text
$ARGUMENTS
```

## Steps

1. **Read `## Reuse` in the feature's `plan.md`.** When there is no `tasks.md`,
   write nothing, name `/speckit-tasks` and end: there is nothing to check.

   When the section is missing, say so and stop: `/speckit-reuse-plan` has to run
   and the plan has to carry its result before the tasks can be trusted. Code that
   tasks marked `[X]` have already written for this feature is "New" there. For a
   feature planned before this check existed, the operator may waive it instead.
   Only when they say so, add `## Reuse` to `plan.md` with the single line
   "Waived by the operator: <reason>". A section with that line passes every
   check below.

2. **Check every "Extended" entry against `tasks.md`.** There must be a task
   that extends the artifact and covers each caller the entry names, ordered
   before every task that depends on the extension.

3. **Check for second versions.** No task may write a second implementation of
   an artifact listed as "Reused as it is" or "Extended". Every "New" one is
   created in the file its entry names.

4. **Repair `tasks.md`** where a check fails, in its own format, and list what
   changed. Keep the ID of every existing task and give an added one an unused ID.
   Do not rewrite a task that is marked `[X]` or already exported as an issue:
   nobody would carry out the new text. Put missing work into an added, unchecked
   task. Stop for the operator instead when such a task itself is wrong, for
   example because it wrote a second version, or when the failure shows that the
   decision is wrong.

5. **Mark a list that is not ready.** Whenever a step above stops, first write
   this line directly below the title of `tasks.md`, so that no later session
   implements the tasks or turns them into issues:

   ```text
   > **BLOCKED**: the Reuse check is open (<reason>). Do not implement or export these tasks.
   ```

   Remove the line once every check passes. When its reason is a question to the
   operator, that takes their answer too, and `plan.md` has to reflect it. As long
   as the line stands, the check has stopped, even if no step above did.

   When this ran before `/speckit-implement` or `/speckit-taskstoissues`, a stop
   ends the turn: do not go on with the calling command, even though it expects to
   continue once this hook has finished.
