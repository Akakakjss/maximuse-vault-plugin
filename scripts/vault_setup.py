"""Create a Maximuse Vault, or adopt an existing folder as one, and start named handoffs.

Usage: vault_setup.py [--vault PATH] [--dry-run]
       vault_setup.py [--vault PATH] --handoff NAME [--cwd DIR] [--project NAME] [--chat TITLE] [--dry-run]
       vault_setup.py [--vault PATH] --fresh NAME [--cwd DIR] [--chat TITLE] [--dry-run]
Copies Home.md and _System/Templates/*.md from the plugin into the vault and
creates Projects/. Existing files are never overwritten, so running it on a
vault you already use only fills in what is missing.
--handoff also creates Projects/<project>/Sessions/<NAME>/00 Handoff.md, named
exactly as given (minus characters Windows forbids in folder names), with
`cwd:` set to DIR and `chat:` set to TITLE (the chat's title, which resume
also matches). <project> defaults to DIR's folder name, or General for the
home folder. A new project gets its Brief, Decisions and Gotchas and a link in
Home.md. Handoff names are unique across the vault, so an existing one is
reported and left alone.
--fresh deletes the handoff called NAME and starts a new one from the template
in the same folder (/maximuse:save runs it). It refuses, and changes nothing,
until a step note at least as new as the handoff says what became of it under a
"## Previous handoff" heading. The old text is printed. `cwd:` and `chat:` are
kept unless given.
"""
import argparse
import os
import re
import shutil
import sys
from datetime import datetime

import vault_common as vc

TEMPLATE_ROOT = os.path.join(vc.PLUGIN_ROOT, "templates")


def scaffold(vault, dry_run):
    existed = os.path.isdir(vault)
    had_files = False
    if existed:
        with os.scandir(vault) as entries:
            had_files = any(True for _ in entries)
    created, kept = [], []

    for folder, _, files in os.walk(TEMPLATE_ROOT):
        rel_dir = os.path.relpath(folder, TEMPLATE_ROOT)
        for name in sorted(files):
            rel = os.path.normpath(os.path.join(rel_dir, name))
            dest = os.path.join(vault, rel)
            if os.path.exists(dest):
                kept.append(rel)
                continue
            created.append(rel)
            if not dry_run:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copyfile(os.path.join(folder, name), dest)
    projects = os.path.join(vault, "Projects")
    if not os.path.isdir(projects):
        created.append("Projects" + os.sep)
        if not dry_run:
            os.makedirs(projects, exist_ok=True)

    mode = "DRY RUN (nothing written)" if dry_run else ("ADOPTED existing folder" if had_files else "CREATED new vault")
    print(f"{mode}: {vault}")
    print(f"ADDED ({len(created)}): {', '.join(created) if created else 'nothing'}")
    print(f"KEPT AS IS ({len(kept)}): {', '.join(kept) if kept else 'nothing'}")


def project_for(cwd):
    folder = os.path.normpath(os.path.expanduser(cwd))
    if vc.norm(folder) == vc.norm("~") or os.path.dirname(folder) == folder:
        return "General"
    return vc.safe_name(os.path.basename(folder)) or "General"


def from_template(vault, name, now, title=""):
    path = os.path.join(vault, "_System", "Templates", name)
    if not os.path.isfile(path):
        path = os.path.join(TEMPLATE_ROOT, "_System", "Templates", name)
    text = vc.read_text(path)
    return text.replace("{{date}}", f"{now:%Y-%m-%d}").replace("{{time}}", f"{now:%H:%M}").replace("{{title}}", title)


def write_new(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "x", encoding="utf-8", newline="\n") as f:
        f.write(text)


def new_handoff(vault, name, cwd, chat, now):
    """The text of an empty handoff: the vault's template with its name, `cwd:` and `chat:` filled in."""
    text = from_template(vault, "Handoff.md", now)
    head, sep, body = text.partition("\n---\n")
    lines = [line for line in head.split("\n") if not line.startswith("chat:")]
    head = "\n".join(f"cwd: {cwd}\nchat: {chat}" if line.startswith("cwd:") else line for line in lines)
    return head + sep + body.replace("# Handoff\n", f"# Handoff: {name}\n", 1)


def closes_handoff(note):
    """True if a step note has something written under its "## Previous handoff" heading."""
    found = re.search(r"^## Previous handoff[ \t]*\n(.*?)(?=^## |\Z)", vc.read_text(note), re.M | re.S)
    # The Prev/Next link line at the end of a note doesn't count.
    return bool(found) and any(line.strip() and not line.startswith("Prev:") for line in found[1].splitlines())


def fresh_handoff(vault, name, cwd, chat, dry_run):
    found = [r for r in vc.handoffs(vault) if vc.is_exact_name(r[1], name)]
    if len(found) != 1:
        print(f"HANDOFF NOT REPLACED: {len(found)} handoffs are called '{name}'. Nothing changed.")
        for row in found:
            print(f"  {vc.handoff_name(row[1])}")
        return False
    mtime, path, fields = found[0]
    session = vc.session_dir(path)
    notes = sorted(n for n in os.listdir(session) if n.endswith(".md") and n != vc.HANDOFF)
    closing = [n for n in notes if os.path.getmtime(os.path.join(session, n)) >= mtime and closes_handoff(os.path.join(session, n))]
    if not closing:
        print(f"HANDOFF NOT REPLACED: {vc.handoff_name(path)}. Nothing changed.")
        print('  First write a step note, newer than the handoff, that says under "## Previous handoff" what became of it.')
        return False

    text = new_handoff(vault, os.path.basename(session), cwd or fields.get("cwd", ""), chat or fields.get("chat", ""), datetime.now())
    folder = os.path.relpath(session, vault).replace(os.sep, "/")
    links = "\n".join(f"- [[{folder}/{n[:-3]}|{n[:-3]}]]" for n in notes)
    # The template's own example link goes; a template without the heading gets one.
    text, had = re.subn(r"^## Step notes[ \t]*\n(?:-.*(?:\n|\Z))?", lambda _: f"## Step notes\n{links}\n", text, count=1, flags=re.M)
    if not had:
        text = text.rstrip("\n") + f"\n\n## Step notes\n{links}\n"
    print(f"{'WOULD REPLACE' if dry_run else 'HANDOFF REPLACED'}: {vc.handoff_name(path)}")
    print(f"  handoff: {path}")
    print(f"  closed by: {closing[-1]}")
    print("=== OLD HANDOFF (deleted) ===" if not dry_run else "=== OLD HANDOFF ===")
    print(vc.read_text(path).strip())
    print("=== END ===")
    sys.stdout.flush()  # the old text is out before the file goes
    if not dry_run:
        draft = path + ".new"
        with open(draft, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(draft, path)
    return True


def start_handoff(vault, name, cwd, project, chat, dry_run):
    now = datetime.now()
    taken = [r[1] for r in vc.handoffs(vault) if vc.is_exact_name(r[1], name)]
    if taken:
        print(f"HANDOFF EXISTS: {vc.handoff_name(taken[0])}")
        print(f"  handoff: {taken[0]}")
        return
    project_path = os.path.join(vault, "Projects", project)
    handoff = os.path.join(project_path, "Sessions", name, vc.HANDOFF)
    new_project = not os.path.isdir(project_path)
    project_notes = [n for n in ("Brief.md", "Decisions.md", "Gotchas.md") if not os.path.exists(os.path.join(project_path, n))]
    verb = "WOULD CREATE" if dry_run else "HANDOFF CREATED"
    print(f"{verb}: {project} / {name}")
    print(f"  handoff: {handoff}")
    print(f"  cwd: {cwd}")
    print(f"  chat: {chat or '(none)'}")
    if project_notes:
        print(f"  project notes added: {', '.join(project_notes)}")
    if dry_run:
        return

    write_new(handoff, new_handoff(vault, name, cwd, chat, now))
    for note in project_notes:
        write_new(os.path.join(project_path, note), from_template(vault, note, now, project))
    if new_project:
        home = os.path.join(vault, "Home.md")
        link = f"- [[Projects/{project}/Brief|{project}]]\n"
        text = vc.read_text(home) if os.path.isfile(home) else "# Maximuse Vault\n\n## Projects\n"
        if link not in text:
            # Add the link at the end of the "## Projects" section, or the end of the note.
            start = text.find("\n## Projects")
            end = text.find("\n## ", start + 1) if start >= 0 else -1
            if end < 0:
                text = text.rstrip("\n") + "\n" + link
            else:
                text = text[:end].rstrip("\n") + "\n" + link + text[end:]
            with open(home, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            print("  linked in Home.md under Projects")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--handoff", nargs="*", default=[])
    ap.add_argument("--fresh", nargs="*", default=[], help="replace this handoff with an empty one, once a step note closes it")
    ap.add_argument("--cwd")
    ap.add_argument("--project")
    ap.add_argument("--chat", default="", help="the chat's title, so resume can find the handoff by it")
    args = ap.parse_args()
    vault = vc.resolve_vault(args.vault)

    if args.fresh:
        done = fresh_handoff(vault, " ".join(args.fresh), args.cwd, " ".join(args.chat.split()), args.dry_run)
        sys.exit(0 if done else 1)

    scaffold(vault, args.dry_run)
    if args.handoff:
        name = vc.safe_name(" ".join(args.handoff))
        cwd = args.cwd or os.getcwd()
        project = vc.safe_name(args.project) or project_for(cwd)
        if not name:
            print("HANDOFF NAME EMPTY: give a name with at least one letter or digit.")
        else:
            start_handoff(vault, name, cwd, project, " ".join(args.chat.split()), args.dry_run)
    handoffs = vc.handoffs(vault) if os.path.isdir(vault) else []
    print(f"HANDOFFS FOUND: {len(handoffs)}")


if __name__ == "__main__":
    main()
