# CLAUDE.md

This file provides guidance for AI assistants (e.g., Claude Code) working in this repository.

## Repository Overview

This is a minimal test repository owned by **TurdFerguhson**. As of the initial commit (2022-07-19), it contains only a `README.md` with a single heading. There is no application code, build system, or test suite yet.

## Repository Structure

```
/
├── README.md       # Project title placeholder ("# test")
└── CLAUDE.md       # This file
```

## Git Workflow

### Branches

| Branch | Purpose |
|--------|---------|
| `main` | Default/primary branch on remote |
| `master` | Local default branch |
| `claude/*` | AI-generated feature branches |

### Branch Naming Convention

AI assistant branches must follow the pattern:

```
claude/<short-description>-<session-id>
```

Example: `claude/add-claude-documentation-5aoky`

### Commit Conventions

- Use clear, imperative commit messages (e.g., `Add authentication module`, `Fix null pointer in user service`)
- Reference issue numbers when applicable
- Keep commits focused and atomic

### Push Workflow

```bash
git push -u origin <branch-name>
```

- Always push to the designated `claude/` branch, never directly to `main` or `master`
- If a push fails due to a network error, retry up to 4 times with exponential backoff (2s, 4s, 8s, 16s)

## Development Guidelines

Since this repository is currently a blank slate, follow these conventions when adding code:

### General

- Keep the codebase simple; avoid over-engineering
- Prefer editing existing files over creating new ones where reasonable
- Do not add documentation files (README updates, extra `.md` files) unless explicitly requested
- Do not introduce security vulnerabilities (SQL injection, XSS, command injection, etc.)

### Adding New Code

When a language/framework is established for this project, update this file with:
- Build commands (`npm run build`, `make`, `cargo build`, etc.)
- Test commands and how to run them
- Linting/formatting tools and configurations
- Environment variable requirements
- Dependency installation steps

## Working With This Repository

### Before Making Changes

1. Confirm you are on the correct `claude/` branch
2. Read any relevant existing files before modifying them
3. Check `git status` and `git log` to understand current state

### After Making Changes

1. Stage specific files (avoid `git add -A` to prevent accidentally committing secrets)
2. Write a descriptive commit message
3. Push to the designated branch with `git push -u origin <branch-name>`

## Notes for AI Assistants

- This repository has a single commit and no CI/CD pipelines configured yet
- There is no `.gitignore` — add one as needed if files are created that should not be tracked
- The `README.md` is a placeholder; update it to reflect the project once a purpose is established
- Do not push to `main`/`master` without explicit user permission
