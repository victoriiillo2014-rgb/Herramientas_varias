"""Tiled Real-ESRGAN inference with automatic DirectML GPU and CPU fallback."""
from __future__ import annotations

import os
import threading
from pathlib import Path

from PIL import Image

_DLL_DIRECTORY_HANDLES = []


def _register_bundled_nvidia_dlls():
    """Expose bundled CUDA/cuDNN DLL folders before ONNX Runtime is loaded."""
    if os.name != "nt":
        return
    root = Path(__file__).resolve().parent / "nvidia"
    if not root.is_dir():
        return
    for folder in root.rglob("bin"):
        try:
            _DLL_DIRECTORY_HANDLES.append(os.add_dll_directory(str(folder)))
        except OSError:
            pass


def upscale_image(
    source: Image.Image,
    model_path: str | Path,
    scale: int,
    cancel_event: threading.Event,
    progress_callback,
    threads: int = 2,
    tile_size: int = 256,
    overlap: int = 24,
    strength: int = 100,
    execution_mode: str = "auto",
    backend_callback=None,
) -> Image.Image:
    """Use DirectML when available in AUTO mode; always retain a CPU fallback."""
    import numpy as np
    _register_bundled_nvidia_dlls()
    import onnxruntime as ort

    if scale not in (2, 4):
        raise ValueError("El factor debe ser 2× o 4×.")
    if execution_mode not in ("auto", "cpu"):
        raise ValueError("El modo de ejecución no es válido.")

    def make_options():
        options = ort.SessionOptions()
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        options.intra_op_num_threads = max(1, min(2, int(threads)))
        options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        options.add_session_config_entry("session.inter_op.allow_spinning", "0")
        options.enable_mem_pattern = False
        return options

    def cpu_session():
        return ort.InferenceSession(
            str(model_path), sess_options=make_options(),
            providers=["CPUExecutionProvider"],
        )

    session = None
    backend = "CPU"
    gpu_errors = []
    if execution_mode == "auto":
        available = set(ort.get_available_providers())
        # Prefer CUDA on NVIDIA when its provider and runtime are genuinely usable.
        # DirectML is the broader Windows GPU option for compatible Intel/AMD/NVIDIA.
        candidates = []
        if "CUDAExecutionProvider" in available:
            candidates.append(("CUDAExecutionProvider", "GPU · CUDA"))
        if "DmlExecutionProvider" in available:
            candidates.append(("DmlExecutionProvider", "GPU · DirectML"))
        for provider, label in candidates:
            try:
                candidate = ort.InferenceSession(
                    str(model_path), sess_options=make_options(),
                    providers=[(provider, {"device_id": 0}), "CPUExecutionProvider"],
                )
                if provider in candidate.get_providers():
                    session = candidate
                    backend = label
                    break
                gpu_errors.append(f"{provider}: no quedó activo")
            except Exception as exc:
                gpu_errors.append(f"{provider}: {exc}")

    if session is None:
        session = cpu_session()
        backend = "CPU" if execution_mode == "cpu" else "CPU · sin GPU compatible"
    if backend_callback:
        backend_callback(backend)

    def process(active_session):
        input_name = active_session.get_inputs()[0].name
        output_name = active_session.get_outputs()[0].name
        rgb = source.convert("RGB")
        pixels = np.asarray(rgb, dtype=np.uint8)
        height, width = pixels.shape[:2]
        xs = list(range(0, width, tile_size))
        ys = list(range(0, height, tile_size))
        total = len(xs) * len(ys)
        output_scale = 4
        result = Image.new("RGB", (width * scale, height * scale))
        completed = 0

        for y0 in ys:
            for x0 in xs:
                if cancel_event.is_set():
                    raise InterruptedError("Mejora cancelada por el usuario.")

                x1 = min(width, x0 + tile_size)
                y1 = min(height, y0 + tile_size)
                ix0 = max(0, x0 - overlap)
                iy0 = max(0, y0 - overlap)
                ix1 = min(width, x1 + overlap)
                iy1 = min(height, y1 + overlap)
                tile = pixels[iy0:iy1, ix0:ix1]
                tensor = np.ascontiguousarray(
                    tile.astype(np.float32).transpose(2, 0, 1)[None, ...] / 255.0
                )
                prediction = active_session.run([output_name], {input_name: tensor})[0][0]
                prediction = np.clip(
                    prediction.transpose(1, 2, 0) * 255.0, 0, 255
                ).astype(np.uint8)

                cx0 = (x0 - ix0) * output_scale
                cy0 = (y0 - iy0) * output_scale
                cx1 = cx0 + (x1 - x0) * output_scale
                cy1 = cy0 + (y1 - y0) * output_scale
                core = Image.fromarray(prediction[cy0:cy1, cx0:cx1], "RGB")

                if scale == 2:
                    core = core.resize(
                        (core.width // 2, core.height // 2), Image.Resampling.LANCZOS
                    )
                    dx0, dy0 = x0 * 2, y0 * 2
                else:
                    dx0, dy0 = x0 * 4, y0 * 4

                if strength < 100:
                    baseline = Image.fromarray(pixels[y0:y1, x0:x1], "RGB").resize(
                        core.size, Image.Resampling.LANCZOS
                    )
                    core = Image.blend(
                        baseline, core, max(0, min(100, strength)) / 100.0
                    )
                result.paste(core, (dx0, dy0))
                completed += 1
                progress_callback(completed, total)
        return result

    try:
        return process(session)
    except InterruptedError:
        raise
    except Exception:
        # A GPU can disappear or reject an operator after session creation.
        # Restart the complete job on CPU rather than leaving a partial image.
        if not backend.startswith("GPU ·") or execution_mode != "auto":
            raise
        if cancel_event.is_set():
            raise InterruptedError("Mejora cancelada por el usuario.")
        session = cpu_session()
        if backend_callback:
            backend_callback("CPU · respaldo tras fallo de GPU")
        return process(session)
