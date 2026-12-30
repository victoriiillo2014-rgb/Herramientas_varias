"""Optional external GPU worker using an already-installed ONNX Runtime."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort


def emit(path: Path, **data):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(data, ensure_ascii=False) + "\n")
        stream.flush()


def resize_lanczos(image: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
    """Dependency-free separable Lanczos resize for RGB tiles."""
    def axis_resize(array, out_size, axis):
        in_size = array.shape[axis]
        if in_size == out_size:
            return array.astype(np.float32, copy=False)
        ratio = in_size / out_size
        support = 3.0 * max(1.0, ratio)
        positions = (np.arange(out_size, dtype=np.float32) + 0.5) * ratio - 0.5
        shape = list(array.shape)
        shape[axis] = out_size
        result = np.zeros(shape, dtype=np.float32)
        for out_i, center in enumerate(positions):
            left = max(0, int(np.floor(center - support + 1)))
            right = min(in_size, int(np.floor(center + support)) + 1)
            indices = np.arange(left, right, dtype=np.float32)
            distance = (center - indices) / max(1.0, ratio)
            weights = np.sinc(distance) * np.sinc(distance / 3.0)
            weights[np.abs(distance) >= 3.0] = 0.0
            total = float(weights.sum())
            if total:
                weights /= total
            samples = np.take(array, np.arange(left, right), axis=axis).astype(np.float32)
            mixed = np.tensordot(samples, weights, axes=([axis], [0]))
            target = [slice(None)] * result.ndim
            target[axis] = out_i
            result[tuple(target)] = mixed
        return result
    horizontal = axis_resize(image.astype(np.float32), out_w, 1)
    vertical = axis_resize(horizontal, out_h, 0)
    return np.clip(np.rint(vertical), 0, 255).astype(np.uint8)


def main():
    model, input_path, output_path, progress_path, cancel_path, meta_path = sys.argv[1:7]
    meta = json.loads(Path(meta_path).read_text(encoding="utf-8"))
    width, height = int(meta["width"]), int(meta["height"])
    scale = int(meta["scale"])
    tile_size, overlap = int(meta["tile_size"]), int(meta["overlap"])
    strength = int(meta["strength"])
    providers = set(ort.get_available_providers())
    candidates = [
        (name, label) for name, label in (
            ("CUDAExecutionProvider", "NVIDIA CUDA"),
            ("DmlExecutionProvider", "GPU DirectML"),
            ("ROCMExecutionProvider", "AMD ROCm"),
        ) if name in providers
    ]
    if not candidates:
        raise RuntimeError("No hay un proveedor GPU disponible en este Python del sistema.")
    session = None
    backend = None
    errors = []
    for provider, label in candidates:
        try:
            candidate = ort.InferenceSession(
                model, providers=[(provider, {"device_id": 0}), "CPUExecutionProvider"]
            )
            if provider in candidate.get_providers():
                session, backend = candidate, label
                break
        except Exception as exc:
            errors.append(f"{provider}: {exc}")
    if session is None:
        raise RuntimeError("No se pudo activar la GPU: " + "; ".join(errors))
    emit(Path(progress_path), type="backend", backend=backend)
    pixels = np.fromfile(input_path, dtype=np.uint8).reshape((height, width, 3))
    output = np.empty((height * scale, width * scale, 3), dtype=np.uint8)
    input_name = session.get_inputs()[0].name
    output_name = session.get_outputs()[0].name
    xs = list(range(0, width, tile_size))
    ys = list(range(0, height, tile_size))
    total = len(xs) * len(ys)
    done = 0
    for y0 in ys:
        for x0 in xs:
            if Path(cancel_path).exists():
                raise InterruptedError("Mejora cancelada por el usuario.")
            x1, y1 = min(width, x0 + tile_size), min(height, y0 + tile_size)
            ix0, iy0 = max(0, x0 - overlap), max(0, y0 - overlap)
            ix1, iy1 = min(width, x1 + overlap), min(height, y1 + overlap)
            tile = pixels[iy0:iy1, ix0:ix1]
            tensor = np.ascontiguousarray(tile.astype(np.float32).transpose(2, 0, 1)[None] / 255.0)
            prediction = session.run([output_name], {input_name: tensor})[0][0]
            prediction = np.clip(prediction.transpose(1, 2, 0) * 255.0, 0, 255).astype(np.uint8)
            cx0, cy0 = (x0 - ix0) * 4, (y0 - iy0) * 4
            core = prediction[cy0:cy0 + (y1-y0)*4, cx0:cx0 + (x1-x0)*4]
            if scale == 2:
                core = resize_lanczos(core, (y1-y0)*2, (x1-x0)*2)
            if strength < 100:
                base = resize_lanczos(pixels[y0:y1, x0:x1], core.shape[0], core.shape[1])
                alpha = max(0, min(100, strength)) / 100.0
                core = np.clip(np.rint(base * (1.0-alpha) + core * alpha), 0, 255).astype(np.uint8)
            output[y0*scale:y1*scale, x0*scale:x1*scale] = core
            done += 1
            emit(Path(progress_path), type="progress", done=done, total=total)
    output.tofile(output_path)


if __name__ == "__main__":
    try:
        main()
    except InterruptedError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(3)
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
