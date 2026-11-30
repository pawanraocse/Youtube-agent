"""Run one ComfyUI API-format workflow in-process and exit. No server, no network port.

Usage (cwd = a ComfyUI checkout):
    <that checkout's venv python> -I -B scripts/comfy_run.py <workflow.json> <dirs root> <extra paths yaml> [vram fraction]

The presenter renderers (studio/providers/presenter.py) call it inside the memory guard. ComfyUI's
input, output, temp and user directories are redirected under <dirs root> and the extra
custom-node folder (scripts/comfy_nodes) comes in through <extra paths yaml>, so nothing inside
the checkout is written; `-I -B` keeps Python from writing bytecode there either. Flags as in the
Task 5 bake-off (data/models/bakeoff/longcat/run_workflow.py): no node cache, 1 GB of VRAM
reserved for the desktop, and no pinned host memory (22.1 GB -> 3.9 GB of RAM for LongCat).
The optional vram fraction caps this process's share of the card (Wan2.2-I2V-A14B runs at 0.93, as
in its 2026-11-30 spike): on WSL the driver pages VRAM into host RAM past the card rather than fail.
"""
import asyncio
import json
import os
import sys
import time

sys.path.insert(0, os.getcwd())  # ComfyUI's modules live in the working directory, not beside this script

wf_path, root, extra = sys.argv[1], sys.argv[2], sys.argv[3]
vram_fraction = float(sys.argv[4]) if len(sys.argv) > 4 else None
sys.argv = [sys.argv[0], "--cache-none", "--reserve-vram", "1.0", "--disable-auto-launch", "--disable-pinned-memory",
            "--input-directory", f"{root}/input", "--output-directory", f"{root}/output",
            "--temp-directory", f"{root}/temp", "--user-directory", f"{root}/user",
            "--extra-model-paths-config", extra]

import main  # noqa: E402,F401  applies ComfyUI's paths and arguments
if vram_fraction is not None:
    import torch  # noqa: E402
    torch.cuda.set_per_process_memory_fraction(vram_fraction)
    print("vram cap", vram_fraction, flush=True)
import execution  # noqa: E402
import nodes  # noqa: E402


class Server:
    client_id = None
    last_node_id = None
    last_prompt_id = None
    sockets_metadata: dict = {}

    def send_sync(self, event, data, sid=None):
        if event in ("execution_start", "executing", "execution_error", "execution_interrupted"):
            print(f"[{time.strftime('%H:%M:%S')}] {event}: {str(data)[:300]}", flush=True)

    def queue_updated(self):
        pass


prompt = json.load(open(wf_path))
asyncio.run(nodes.init_extra_nodes(init_custom_nodes=True, init_api_nodes=False))
valid = asyncio.run(execution.validate_prompt("studio", prompt, None))
if not valid[0]:
    print("INVALID", json.dumps(valid[1:], default=str)[:2000])
    sys.exit(2)
print("VALID", len(prompt), "nodes", flush=True)
t0 = time.time()
e = execution.PromptExecutor(Server(), cache_type=execution.CacheType.NONE,
                             cache_args={"lru": 0, "ram": 0, "ram_inactive": 0})
e.execute(prompt, "studio", {}, valid[2])
print(f"success={e.success} seconds={time.time() - t0:.0f}")
for m in e.status_messages:
    if m[0] == "execution_error":
        print("ERROR", json.dumps(m[1], default=str)[:3000])
sys.exit(0 if e.success else 1)
