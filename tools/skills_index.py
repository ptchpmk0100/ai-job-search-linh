#!/usr/bin/env python3
"""Generate SKILLS_INDEX.md from repository skills and commands.

The index is a description file only. It does not define, enable or change any skill: the SKILL.md
and command files do that. It is rebuilt from them, so never edit it by hand.

  python3 tools/skills_index.py             write SKILLS_INDEX.md (only when the content changed)
  python3 tools/skills_index.py --check     exit 1 when the repo part of the file is out of date
  python3 tools/skills_index.py --include-user
                                            explicitly add user-level skills in ~/.claude/skills
  python3 tools/skills_index.py --hook      Claude Code PostToolUse hook: read the hook payload on stdin
                                            and refresh the index only when a skill or command file
                                            was just written. Always exits 0; never blocks a tool call.

Default sources: .claude/commands/*.md, .claude/skills/*/SKILL.md and
.agents/skills/*/SKILL.md. User-level skills are machine-specific and included only by explicit opt-in;
they remain ignored by --check.
Standard library only (the Python-test CI job has no PyYAML).
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX_NAME = "SKILLS_INDEX.md"
USER_BEGIN = "<!-- user-skills:begin -->"
USER_END = "<!-- user-skills:end -->"
SUMMARY_MAX = 200
TRIGGER_MAX = 150

BLOCK_MARKERS = {"|", ">", "|-", ">-", "|+", ">+"}
KEY_RE = re.compile(r"^([A-Za-z0-9_-]+):\s*(.*)$")


def parse_frontmatter(text: str) -> dict:
    """Top-level scalar keys of a YAML frontmatter block. Lists and nested maps are ignored."""
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end == -1:
        return {}
    lines = text[4:end].split("\n")
    out, i = {}, 0
    while i < len(lines):
        m = KEY_RE.match(lines[i])
        if not m:
            i += 1
            continue
        key, value = m.group(1), m.group(2).strip()
        i += 1
        cont = []
        while i < len(lines) and (not lines[i].strip() or lines[i][:1] in (" ", "\t")):
            cont.append(lines[i].strip())
            i += 1
        if value in BLOCK_MARKERS:
            out[key] = " ".join(c for c in cont if c)
        elif value == "" and cont:
            # either a nested map/list (ignored) or a plain scalar continued on indented lines
            if any(c.startswith("- ") or KEY_RE.match(c) for c in cont if c):
                continue
            out[key] = " ".join(c for c in cont if c)
        else:
            if value[:1] in ('"', "'") and value[-1:] == value[:1] and len(value) >= 2:
                try:
                    value = json.loads(value) if value[0] == '"' else value[1:-1]
                except ValueError:
                    value = value[1:-1]
            elif value[:1] not in ('"', "'"):
                value = re.sub(r"\s+#.*$", "", value)  # YAML trailing comment on a plain scalar
            out[key] = " ".join([value] + [c for c in cont if c]).strip()
    return out


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def cap(text: str, limit: int) -> str:
    text = squash(text)
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:- ")
    return cut + "..."


def first_sentence(text: str) -> str:
    text = squash(text)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"(\[/])", text, maxsplit=1)
    return parts[0] if parts else text


def triggers(description: str) -> str:
    """The explicit 'Triggers on:' list, else the first 'Use when ...' sentence."""
    text = squash(description)
    m = re.search(r"Triggers? on(?: keywords like)?:\s*(.+)$", text)
    if m:
        return cap(m.group(1), TRIGGER_MAX)
    m = re.search(r"\bUse (?:this skill )?(when(?:ever)?\b.*?)(?<=[.!?])(?:\s|$)", text)
    return cap(m.group(1), TRIGGER_MAX) if m else ""


def cell(text: str) -> str:
    return squash(text).replace("|", "\\|")


def link(path: Path, base: Path) -> str:
    try:
        rel = path.relative_to(base).as_posix()
        return f"[`{rel}`]({rel})"
    except ValueError:
        return f"`~/{path.relative_to(Path.home()).as_posix()}`"


def read_skill(path: Path) -> dict:
    fm = parse_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
    desc = fm.get("description", "")
    return {
        "name": fm.get("name") or path.parent.name,
        "folder": path.parent.name,
        "summary": cap(first_sentence(desc), SUMMARY_MAX) if desc else "",
        "triggers": triggers(desc),
        "enabled": fm.get("enabled", "true").lower() != "false",
        "has_name": bool(fm.get("name")),
        "path": path,
    }


def read_command(path: Path) -> dict:
    first = ""
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip():
            first = line.strip()
            break
    title = re.sub(r"^#+\s*", "", first)
    m = re.match(r"^/\S+\s+-\s+(.*)$", title)
    summary = m.group(1) if m else title
    return {"name": path.stem, "summary": cap(summary, SUMMARY_MAX), "path": path}


def collect(root: Path, home: Path, include_user: bool) -> dict:
    commands = [read_command(p) for p in sorted((root / ".claude" / "commands").glob("*.md"))]
    project = [read_skill(p) for p in sorted((root / ".claude" / "skills").glob("*/SKILL.md"))]
    portals = [read_skill(p) for p in sorted((root / ".agents" / "skills").glob("*/SKILL.md"))]
    user = []
    if include_user:
        user = [read_skill(p) for p in sorted((home / ".claude" / "skills").glob("*/SKILL.md"))]
    for group in (commands, project, portals, user):
        group.sort(key=lambda e: e["name"].lower())
    return {"commands": commands, "project": project, "portals": portals, "user": user}


def render(data: dict, root: Path) -> str:
    c, p, a, u = data["commands"], data["project"], data["portals"], data["user"]
    out = [
        "# Skills and commands index",
        "",
        "> **Navigation aid only.** Generated by `tools/skills_index.py` from the files linked below. It does not "
        "define, enable or change any skill: the `SKILL.md` and command files do that. Do not edit this file by "
        "hand; changes are overwritten.",
        ">",
        "> Refresh: `python3 tools/skills_index.py` | Verify: `python3 tools/skills_index.py --check`",
        "",
        f"**At a glance:** {len(c)} commands | {len(p)} project skills | {len(a)} portal search skills",
        "",
        "## Contents",
        "",
        "1. [Project commands](#project-commands)",
        "2. [Project skills](#project-skills)",
        "3. [Portal search skills](#portal-search-skills)",
        "4. [Notes found while indexing](#notes-found-while-indexing)",
        "",
        "## Project commands",
        "",
        "Typed as `/<name>` in this repo. Files: `.claude/commands/`.",
        "",
        "| Command | What it does | Source |",
        "|---|---|---|",
    ]
    for e in c:
        out.append(f"| `/{e['name']}` | {cell(e['summary'])} | {link(e['path'], root)} |")
    out += ["", "## Project skills", "",
            "Loaded by Claude when the request matches, or invoked by name. Files: `.claude/skills/`.", "",
            "| Skill | What it does | Triggers / use when | Source |", "|---|---|---|---|"]
    for e in p:
        out.append(f"| `{e['name']}` | {cell(e['summary']) or '_no description_'} | {cell(e['triggers']) or '-'} | "
                   f"{link(e['path'], root)} |")
    out += ["", "## Portal search skills", "",
            "Job-portal CLIs used by `/scrape` and `/daily`. Files: `.agents/skills/`.", "",
            "| Skill | Status | What it does | Source |", "|---|---|---|---|"]
    for e in a:
        status = "enabled" if e["enabled"] else "disabled"
        out.append(f"| `{e['name']}` | {status} | {cell(e['summary']) or '_no description_'} | "
                   f"{link(e['path'], root)} |")

    notes = []
    for e in p + a + u:
        if not e["summary"]:
            notes.append(f"`{e['name']}`: no description in its frontmatter.")
        if not e["has_name"]:
            notes.append(f"`{e['folder']}`: no `name` in its frontmatter; the folder name is shown.")
        elif e["name"] != e["folder"]:
            notes.append(f"`{e['name']}`: lives in the folder `{e['folder']}`.")
    skill_names = {e["name"] for e in p + a}
    for e in c:
        if e["name"] in skill_names:
            notes.append(f"`{e['name']}` exists both as a command and as a skill.")
    out += ["", "## Notes found while indexing", ""]
    out += [f"- {n}" for n in notes] or ["- none"]

    if u:
        out += ["", USER_BEGIN, "", "## User-level skills on this machine", "",
                "Outside the repo (`~/.claude/skills/`), available in every project on this machine. "
                "Machine-specific; not compared by `--check`.", "",
                "| Skill | What it does | Source |", "|---|---|---|"]
        for e in u:
            out.append(f"| `{e['name']}` | {cell(e['summary']) or '_no description_'} | "
                       f"`~/.claude/skills/{e['folder']}/SKILL.md` |")
        out += ["", USER_END]
    return "\n".join(out) + "\n"


def strip_user(text: str) -> str:
    """Remove the machine-specific block and normalise trailing whitespace, for --check."""
    text = re.sub(rf"\s*{re.escape(USER_BEGIN)}.*?{re.escape(USER_END)}\s*", "\n", text, flags=re.S)
    return text.rstrip() + "\n"


def build(root: Path, home: Path, include_user: bool = False) -> str:
    return render(collect(root, home, include_user), root)


def write_index(root: Path, home: Path, include_user: bool = False) -> bool:
    target = root / INDEX_NAME
    new = build(root, home, include_user)
    old = target.read_text(encoding="utf-8") if target.exists() else None
    if old == new:
        return False
    target.write_text(new, encoding="utf-8")
    return True


def is_skill_file(path: Path, root: Path, home: Path) -> bool:
    try:
        path = path.resolve()
    except OSError:
        return False
    for base, patterns in (
        (root, (".claude/skills/*/SKILL.md", ".agents/skills/*/SKILL.md", ".claude/commands/*.md")),
        (home, (".claude/skills/*/SKILL.md",)),
    ):
        try:
            rel = path.relative_to(base.resolve())
        except ValueError:
            continue
        if any(rel.match(pat) and len(rel.parts) == len(Path(pat).parts) for pat in patterns):
            return True
    return False


def run_hook(root: Path, home: Path, include_user: bool = False) -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        tool_input = payload.get("tool_input") or {}
        file_path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        if file_path and is_skill_file(Path(file_path), root, home):
            write_index(root, home, include_user)
    except Exception as exc:  # a hook must never block or break a tool call
        print(json.dumps({"systemMessage": f"skills_index hook skipped: {type(exc).__name__}: {exc}"}))
    return 0


def main(argv: list) -> int:
    root, home = ROOT, Path.home()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="verify the repository index is current")
    parser.add_argument("--hook", action="store_true", help="run as a PostToolUse hook")
    parser.add_argument("--include-user", action="store_true",
                        help="include machine-specific skills from ~/.claude/skills")
    args = parser.parse_args(argv)
    if args.hook:
        return run_hook(root, home, args.include_user)
    if args.check:
        target = root / INDEX_NAME
        if not target.exists():
            print(f"{INDEX_NAME} is missing. Run: python3 tools/skills_index.py")
            return 1
        want = strip_user(build(root, home, include_user=False))
        have = strip_user(target.read_text(encoding="utf-8"))
        if want != have:
            print(f"{INDEX_NAME} is out of date. Run: python3 tools/skills_index.py")
            return 1
        print(f"{INDEX_NAME}: up to date")
        return 0
    changed = write_index(root, home, args.include_user)
    print(f"{INDEX_NAME}: {'updated' if changed else 'unchanged'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
