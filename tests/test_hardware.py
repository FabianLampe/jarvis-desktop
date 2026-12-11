from jarvis_core.hardware import Hardware, parse_nvidia_smi, recommend_tier, describe


def hw(os="macos", arch="arm64", ram=48.0, gpu=None, vram=None):
    return Hardware(os=os, arch=arch, ram_gb=ram, gpu_name=gpu, vram_gb=vram)


def test_apple_silicon_by_ram():
    assert [recommend_tier(hw(ram=r)) for r in (47.9, 32, 16, 8)] == ["large", "mid", "small", "lite"]


def test_nvidia_by_vram():
    w = dict(os="windows", arch="AMD64")
    assert recommend_tier(hw(**w, ram=64, gpu="RTX 4090", vram=24)) == "large"
    assert recommend_tier(hw(**w, ram=32, gpu="RTX 4090", vram=24)) == "mid"    # zu wenig RAM für large
    assert recommend_tier(hw(**w, ram=32, gpu="RTX 3060", vram=12)) == "mid"
    assert recommend_tier(hw(**w, ram=16, gpu="GTX 1660 Ti", vram=6)) == "small"
    assert recommend_tier(hw(**w, ram=16, gpu="GT 1030", vram=2)) == "small"    # CPU-Regel


def test_cpu_only_caps_at_small():
    assert recommend_tier(hw(os="windows", arch="AMD64", ram=64)) == "small"
    assert recommend_tier(hw(os="macos", arch="x86_64", ram=64)) == "small"     # Intel-Mac
    assert recommend_tier(hw(os="windows", arch="AMD64", ram=8)) == "lite"


def test_parse_nvidia_smi_multi_and_garbage():
    assert parse_nvidia_smi("NVIDIA GeForce GTX 1660 Ti, 6144\nNVIDIA RTX A6000, 49140\n") == ("NVIDIA RTX A6000", 48.0)
    assert parse_nvidia_smi("") is None and parse_nvidia_smi("No devices were found") is None


def test_describe():
    assert describe(hw(os="windows", arch="AMD64", ram=32, gpu="NVIDIA GeForce RTX 3060", vram=12)) == \
        "Windows · NVIDIA GeForce RTX 3060 (12 GB) · 32 GB RAM"
    assert describe(hw(ram=48)) == "macOS · Apple Silicon · 48 GB RAM"
    assert describe(hw(os="windows", arch="AMD64", ram=16)) == "Windows · keine Nvidia-Grafikkarte · 16 GB RAM"
