"""WanI2V.prepare with the GPU parts mocked: the saved NF4 encoder reload must keep its
1.96 GiB embedding table off the card. With it on the card the reload ran out of
memory under the 0.93 VRAM cap (2026-11-30), before a single frame."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
safetensors_torch = pytest.importorskip("safetensors.torch")

from studio.providers import gpu  # noqa: E402

VOCAB, DIM = 10, 4


def test_saved_encoder_reload_keeps_the_embedding_table_on_cpu(tmp_path, monkeypatch):
    saved = tmp_path / "nf4" / "wan-umt5"
    saved.mkdir(parents=True)
    (saved / "config.json").write_text('{"quantization_config": {"load_in_4bit": true}}')
    table = torch.arange(VOCAB * DIM, dtype=torch.bfloat16).reshape(VOCAB, DIM)
    safetensors_torch.save_file({"shared.weight": table}, str(saved / "model.safetensors"))
    monkeypatch.setattr(gpu, "NF4_DIR", tmp_path / "nf4")
    monkeypatch.setattr(gpu, "EMBED_DIR", tmp_path / "embeds")
    monkeypatch.setattr(gpu, "_evict", lambda keep: None)
    monkeypatch.setattr(torch.Tensor, "cuda", lambda self, *a, **k: self)

    loads = []

    class Encoder:
        def __call__(self, input_ids=None, attention_mask=None, inputs_embeds=None):
            assert input_ids is None, "the lookup must happen on CPU, not in the encoder"
            return SimpleNamespace(last_hidden_state=inputs_embeds)

    def from_pretrained(path, **kw):
        loads.append(kw)
        return Encoder()

    def tokenize(texts, **kw):
        ids = torch.zeros(1, 512, dtype=torch.long)
        ids[0, :3] = torch.tensor([7, 2, 5])
        mask = (torch.arange(512) < 3).long().unsqueeze(0)
        return SimpleNamespace(input_ids=ids, attention_mask=mask)

    monkeypatch.setattr(transformers.UMT5EncoderModel, "from_pretrained", from_pretrained)
    monkeypatch.setattr(transformers.AutoTokenizer, "from_pretrained", lambda *a, **k: tokenize)
    monkeypatch.setattr(transformers.AutoConfig, "from_pretrained",
                        lambda p: SimpleNamespace(quantization_config={"load_in_4bit": True}))

    w = gpu.WanI2V()
    still = tmp_path / "s.png"
    w.prepare([(still, "aivideo")])

    (kw,) = loads
    assert kw["device_map"]["shared"] == "cpu"
    assert kw["device_map"]["encoder.embed_tokens"] == "cpu"
    assert kw["config"].quantization_config["llm_int8_enable_fp32_cpu_offload"] is True
    e = w._embeds[w._prompt(still, "aivideo")]
    assert e.shape == (1, 512, DIM)
    assert torch.equal(e[0, :3], table[[7, 2, 5]])
    assert not e[0, 3:].any()


def test_first_build_of_the_nf4_encoder_keeps_the_embedding_table_on_cpu(tmp_path, monkeypatch):
    """With no saved copy, quantising on load put the table on the card and ran out of
    memory the same way the reload did. The build must use the same CPU placement."""
    monkeypatch.setattr(gpu, "NF4_DIR", tmp_path / "nf4")
    monkeypatch.setattr(gpu, "EMBED_DIR", tmp_path / "embeds")
    monkeypatch.setattr(gpu, "_evict", lambda keep: None)
    monkeypatch.setattr(torch.Tensor, "cuda", lambda self, *a, **k: self)
    table = torch.arange(VOCAB * DIM, dtype=torch.bfloat16).reshape(VOCAB, DIM)

    class Encoder:
        def __call__(self, input_ids=None, attention_mask=None, inputs_embeds=None):
            assert input_ids is None
            return SimpleNamespace(last_hidden_state=inputs_embeds)

        def save_pretrained(self, path):
            path.mkdir(parents=True)
            (path / "config.json").write_text("{}")
            safetensors_torch.save_file({"shared.weight": table}, str(path / "model.safetensors"))

    loads = []

    def from_pretrained(path, **kw):
        loads.append((path, kw))
        return Encoder()

    def tokenize(texts, **kw):
        ids = torch.zeros(1, 512, dtype=torch.long)
        ids[0, :2] = torch.tensor([3, 9])
        return SimpleNamespace(input_ids=ids, attention_mask=(torch.arange(512) < 2).long().unsqueeze(0))

    monkeypatch.setattr(transformers.UMT5EncoderModel, "from_pretrained", from_pretrained)
    monkeypatch.setattr(transformers.AutoTokenizer, "from_pretrained", lambda *a, **k: tokenize)

    w = gpu.WanI2V()
    still = tmp_path / "s.png"
    w.prepare([(still, "aivideo")])

    ((path, kw),) = loads
    assert path == gpu.WanI2V.REPO
    assert kw["device_map"]["shared"] == "cpu" and kw["device_map"]["encoder.embed_tokens"] == "cpu"
    assert kw["device_map"]["encoder.block"] == "cuda"
    assert kw["quantization_config"].llm_int8_enable_fp32_cpu_offload is True
    assert (tmp_path / "nf4" / "wan-umt5" / "config.json").exists()
    e = w._embeds[w._prompt(still, "aivideo")]
    assert torch.equal(e[0, :2], table[[3, 9]]) and not e[0, 2:].any()
