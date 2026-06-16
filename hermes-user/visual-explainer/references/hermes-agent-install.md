# Hermes Agent installation notes

Use this when a user asks to install `nicobailon/visual-explainer` for Hermes Agent specifically.

## Install from GitHub into Hermes

```bash
rm -rf /tmp/visual-explainer
git clone --depth 1 https://github.com/nicobailon/visual-explainer.git /tmp/visual-explainer

mkdir -p ~/.hermes/skills
rm -rf ~/.hermes/skills/visual-explainer
cp -R /tmp/visual-explainer/plugins/visual-explainer ~/.hermes/skills/visual-explainer

# Optional prompt templates for reference; Hermes skills are the important part.
mkdir -p ~/.hermes/prompts/visual-explainer
cp -R /tmp/visual-explainer/plugins/visual-explainer/commands/. ~/.hermes/prompts/visual-explainer/
```

## Verify

```bash
hermes skills list | grep -i visual-explainer
```

Then load the skill with `skill_view(name="visual-explainer")` in the current session and follow its rendering workflow.

## Output/opening convention

The skill's default output path is `~/.agent/diagrams/<descriptive-name>.html`. On macOS, open normally with:

```bash
open ~/.agent/diagrams/<descriptive-name>.html
```

If the user explicitly asks for Vivaldi, use:

```bash
open -a Vivaldi ~/.agent/diagrams/<descriptive-name>.html
```

## Pitfalls

- The upstream repo is packaged as a cross-harness skill under `plugins/visual-explainer/`; there is no root-level `plugin.yaml` for Hermes to install directly.
- Do not treat the Claude marketplace install instructions as Hermes instructions.
- If this skill was just installed during the session, explicitly load it before generating the page so its design constraints apply.