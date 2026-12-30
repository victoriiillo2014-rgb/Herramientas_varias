"""Tiled Real-ESRGAN inference with automatic DirectML GPU and CPU fallback."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import threading
from pathlib import Path

from PIL import Image

def _find_system_gpu_python():
    """Find an existing Python installation that already has a usable GPU ORT provider."""
    if os.name != "nt":
        return None
    candidates = []
    for command in ("python.exe", "python3.exe"):
        found = shutil.which(command)
        if found:
            candidates.append(found)
    launcher = shutil.which("py.exe")
    if launcher:
        try:
            listing = subprocess.run(
                [launcher, "-0p"], capture_output=True, text=True, timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if listing.returncode == 0:
                for line in listing.stdout.splitlines():
                    candidate = line.strip().split()[-1].strip('"') if line.strip() else ""
                    if candidate.lower().endswith("python.exe") and os.path.isfile(candidate):
                        candidates.append(candidate)
        except Exception:
            pass
    seen = set()
    for executable in candidates:
        key = os.path.normcase(os.path.abspath(executable))
        if key in seen:
            continue
        seen.add(key)
        try:
            probe = subprocess.run(
                [executable, "-c",
                 "import onnxruntime as o; p=set(o.get_available_providers()); "
                 "print(','.join(sorted(p & {'CUDAExecutionProvider','DmlExecutionProvider','ROCMExecutionProvider'})))"],
                capture_output=True, text=True, timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if probe.returncode == 0 and probe.stdout.strip():
                return executable, probe.stdout.strip()
        except Exception:
            continue
    return None


def _run_system_gpu(source, model_path, scale, cancel_event, progress_callback,
                    tile_size, overlap, strength, backend_callback):
    found = _find_system_gpu_python()
    if not found:
        return None
    executable, _providers = found
    if getattr(sys, "frozen", False):
        helper = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "ai_upscale_external.py"
    else:
        helper = Path(__file__).resolve().with_name("ai_upscale_external.py")
    if not helper.is_file():
        return None

    rgb = source.convert("RGB")
    width, height = rgb.size
    with tempfile.TemporaryDirectory(prefix="recortadora_gpu_") as folder:
        folder = Path(folder)
        input_path = folder / "input.rgb"
        output_path = folder / "output.rgb"
        progress_path = folder / "progress.jsonl"
        cancel_path = folder / "cancel"
        meta_path = folder / "meta.json"
        input_path.write_bytes(rgb.tobytes())
        meta_path.write_text(json.dumps({
            "width": width, "height": height, "scale": scale,
            "tile_size": tile_size, "overlap": overlap, "strength": strength,
        }), encoding="utf-8")
        command = [
            executable, str(helper), str(model_path), str(input_path),
            str(output_path), str(progress_path), str(cancel_path), str(meta_path),
        ]
        try:
            process = subprocess.Popen(
                command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            return None

        offset = 0
        backend_reported = False
        while process.poll() is None:
            if cancel_event.is_set():
                try:
                    cancel_path.touch()
                    process.wait(timeout=2)
                except Exception:
                    process.kill()
                    process.wait()
                raise InterruptedError("Mejora cancelada por el usuario.")
            if progress_path.exists():
                with progress_path.open("r", encoding="utf-8") as stream:
                    stream.seek(offset)
                    new_data = stream.read()
                    offset = stream.tell()
                for line in new_data.splitlines():
                    try:
                        event = json.loads(line)
                    except Exception:
                        continue
                    if event.get("type") == "backend" and not backend_reported:
                        backend_callback(f"GPU · {event.get('backend', 'aceleración del sistema')} (sistema)")
                        backend_reported = True
                    elif event.get("type") == "progress":
                        progress_callback(int(event["done"]), int(event["total"]))
            time.sleep(0.15)

        if progress_path.exists():
            with progress_path.open("r", encoding="utf-8") as stream:
                stream.seek(offset)
                for line in stream:
                    try:
                        event = json.loads(line)
                    except Exception:
                        continue
                    if event.get("type") == "backend" and not backend_reported:
                        backend_callback(f"GPU · {event.get('backend', 'aceleración del sistema')} (sistema)")
                        backend_reported = True
                    elif event.get("type") == "progress":
                        progress_callback(int(event["done"]), int(event["total"]))
        if process.returncode == 3:
            raise InterruptedError("Mejora cancelada por el usuario.")
        if process.returncode != 0 or not output_path.is_file():
            return None
        expected = width * scale * height * scale * 3
        if output_path.stat().st_size != expected:
            return None
        return Image.frombytes("RGB", (width * scale, height * scale), output_path.read_bytes())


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

    if scale not in (2, 4):
        raise ValueError("El factor debe ser 2× o 4×.")
    if execution_mode not in ("auto", "cpu"):
        raise ValueError("El modo de ejecución no es válido.")

    if execution_mode == "auto" and backend_callback:
        backend_callback("Buscando acelerador GPU ya instalado en el sistema…")
    if execution_mode == "auto":
        try:
            external_result = _run_system_gpu(
                source, model_path, scale, cancel_event, progress_callback,
                tile_size, overlap, strength, backend_callback or (lambda _name: None),
            )
            if external_result is not None:
                return external_result
        except InterruptedError:
            raise
        except Exception:
            # An incompatible external runtime must never prevent CPU processing.
            pass

    import onnxruntime as ort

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
