# EvalKit — Spec-Kit Setup Guide

This folder contains the exact text to paste into each Spec-Kit slash command
when bootstrapping the EvalKit project in its own repository.

## Order of Operations

```
1. Create + clone the new repo  →  evalkit
2. Install Spec-Kit              →  specify init --here --integration copilot
3. Run commands in this order:
   01-constitution  →  /speckit.constitution  (paste content of 01-constitution.md)
   02-specify       →  /speckit.specify       (paste content of 02-specify.md)
   03-clarify       →  /speckit.clarify       (paste content of 03-clarify.md — run 2x with different focus areas)
   04-plan          →  /speckit.plan          (paste content of 04-plan.md)
                    →  /speckit.tasks         (no input needed, just run)
                    →  /speckit.analyze       (no input needed, just run)
                    →  /speckit.implement     (no input needed, just run)
```

## Step 0 — Create the repo and install Spec-Kit

```bash
# 1. Create the new GitHub repo named "evalkit" and clone it locally
git clone https://github.com/YOUR_ORG/evalkit.git
cd evalkit

# 2. Install Spec-Kit (persistent, recommended)
pip3 install git+https://github.com/github/spec-kit.git

# 3. Initialize Spec-Kit for GitHub Copilot integration
specify init --here --integration copilot

# 4. Verify
specify check
```

After `specify init` completes, your AI coding agent will have access to
all `/speckit.*` slash commands. Open the `evalkit` folder in VS Code and
start with the files below in order.

---

## Files in this folder

| File | Spec-Kit Command | When to run |
|---|---|---|
| 01-constitution.md | `/speckit.constitution` | First — sets governing principles |
| 02-specify.md | `/speckit.specify` | Second — defines what to build |
| 03-clarify.md | `/speckit.clarify` | Third — resolve ambiguities (run 2x) |
| 04-plan.md | `/speckit.plan` | Fourth — tech stack + architecture |
| 05-tasks.md | `/speckit.tasks` | Fifth — no input, just run the command |
| 06-analyze.md | `/speckit.analyze` | Sixth — no input, just run the command |
| 07-implement.md | `/speckit.implement` | Last — no input, just run the command |
