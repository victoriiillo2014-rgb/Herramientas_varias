"""Real-ESRGAN tiled super-resolution using the bundled CPU runtime."""
from __future__ import annotations

import threading
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image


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
) -> Image.Image:
    """Run Real-ESRGAN on CPU in tiles to limit memory use."""
    if scale not in (2, 4):
        raise ValueError("El factor debe ser 2× o 4×.")

    options = ort.SessionOptions()
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    options.intra_op_num_threads = max(1, min(2, int(threads)))
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    options.add_session_config_entry("session.inter_op.allow_spinning", "0")
    options.enable_mem_pattern = False

    session = ort.InferenceSession(
        str(model_path), sess_options=options, providers=["CPUExecutionProvider"]
    )
    input_name = session.get_inputs()[0].name
    output_name = session.get_outputs()[0].name

    pixels = np.asarray(source.convert("RGB"), dtype=np.uint8)
    height, width = pixels.shape[:2]
    xs = list(range(0, width, tile_size))
    ys = list(range(0, height, tile_size))
    total = len(xs) * len(ys)
    result = Image.new("RGB", (width * scale, height * scale))
    completed = 0

    for y0 in ys:
        for x0 in xs:
            if cancel_event.is_set():
                raise InterruptedError("Mejora cancelada por el usuario.")
            x1, y1 = min(width, x0 + tile_size), min(height, y0 + tile_size)
            ix0, iy0 = max(0, x0 - overlap), max(0, y0 - overlap)
            ix1, iy1 = min(width, x1 + overlap), min(height, y1 + overlap)
            tile = pixels[iy0:iy1, ix0:ix1]
            tensor = np.ascontiguousarray(
                tile.astype(np.float32).transpose(2, 0, 1)[None, ...] / 255.0
            )
            prediction = session.run([output_name], {input_name: tensor})[0][0]
            prediction = np.clip(
                prediction.transpose(1, 2, 0) * 255.0, 0, 255
            ).astype(np.uint8)

            crop_x, crop_y = (x0 - ix0) * 4, (y0 - iy0) * 4
            core = Image.fromarray(
                prediction[crop_y:crop_y + (y1-y0)*4,
                           crop_x:crop_x + (x1-x0)*4], "RGB"
            )
            if scale == 2:
                core = core.resize(
                    (core.width // 2, core.height // 2), Image.Resampling.LANCZOS
                )
            if strength < 100:
                baseline = Image.fromarray(pixels[y0:y1, x0:x1], "RGB").resize(
                    core.size, Image.Resampling.LANCZOS
                )
                core = Image.blend(
                    baseline, core, max(0, min(100, strength)) / 100.0
                )
            result.paste(core, (x0 * scale, y0 * scale))
            completed += 1
            progress_callback(completed, total)

    return result
