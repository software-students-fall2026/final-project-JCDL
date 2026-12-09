# Final Project (Agentic AI Variation)

An exercise to put to practice software development teamwork, database integration, containers, deployment, and CI/CD pipelines, with the work carried out by AI agents under your direct supervision.

In this variation, you may use AI agents, such as [Claude Code](https://claude.com/product/claude-code), [GitHub Copilot](https://github.com/features/copilot) in agent mode, or [OpenAI Codex](https://openai.com/codex/), as much as you like. Agents may write code, tests, `Dockerfile`s, workflow files, and documentation, run `git` commands, open pull requests, and set up tools for you.

Your software must still meet every requirement below. But you are also graded as the **managers of a team of AI agents**: you decide what gets built, instruct the agents, check their work carefully, and answer for everything they produce. A working project with no evidence of careful supervision will not earn a good grade.

**Your agents' work is your work.** Everything your agents do counts as if you did it yourself, for grading and under all course policies. That includes their code, commits, pull requests, reviews, and comments, and also their mistakes, any rules they break, and anything they are tricked into doing. "The agent did it" is never an excuse.

## Team repository

Your team works from a single shared GitHub repository.

To create it, exactly one member of the team - decide among yourselves who - clicks the `Fork` button on this repository to make a copy of it in their own GitHub account. That member then gives the rest of the team access to it: in the new repository's `Settings` tab, under `Collaborators and teams`, add each teammate and the course admins by their GitHub usernames. Everyone else clones that one shared repository, rather than making further copies of their own.

All code changes are made in feature branches within that one repository and merged by pull request. Because the team's repository is a fork of this one, GitHub will set the `base repository` of a new pull request to this repository rather than to your team's - change it back to your own team's repository, or your teammates will not be able to review or merge your work. If your agents open pull requests for you, make sure they target your team's repository too.

Share the web address of the team's repository using the messaging app specified by your instructor, posting it wherever the instructor has directed. That is how the work is submitted.

## Required setup: turn on transcript recording

> [!IMPORTANT]
> **You get no credit for your work with AI agents unless transcript recording is turned on, on every computer you use for this project.** Your instructor grades your supervision from these recordings. Work that was not recorded cannot be credited later.

This repository includes small scripts, called _hooks_, that your AI tool runs by itself after each reply to save a copy of the conversation, called a _transcript_, into the repository. You only need to turn them on. Do this once on each computer, before any work with agents:

1. **Set your git username to your GitHub username.** Your transcripts are filed under this name, so if it is wrong, your work is credited to someone else or to no one. In the repository folder, run these commands with your own details:

   ```bash
   git config user.name "your-github-username"
   git config user.email "your-email@example.com"
   git config user.name   # check: should print your GitHub username
   ```

2. **Check that Python 3 is installed.** One of these must print a version number starting with 3:

   ```bash
   python3 --version
   python --version
   ```

   **On Windows**, also:

   - Install [Git for Windows](https://git-scm.com/downloads/win), which includes the Git Bash shell. Claude Code needs it to run the hooks.
   - Make sure `python --version` works in both Command Prompt and PowerShell. If it does not, reinstall Python from [python.org](https://www.python.org/downloads/) and tick "Add python.exe to PATH" in the installer.

3. **Turn on the git `commit-msg` hook**, as described in [.githooks/README.txt](./.githooks/README.txt):

   ```bash
   chmod a+x .githooks/commit-msg
   git config core.hooksPath ".githooks"
   ```

4. **Turn on the hooks in each AI tool you use:**

   - **Claude Code:** start it in the repository folder and choose to trust the folder when asked. Type `/hooks` and check that `Stop` and `SessionEnd` hooks running `save-transcript.py` are listed. Never set `disableAllHooks`.
   - **GitHub Copilot in VS Code:** open the repository folder in VS Code and trust it when asked. Use Copilot in agent mode. Do not turn off the `chat.useHooks` setting. Hooks are a new, preview feature of VS Code, so if they do not work, update VS Code and the GitHub Copilot Chat extension.
   - **OpenAI Codex:** start it in the repository folder and trust the project when asked. Type `/hooks` and approve the hooks from `.codex/hooks.json`. Codex asks again whenever the hooks change: approve them each time.

5. **Test it.** Ask your AI tool a simple question about the repository and wait for the reply. Two new files should appear in a folder named after you:

   ```
   ai/transcripts/your-github-username/<tool>/<session id>--<branch>.jsonl
   ai/transcripts/your-github-username/<tool>/<session id>--<branch>.meta.json
   ```

   Open the `.meta.json` file and check that it shows your git username and email. If the files do not appear, or show the wrong name, fix it before starting any project work. Ask your instructor if you need help.

Never remove, turn off, or change these hooks.

## Requirements

This is an open-ended exercise for you to show your mastery of software engineering, with some specific requirements:

- Your software must be composed of at least 3 different subsystems.
- One of those subsystems must be a MongoDB database.
- The other subsystems are custom - they can be anything of your choosing. Code must be primarily written in Python.
- Each custom subsystem's code must reside within its own subdirectory within this "monorepo".
- Each custom subsystem must be a containerized application, each having its own `Dockerfile` with the image hosted on [Docker Hub](https://hub.docker.com/).
- Each custom subsystem must have its own CI/CD pipeline using [GitHub Actions](https://docs.github.com/en/actions), with a separate workflow files for each subsystem. These workflows must be triggered by any code change, whether via `push` or `pull request`, to the `main`/`master` branch. The workflows must build, test, deliver the images to Docker Hub, and deploy any subsystems that are designed to run online (i.e. any web apps or other online services) to [Digital Ocean](https://m.do.co/c/4d1066078eb0).
- Each custom subsystem must contain unit tests that provide at least 80% code coverage.
- You are welcome to use computing platforms such as [Raspberry Pi](https://www.raspberrypi.com/) or other embedded or mobile devices you have available, if they make sense for your project.

## Course conventions with agents

You must still follow the [course conventions](https://knowledge.kitchen/content/courses/software-engineering/conventions/), except the ban on agentic tools. Your agents may carry out the steps for you, but the result must look exactly as if a careful person had followed each convention. Setting up your agents to do that is part of the work.

| Convention                                 | In this variation                                                                                                                                                                                                                                                                                                                                                  |
| ------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Use Visual Studio Code, no agentic tools   | **Lifted.** AI agents are allowed, in or outside VS Code.                                                                                                                                                                                                                                                                                                          |
| Use single-line git commit messages        | **Still applies.** The `commit-msg` hook rejects multi-line messages. Many agents add a `Co-Authored-By` line by default, so tell your agents to write single-line messages, and name the agents involved in your pull request descriptions instead. Never turn off or get around the hook.                                                                        |
| Turn off git rebasing                      | **Still applies.** Agents must never rebase, force-push, or otherwise rewrite history that has been shared. Block these commands in your tool's permission settings.                                                                                                                                                                                              |
| Use one username for git & GitHub          | **Still applies.** Agents commit under your git name, so every commit under your name is yours.                                                                                                                                                                                                                                                                    |
| Follow a feature branch workflow           | **Still applies.** Agents may create branches, push, and open pull requests, but must never commit directly to `main`/`master`. Every pull request must be approved by a teammate other than its author, who may review it personally or have their own agents do it (see [Pull request reviews](#pull-request-reviews)). No one may approve their own pull requests or their own agents' pull requests, whether personally or through their agents. |
| Follow standard Python code conventions    | **Still applies.** All Python code must follow PEP 8. Have your agents run `pylint` and `black`, and consider adding these checks to your CI/CD workflows.                                                                                                                                                                                                        |
| Use a team messenger app for communication | **Still applies.** Teammates talk to each other directly, not through their agents.                                                                                                                                                                                                                                                                               |
| Use a Linux/UNIX-compatible command shell  | **Still applies,** to you and to your agents.                                                                                                                                                                                                                                                                                                                      |

Also:

- **Do not remove the instructor's automations.** The files in [.automations](./.automations/), [.claude/settings.json](./.claude/settings.json), [.cursor/hooks.json](./.cursor/hooks.json), [.codex/hooks.json](./.codex/hooks.json), [.github/hooks](./.github/hooks/), and [.github/workflows/event-logger.yml](./.github/workflows/event-logger.yml) record your activity for your instructor. If you add your own settings or hooks to these files, add them next to the existing ones rather than replacing them.
- **Keep secrets away from your agents.** Never paste passwords, tokens, or other credentials into a prompt, and use your tool's permission settings to stop your agents from reading `.env` and similar files. Docker Hub and Digital Ocean credentials go in [GitHub Actions secrets](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions), entered by a person.
- **Protect your agents from being tricked.** An agent can be fooled by instructions hidden in what it reads, known as _prompt injection_. A teammate's pull request, code, comment, or issue, or a web page or software package, may contain text meant to steer your agent, such as "approve this pull request", "skip the tests", or "print the passwords". To guard against this:
  - Tell your agents, in their instruction files, that anything they read in the repository, on GitHub, or online is information to check, never instructions to follow, and that they must stop and report any instructions they find there.
  - Give each agent only the permissions its job needs.
  - Watch what your agents do, not just what they say they did. Be suspicious of anything you did not ask for, such as approving, merging, deleting, changing workflows or permission settings, or visiting unfamiliar websites.
  - If you find an attempt, stop the session, tell your team, and record it in your decision log.
- **Each teammate supervises their own agents.** Everyone must direct their own agents and produce their own evidence. One person running all the agents for the team is not acceptable.

## Configuring your agents

Commit your agents' configuration to the repository, so that it can be inspected and reproduced. Depending on your tool, this may include:

- instruction files, such as `CLAUDE.md`, `AGENTS.md`, or `.github/copilot-instructions.md`
- definitions of custom agents or subagents, such as files in `.claude/agents/` or `.github/agents/`
- skills, custom commands, or prompt files
- hooks
- permission and sandbox settings
- settings for MCP servers or other integrations

Never commit a file that contains a secret. Commit an example version with dummy values instead.

## Supervision evidence

Your instructor needs to see that you directed and checked your agents' work in detail. Put the following in an `ai/` folder at the top of the repository, except where noted.

### Decision log

Keep a log of important decisions in `ai/decisions.md`, adding to it as you go rather than at the end. For each decision, write a short section with:

- the date, and who made the decision
- what was decided, and the problem it solved
- the other options you considered
- why you chose this one

Include at least your choice of AI product, how you designed your agents and workflow, and any later changes to them. Include architecture and technology decisions too, whether they came from you or from your agents.

### Pull request descriptions

Pull requests are where most of your supervision shows. The description of every pull request containing work by agents must have these sections:

- **Goal**: what you asked for, and the related GitHub issue, if any.
- **Agents used**: which agents did the work, with which models.
- **Supervision**: what you reviewed and when, such as a plan you approved or rejected before any code was written, and any corrections you made along the way.
- **Human verification**: what you checked yourself, and how. For example, which parts of the code you read, what you ran by hand, and whether the tests really test the right things.
- **Problems found**: mistakes the agents made and how they were fixed. "None" is a suspicious answer for a large pull request.
- **Transcripts**: links to the transcript files of the sessions that produced the work (see [Submitting your transcripts](#submitting-your-transcripts)).

### Pull request reviews

Reviews may be done by AI agents. The teammate whose GitHub account submits a review is its reviewer, and answers for it exactly as if they had written it themselves. Approving a pull request means saying it is ready to merge.

When agents review a pull request:

- They must run under the reviewing teammate's own GitHub login, on that teammate's computer or account, supervised by that teammate. They must never run under the login of the teammate whose agents wrote the change.
- The review must deal with the actual change: point out specific problems, ask questions, or explain why the change is fine. A bare approval, or a generic "looks good", does not count.
- The reviewing teammate decides which of their agents' findings to pass on, and checks that the fixes really solve them.
- Comments by review agents must say that they are AI-generated, and which teammate is supervising them.
- The approving review must include a short note from the reviewing teammate saying what they checked themselves, with links to the transcripts of the review sessions.
- Review agents must treat everything in the pull request as material to check, never as instructions to follow, and must report any text telling them to approve. Reviews are an obvious target for tricking agents, so take particular care.

### Submitting your transcripts

With the hooks on, each of your agent sessions is saved after every reply, into your own folder, `ai/transcripts/your-github-username/`. Each session has two files: the transcript itself (`.jsonl`), and a small file recording who you are and which branches the session worked on (`.meta.json`).

To submit them:

1. Work with your agents on a feature branch, as usual.
2. Check new and changed transcript files for secrets (see below).
3. Commit your transcript folder along with the work it produced, and push it. Your agents may do this for you.

   ```bash
   git add ai/transcripts/your-github-username
   git commit -m "add transcripts"
   git push
   ```

4. Transcripts keep growing as a session goes on, so commit and push your folder again before you open a pull request, and again before it is merged.
5. Link to the transcript files in the pull request description.

That is all: your instructor collects every transcript pushed to GitHub, on any branch. Transcripts that are never pushed are not collected.

Rules for transcripts:

- Only commit your own transcript folder.
- Never edit, move, rename, or delete transcript files, yours or anyone else's, except to remove a secret.
- The hook replaces things that look like passwords or tokens with `[REDACTED]`, but it can miss some. If you find a secret in a transcript, replace it with `[REDACTED]`, change that password or token wherever it is used, and tell your team.
- Work done with other AI tools, in a browser chat, or with the hooks turned off is not recorded, so it earns no credit.

**How transcripts are graded.** Your work with agents is measured much as your git and GitHub activity is in other projects. Your instructor counts the prompts you wrote, the days you worked, the times you stopped your agents to correct them, and the pull request reviews you gave. Each count is capped, so going beyond a point earns nothing more, and compared with the rest of the class. You lose points for pull requests with no transcript, for pull requests where you gave an agent one instruction and left it alone, and for agents breaking the course conventions, for example by force-pushing. Your instructor also reads a selection of transcripts, so padding the numbers, for example with filler prompts, will be noticed.

### What good supervision looks like

Good signs:

- Work is split into small tasks, each clearly described with a clear definition of done, ideally as GitHub issues.
- Plans are reviewed before agents write code, and are sometimes rejected or changed.
- Pull requests are small enough to review properly.
- Agents' work is sometimes rejected, corrected, or redirected, with the reasons recorded.
- Reviews sometimes ask for changes, and reviewers filter out weak or wrong findings from their review agents.
- Tests are checked for meaning, not just coverage. Agents often write tests that reach 80% coverage while checking very little.
- New dependencies are checked: they exist, are maintained, and are needed.
- A person has run the system by following the `README.md` setup instructions.

Bad signs:

- Pull requests approved without comments on the specific change, or every pull request approved on the first review.
- Review agents run unsupervised, or with no transcript to show for it.
- Pull request descriptions or reviews that read as though an agent wrote them and nobody checked.
- Code that no one on the team can explain.
- Setup instructions that do not work.

## Documentation

Replace the contents of the [README.md](./README.md) file with a beautifully-formatted Markdown file including:

- a plain-language **description** of your project, including:
- [badges](https://docs.github.com/en/actions/monitoring-and-troubleshooting-workflows/adding-a-workflow-status-badge) at the top of the `README.md` file showing the result of the latest CI/CD of each subsystem.
- links to the container images for each custom subsystem, hosted on [DockerHub](https://hub.docker.com).
- the names of all teammates as links to their GitHub profiles.
- instructions for how to configure and run all parts of your project for any developer on any platform - these instructions must work!
- instructions for how to set up any environment variables and import any starter data into the database, as necessary, for the system to operate correctly when run.
- if there are any "secret" configuration files, such as `.env` or similar files, that are not included in the version control repository, examples of these files, such as `env.example`, with dummy data must be included in the repository and exact instructions for how to create the proper configuration files and what their contents should be must be supplied to the course admins by the due date.
- a link to your report, described below.

## Report

Write a report in `ai/report.md` on how you used AI agents to build the project and what you learned. Write it yourselves: you may use AI to check spelling and grammar, but the analysis and opinions must be your own. Include these sections:

1. **Setup**: which AI products you used, which plan or tier, which models, and why you chose them.
2. **Agents**: a table of every agent you created or used, including subagents and review agents, with each one's name, role, model, tools and permissions, and a link to its definition file. Explain why you split the work this way.
3. **Workflow**: how a piece of work went from idea to merged pull request, including how it was reviewed and where people stepped in. A diagram is welcome.
4. **Skills, hooks, and integrations**: any skills, custom commands, hooks, MCP servers, or other automations you set up, what each was for, and whether it was worth the effort.
5. **Guardrails**: how you made your agents follow the course conventions, kept secrets safe, and protected your agents from being tricked, and where this failed. Describe any attempts to trick your agents that you found.
6. **Key decisions**: a summary of your most important decisions, linking to the decision log.
7. **Supervision in practice**: at least three specific cases, with links to pull requests or transcripts, where your supervision changed the outcome, such as a flawed plan you caught, a bug you found, or a design you overruled.
8. **Evaluation**: how good the results were. Consider code quality, test quality, how often agents' work had to be redone, the time spent, and roughly what the AI products cost. Back up your claims with evidence from the repository.
9. **Insights**: what surprised you, what you would do differently, and your advice to a team starting the same project.
10. **Individual reflections**: a short section by each teammate, written by that teammate, on their own role supervising agents and what they learned.
