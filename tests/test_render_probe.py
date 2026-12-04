"""bridge/render.py: does this session draw on the CPU (Common/Rendering)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import importlib.util

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "bridge" / "render.py"
spec = importlib.util.spec_from_file_location("render", TOOL)
assert spec is not None and spec.loader is not None
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)


def run(env_renderer):
    env = dict(os.environ, SHANI_RENDERER=env_renderer)
    out = subprocess.run([sys.executable, str(TOOL)], env=env, capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_software_rasterizers_are_software():
    for name in ("llvmpipe (LLVM 21.1.0, 256 bits)", "softpipe", "Software Rasterizer", "Mesa swrast"):
        assert render.is_software(name), name


def test_a_gpu_is_not_software():
    for name in ("Mesa Intel(R) Iris(R) Xe Graphics (TGL GT2)", "AMD Radeon 780M (radeonsi, gfx1103)",
                 "NVIDIA GeForce RTX 4060/PCIe/SSE2", "virgl (Mesa)", "Apple M2 (G14G B0)"):
        assert not render.is_software(name), name


def test_not_knowing_is_not_a_reason_to_dim():
    assert not render.is_software("")
    assert not render.is_software(None)


def test_the_suite_stand_in_answers_as_json():
    assert run("llvmpipe (LLVM 21.1.0, 256 bits)") == {"renderer": "llvmpipe (LLVM 21.1.0, 256 bits)", "software": True}
    assert run("Test GPU (harness)") == {"renderer": "Test GPU (harness)", "software": False}
