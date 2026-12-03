"""Generate one ACE-Step 1.5 music bed (studio/providers/music.py: AceStepMusic).

    data/models/ace-step-1.5/venv/bin/python scripts/ace_music_run.py <request.json> <out.wav>

Run under scripts/run_capped.sh with data/models/ace-step-1.5/src as the working directory. The request
holds `caption`, `seconds`, `seed` and `instrumental`. Settings are E52's (docs/video-quality/
EXPERIMENT-LOG.md): turbo DiT, 8 steps, INT8, CPU and DiT offload, no LM. Exits non-zero, with the
reason on stderr, if no audio was written.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import torch


def main() -> int:
    request = json.loads(Path(sys.argv[1]).read_text())
    out = Path(sys.argv[2])
    torch.cuda.set_per_process_memory_fraction(0.85)  # WDDM spills to host RAM silently past the card

    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler

    dit = AceStepHandler()
    status, ok = dit.initialize_service(project_root=str(Path.cwd()), config_path="acestep-v15-turbo", device="cuda",
                                        offload_to_cpu=True, offload_dit_to_cpu=True,
                                        quantization="int8_weight_only")
    if not ok:
        print(f"ACE-Step DiT did not load: {status}", file=sys.stderr)
        return 2
    params = GenerationParams(caption=request["caption"], lyrics="[Instrumental]",
                              instrumental=bool(request.get("instrumental", True)),
                              duration=int(request["seconds"]), inference_steps=8, seed=int(request["seed"]),
                              thinking=False)
    config = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[int(request["seed"])], audio_format="wav")
    with tempfile.TemporaryDirectory() as tmp:
        result = generate_music(dit, LLMHandler(), params, config, save_dir=tmp)
        files = sorted(Path(tmp).rglob("*.wav"))
        if not result.success or not files:
            print(f"ACE-Step wrote no audio: {getattr(result, 'error', None)}", file=sys.stderr)
            return 3
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(files[0], out)
    print(json.dumps({"out": str(out), "peak_vram_mib": round(torch.cuda.max_memory_allocated() / 2**20)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
