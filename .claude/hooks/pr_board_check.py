"""Claude Code PreToolUse hook: check the board before `gh pr create` runs.

Blocks the command (exit 2, reason on stderr for the agent) when the pull
request links no issue, or when a linked issue has no assignee or its card
is not In progress. The agent then runs the `board-sync` skill and retries.
Any other Bash command passes untouched. If GitHub cannot be reached, the
command is allowed, so the hook never stops work offline.
"""

import json
import re
import shlex
import subprocess
import sys

OWNER = "software-students-fall2026"
REPO = "final-project-JCDL"
PROJECT_NUMBER = 140
REF = re.compile(r"(?i)\b(close[sd]?|fix(?:e[sd])?|resolve[sd]?|part of)\s+#(\d+)\b")
QUERY = """
query($owner: String!, $repo: String!, $n: Int!) {
  repository(owner: $owner, name: $repo) {
    issue(number: $n) {
      state
      assignees(first: 5) { nodes { login } }
      projectItems(first: 10) {
        nodes {
          project { number }
          fieldValueByName(name: "Status") {
            ... on ProjectV2ItemFieldSingleSelectValue { name }
          }
        }
      }
    }
  }
}
"""


def body_files(command):
    """Return the paths given to --body-file / -F, if the command parses."""
    try:
        tokens = shlex.split(command)
    except ValueError:
        return []
    paths = []
    for i, tok in enumerate(tokens):
        if tok in ("--body-file", "-F") and i + 1 < len(tokens):
            paths.append(tokens[i + 1])
        elif tok.startswith("--body-file="):
            paths.append(tok.split("=", 1)[1])
    return paths


def pr_text(command):
    """The command itself plus any body file it names."""
    text = command
    for path in body_files(command):
        try:
            with open(path, encoding="utf-8") as handle:
                text += "\n" + handle.read()
        except OSError:
            pass
    return text


def linked_issues(text):
    """Map issue number -> 'closes' or 'part of', from the PR text."""
    issues = {}
    for verb, number in REF.findall(text):
        kind = "part of" if verb.lower() == "part of" else "closes"
        if issues.get(int(number)) != "closes":
            issues[int(number)] = kind
    return issues


def fetch_issue(number):
    """Return the issue's GraphQL data, or None if gh fails."""
    try:
        out = subprocess.run(
            [
                "gh",
                "api",
                "graphql",
                "-f",
                f"query={QUERY}",
                "-F",
                f"owner={OWNER}",
                "-F",
                f"repo={REPO}",
                "-F",
                f"n={number}",
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        ).stdout
        return json.loads(out)["data"]["repository"]["issue"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


def problems_for(number, issue):
    """List what is wrong with one linked issue on the board."""
    if issue is None:
        return []
    found = []
    if issue["state"] != "OPEN":
        found.append(f"#{number} is closed. Link an open issue instead.")
        return found
    if not issue["assignees"]["nodes"]:
        found.append(f"#{number} has no assignee.")
    statuses = [
        (item["fieldValueByName"] or {}).get("name")
        for item in issue["projectItems"]["nodes"]
        if item["project"]["number"] == PROJECT_NUMBER
    ]
    if not statuses:
        found.append(f"#{number} is not on the board.")
    elif statuses[0] not in ("In progress", "In review"):
        found.append(f"#{number} is in {statuses[0] or 'no column'}, not In progress.")
    return found


def main():
    """Read the hook input and decide whether `gh pr create` may run."""
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    command = (data.get("tool_input") or {}).get("command") or ""
    if not re.search(r"\bgh\s+pr\s+create\b", command):
        return 0

    issues = linked_issues(pr_text(command))
    if not issues:
        print(
            "Board check: this pull request links no issue. Run the board-sync "
            "skill, add a 'Closes #N' or 'Part of #N' line for every issue the "
            "work covers, then open the pull request again.",
            file=sys.stderr,
        )
        return 2

    problems = []
    for number in sorted(issues):
        problems += problems_for(number, fetch_issue(number))
    if problems:
        print(
            "Board check: fix these before opening the pull request. Run the "
            "board-sync skill, then try again.\n- " + "\n- ".join(problems),
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
