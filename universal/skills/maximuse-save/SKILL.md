---
name: maximuse-save
description: Checkpoint this chat to the Maximuse Vault. `$maximuse-save` (or `$maximuse-save <name>`) writes a step note that records what became of the last handoff, deletes that handoff and starts a new one (same name and folder) from the notes and freshly checked state, and prints the command to resume it in a new chat. Use when the user asks to save, checkpoint or update a handoff, says "maximuse save", or before starting a fresh chat on long work.
---

# Save to the Maximuse Vault

Vault: `{{VAULT}}`. Note rules: the "Maximuse Vault" section of AGENTS.md.

Requested name: the text the user typed after the command (may be empty).

First run the finder with the workspace folder, adding `--name <text>` when a name was given:

```
"{{PYTHON}}" "{{HOME}}/scripts/vault_find.py" --vault "{{VAULT}}" "<workspace folder>" --name <text>
```

It prints the resolved `VAULT:` (use that path for every note), `TEMPLATES:` (copy note templates from there), the handoffs matching the name by folder or chat title (an exact match first, marked `exact: yes`), and any handoff matching this folder. If it prints `VAULT MISSING`, run `$maximuse-setup` first.

1. **Pick the handoff to replace.** Never rename a handoff's folder.
   - **No name (the usual case):** the handoff this chat already set up, resumed or saved; otherwise the MATCH for this folder if it describes this chat's work; otherwise create one with the script below, with a 2–5 word name from this chat's work.
   - **A name was given:** a match marked `exact: yes` is the handoff. With no exact match, one other match is the handoff (say which); several: list them and ask. No match: create it under exactly that name:
     ```
     "{{PYTHON}}" "{{HOME}}/scripts/vault_setup.py" --vault "{{VAULT}}" --handoff "<name>" --cwd "<workspace folder>" --chat "<name>"
     ```
     (add `--project General` if this chat has no project folder).
2. **Step note.** Write one for the work since the last step note (200 words at most). If the handoff existed before this save, end the note with a `## Previous handoff` section, outside the word limit: one line for each thing in the old handoff that won't be in the new one as it was. Start each line with **Done**, **Changed** (old → new) or **Dropped** (why). Then add one **Carried over** line naming the next steps that are still open. This section is all that remains of the old handoff, so cover every next step, "Don't retry" item and open risk.
3. **Delete the old handoff and start a new one.** With the step note written, run:
   ```
   "{{PYTHON}}" "{{HOME}}/scripts/vault_setup.py" --vault "{{VAULT}}" --fresh "<session folder>" --cwd "<workspace folder>"
   ```
   It deletes the old `00 Handoff.md`, prints its text, and puts an empty one from the template in its place. If it says `HANDOFF NOT REPLACED`, fix what it names and run it again; don't delete the handoff yourself. Skip it if this save just created the handoff.

   Then check the real state now (git status/log, tests/build) and fill in the new handoff from the step notes and that checked state. Never paste the old text back or summarize it: use it only to copy key values that are still true word for word, and to check that everything missing from the new handoff is accounted for in the step note. Set `cwd:` to the exact workspace folder, `status:` to in-progress, blocked or done, and `updated:`. Copy key values word for word, and fill in "Don't retry" and "Your preferences from this chat". Append new decisions to Decisions.md and new traps to Gotchas.md. Keep the handoff under about 6,000 characters.
4. **Self-check.** Re-read the handoff and ask: could a fresh agent continue from this alone, without this chat? Fix any gaps.
5. **Tell the user the name and how to continue.** Say: "Handoff saved as **<Project> / <session folder>**. To continue, start a new chat in this folder (Codex CLI: `/new`) and type `$maximuse-resume <session folder>`." This tool can't clear the chat by itself, so don't try. If status is done, say the work is finished instead.
