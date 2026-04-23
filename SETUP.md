# SETUP.md — how to ship this repo this weekend

## Saturday AM (30 min) — repo setup

```bash
# 1. Unzip this folder somewhere permanent
cd ~/projects
unzip promptforge.zip
cd promptforge

# 2. Initialize git
git init
git add .
git commit -m "feat: initial v0.1 — client, prompts, eval, CI"

# 3. Create a new repo on GitHub (via website) named "promptforge"
#    Then link it:
git branch -M main
git remote add origin git@github.com:YOUR_USERNAME/promptforge.git
git push -u origin main
```

## Saturday PM (1 hr) — verify everything works locally

```bash
# Create a venv (one-time)
python3 -m venv .venv
source .venv/bin/activate

# Install
pip install -e ".[dev]"

# Run unit tests — should see "21 passed"
pytest

# Lint
ruff check src tests
```

## Sunday AM (1 hr) — run real evals

```bash
# Set your key
export OPENAI_API_KEY=sk-...

# Set a spending limit! Default is $0.50.
export PROMPTFORGE_MAX_COST_USD=0.50

# Run the full eval suite (costs ~$0.01, takes ~15 seconds)
python examples/03_eval_suite.py > eval_output.md 2>&1

# Open eval_output.md in a markdown viewer or VS Code preview.
# Take a screenshot of the results table.
# Save the screenshot as docs/eval_screenshot.png
```

## Sunday PM (1 hr) — hook up CI and polish

```bash
# 1. In GitHub, go to Settings → Secrets and variables → Actions
#    Add a repo secret named: OPENAI_API_KEY
#    Set its value to your sk-... key

# 2. IMPORTANT: In OpenAI dashboard, set a $5 hard limit on your key
#    so CI runs can never blow up your bill:
#    https://platform.openai.com/account/limits

# 3. Create a test PR to see the eval comment appear:
git checkout -b test-ci-eval
# make a trivial change, e.g., edit README
echo "" >> README.md
git add README.md
git commit -m "test: trigger eval workflow"
git push -u origin test-ci-eval
# Open a PR on GitHub. The "Eval" workflow will run. When it completes,
# you'll see a comment on the PR with the eval results.
# Take a screenshot of this comment. Embed it in README.md.
```

## Sunday evening — ship

```bash
# Tag a release
git tag -a v0.1.0 -m "v0.1.0 — initial public release"
git push --tags

# Merge the test PR into main (or close it)

# Optional — publish to PyPI (requires account + token):
# pip install build twine
# python -m build
# twine upload dist/*
```

## What to update before pushing to GitHub

Search the repo for `sarthakadh` (my placeholder GitHub username guess) and
replace with your actual username. Files to update:

- `pyproject.toml` — the `[project.urls]` section
- `README.md` — the badge URLs and clone command
- `src/promptforge/eval/report.py` — the attribution link at the bottom

```bash
# One-liner to do all of it (replace YOUR_GITHUB_USERNAME):
find . -type f \( -name "*.md" -o -name "*.toml" -o -name "*.py" \) \
  -not -path "./.venv/*" -not -path "./.git/*" \
  -exec sed -i 's/sarthakadh/YOUR_GITHUB_USERNAME/g' {} \;
```

## Safety checklist before going public

- [ ] `.env` is in `.gitignore` (it is — double-check)
- [ ] No API keys committed anywhere (`git log -p | grep -i "sk-"`)
- [ ] OpenAI spend limit set to $5-10 on your account
- [ ] `PROMPTFORGE_MAX_COST_USD=0.50` is the default in CI workflow (it is)
- [ ] Repo is set to Public on GitHub
- [ ] README links all work

## The email (send Monday morning)

Once the repo is live and the PR comment screenshot is in the README, send
Scott the email we drafted. Update the link:

> "I spent this weekend building [promptforge](https://github.com/YOUR_USERNAME/promptforge) —
> a Python SDK for prompt versioning, multi-provider LLM routing, and automated
> eval-in-CI with cost-aware safety rails..."
