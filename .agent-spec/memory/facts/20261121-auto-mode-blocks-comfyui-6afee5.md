---
id: 20261121-auto-mode-blocks-comfyui-6afee5
type: gotcha
subject: Auto mode blocks ComfyUI runs
created: 2026-11-21
source: SESSION-SNAPSHOT 2026-11-21
---
Claude Code's auto-mode permission check refused both a ComfyUI server and the in-process runner data/models/comfyui/run_workflow.py, so long renders go to the operator's terminal unless they add an allow rule.
