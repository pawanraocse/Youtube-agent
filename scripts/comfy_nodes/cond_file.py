"""Save and load CONDITIONING to a .pt file, so a text encoder (umT5 for the presenter renderers)
can run in its own process and be gone before the video model loads (the Task 4 RAM rule).
Copied from Task 4's node
(data/models/ltx/ComfyUI/custom_nodes/ltx_cond_cache.py); loaded by scripts/comfy_run.py through
--extra-model-paths-config, never installed into a checkout."""
import os

import torch


def _to_cpu(x):
    if isinstance(x, torch.Tensor):
        return x.detach().to("cpu")
    if isinstance(x, dict):
        return {k: _to_cpu(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return type(x)(_to_cpu(v) for v in x)
    return x


class SaveConditioningFile:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"conditioning": ("CONDITIONING",), "path": ("STRING", {"default": ""})}}

    RETURN_TYPES = ()
    OUTPUT_NODE = True
    FUNCTION = "save"
    CATEGORY = "ltx-task4"

    def save(self, conditioning, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        torch.save(_to_cpu(conditioning), path)
        return ()


class LoadConditioningFile:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"path": ("STRING", {"default": ""})}}

    RETURN_TYPES = ("CONDITIONING",)
    FUNCTION = "load"
    CATEGORY = "ltx-task4"

    def load(self, path):
        return (torch.load(path, map_location="cpu", weights_only=False),)


NODE_CLASS_MAPPINGS = {"SaveConditioningFile": SaveConditioningFile, "LoadConditioningFile": LoadConditioningFile}
