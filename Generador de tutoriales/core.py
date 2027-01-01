from __future__ import annotations

import hashlib
import json
import re
import shutil
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

SCHEMA_VERSION = 2
APP_NAME = "Cambiador"
CATEGORIES = ("BASE", "ROPA", "PEINADO", "UÑAS", "POSE", "FONDO", "ACCESORIOS", "OTROS")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".heic", ".heif", ".avif"}
RESOURCE_EXTENSIONS = IMAGE_EXTENSIONS | {".pdf", ".txt"}
MAX_IMPORT_BYTES = 1024 * 1024 * 1024


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def safe_name(value):
    value = re.sub(r"[^\w .-]", "_", str(value), flags=re.UNICODE).strip(" .")
    return re.sub(r"\s+", "_", value)[:90] or "tutorial"


def atomic_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default


def make_step(number: int, title: str, message: str, action: str):
    return {
        "id": f"paso-{number:03d}",
        "title": title,
        "message": message,
        "action": action,
        "target_control": "",
        "locator": {"automation_id": "", "name": "", "control_type": "", "class_name": ""},
        "advance": "manual",
        "condition": {"type": "manual", "event_id": "", "timeout_seconds": 0, "timeout_action": "avanzar"},
        "next_step": "",
        "branches": [],
        "style": {
            "position": "derecha", "x": 0.72, "y": 0.18,
            "width": 420, "height": 250, "font_size": 11,
            "dim_background": False, "highlight": "rectangle", "arrow": False
        },
        "events": [],
        "resources": []
    }


def new_project(name="Mi tutorial"):
    now = now_iso()
    return {
        "schema_version": SCHEMA_VERSION,
        "application": APP_NAME,
        "name": name,
        "created_at": now,
        "updated_at": now,
        "target_executable": "",
        "settings": {"start_mode": "launch_if_configured", "allow_manual_navigation": True},
        "resources": [],
        "steps": [
            make_step(1, "Bienvenida", "¡Vamos a hacer tu primera creación!", "Lee este mensaje y pulsa Siguiente."),
            make_step(2, "Seleccionar la foto BASE", "Selecciona la fotografía de la persona que quieres utilizar como BASE.", "Pulsa el selector de persona y elige una fotografía."),
            make_step(3, "Generar", "Cuando tengas preparados los cambios, pulsa GENERAR.", "Pulsa el botón GENERAR."),
            make_step(4, "Copiar el resultado", "¡Ya casi está! Pulsa COPIAR para llevarte el resultado.", "Pulsa COPIAR. Aquí termina el tutorial.")
        ]
    }


def normalize_project(data):
    if not isinstance(data, dict):
        raise ValueError("El proyecto no es un objeto válido.")
    if not isinstance(data.get("steps"), list):
        raise ValueError("El proyecto no contiene una lista de pasos.")
    data.setdefault("schema_version", 1)
    data.setdefault("application", APP_NAME)
    data.setdefault("name", "Tutorial importado")
    data.setdefault("created_at", now_iso())
    data.setdefault("updated_at", now_iso())
    data.setdefault("target_executable", "")
    data.setdefault("resources", [])
    data.setdefault("settings", {})
    for i, step in enumerate(data["steps"], 1):
        if not isinstance(step, dict):
            raise ValueError(f"El paso {i} no tiene un formato válido.")
        step.setdefault("id", f"paso-{i:03d}")
        step.setdefault("title", f"Paso {i}")
        step.setdefault("message", "")
        step.setdefault("action", "")
        step.setdefault("target_control", "")
        step.setdefault("locator", {})
        for key in ("automation_id", "name", "control_type", "class_name"):
            step["locator"].setdefault(key, "")
        step.setdefault("advance", "manual")
        step.setdefault("condition", {"type": "manual", "event_id": "", "timeout_seconds": 0})
        step["condition"].setdefault("type", "manual")
        step["condition"].setdefault("event_id", "")
        step["condition"].setdefault("timeout_seconds", 0)
        step["condition"].setdefault("timeout_action", "avanzar")
        step.setdefault("next_step", "")
        step.setdefault("branches", [])
        step.setdefault("style", {})
        defaults = make_step(i, "", "", "")["style"]
        for key, value in defaults.items():
            step["style"].setdefault(key, value)
        step.setdefault("events", [])
        step.setdefault("resources", [])
    return data


def validate_project(data):
    errors, warnings = [], []
    ids = [step.get("id") for step in data.get("steps", [])]
    if not data.get("steps"):
        errors.append("El tutorial no contiene pasos.")
    if len(ids) != len(set(ids)):
        errors.append("Hay identificadores de paso duplicados.")
    valid_ids = set(ids)
    for index, step in enumerate(data.get("steps", []), 1):
        if not step.get("title", "").strip():
            warnings.append(f"El paso {index} no tiene título.")
        if not step.get("message", "").strip():
            warnings.append(f"El paso {index} no tiene mensaje.")
        target = step.get("next_step", "").strip()
        if target and target not in valid_ids and target.lower() not in {"fin", "end"}:
            errors.append(f"El paso {index} apunta a un siguiente paso inexistente: {target}.")
        for branch in step.get("branches", []):
            destination = str(branch.get("next_step", "")).strip()
            if destination and destination not in valid_ids and destination.lower() not in {"fin", "end"}:
                errors.append(f"Una rama del paso {index} apunta a un destino inexistente: {destination}.")
        condition = step.get("condition", {})
        automatic = step.get("advance") == "al detectar acción"
        if condition.get("timeout_action", "avanzar") not in {"avanzar", "esperar"}:
            errors.append(f"El paso {index} tiene una acción de tiempo límite no reconocida.")
        if condition.get("timeout_seconds", 0) and condition.get("timeout_action", "avanzar") == "esperar":
            warnings.append(f"El paso {index} tiene un tiempo límite configurado para esperar sin avanzar.")
        if condition.get("type") == "recorded_event" and not condition.get("event_id"):
            warnings.append(f"El paso {index} espera un evento grabado, pero no tiene evento asociado.")
        if condition.get("type") == "recorded_event" and not automatic:
            warnings.append(f"El paso {index} tiene un clic grabado como condición, pero el avance está configurado como manual; el clic no hará avanzar el tutorial.")
        if automatic and condition.get("type") != "recorded_event" and not any(
            str(branch.get("when", "")).startswith("event:") or branch.get("event_id")
            for branch in step.get("branches", [])
        ) and not (int(condition.get("timeout_seconds", 0) or 0) and condition.get("timeout_action", "avanzar") == "avanzar"):
            warnings.append(f"El paso {index} está en avance automático, pero no tiene ningún evento ni tiempo límite configurado.")
    return errors, warnings


def safe_resource_path(root: Path, relative: str):
    normalized = str(relative).replace("\\", "/")
    rel = PurePosixPath(normalized)
    if rel.is_absolute() or ".." in rel.parts or (rel.parts and ":" in rel.parts[0]) or "\x00" in normalized:
        raise ValueError("La ruta del recurso no es segura.")
    candidate = (root / Path(*rel.parts)).resolve()
    candidate.relative_to(root.resolve())
    return candidate


def export_project(project, test_root: Path, output: Path):
    project_copy = json.loads(json.dumps(project))
    project_copy["updated_at"] = now_iso()
    files, resource_entries = [], []
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        tutorial_bytes = json.dumps(project_copy, ensure_ascii=False, indent=2).encode("utf-8")
        archive.writestr("tutorial.json", tutorial_bytes)
        files.append({"path": "tutorial.json", "size": len(tutorial_bytes), "sha256": hashlib.sha256(tutorial_bytes).hexdigest()})
        seen = set()
        for item in project_copy.get("resources", []):
            if not item.get("include_in_export", True):
                continue
            relative = item.get("path", "")
            try:
                source = safe_resource_path(test_root, relative)
            except (ValueError, OSError):
                continue
            if not source.is_file():
                continue
            archive_path = "recursos/" + PurePosixPath(relative.replace("\\", "/")).as_posix()
            if archive_path in seen:
                continue
            seen.add(archive_path)
            archive.write(source, archive_path)
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            files.append({"path": archive_path, "size": source.stat().st_size, "sha256": digest})
            resource_entries.append({"category": item.get("category", "OTROS"), "path": archive_path})
        manifest = {
            "format": "vickia-tutorial-project",
            "format_version": SCHEMA_VERSION,
            "application": APP_NAME,
            "project_name": project_copy.get("name", ""),
            "created_at": project_copy.get("created_at"),
            "exported_at": now_iso(),
            "contains_application_executable": False,
            "resources": resource_entries,
            "files": files,
            "notes": [
                "Proyecto editable; no es un vídeo ni una secuencia de capturas.",
                "No incluye Cambiador.exe ni otras aplicaciones.",
                "Las coordenadas son referencias auxiliares y deben validarse frente a la ventana/control."
            ]
        }
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))


def import_project_zip(source: Path, destination_root: Path):
    destination_root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source, "r") as archive:
        members = archive.infolist()
        total = sum(member.file_size for member in members)
        if total > MAX_IMPORT_BYTES:
            raise ValueError("El ZIP supera el límite de importación de 1 GB.")
        for member in members:
            normalized = member.filename.replace("\\", "/")
            rel = PurePosixPath(normalized)
            if rel.is_absolute() or ".." in rel.parts or (rel.parts and ":" in rel.parts[0]) or "\x00" in normalized:
                raise ValueError("El ZIP contiene una ruta no segura.")
        try:
            project_data = json.loads(archive.read("tutorial.json").decode("utf-8"))
        except (KeyError, ValueError, UnicodeDecodeError) as exc:
            raise ValueError("El ZIP no contiene un tutorial.json válido.") from exc
        project_data = normalize_project(project_data)
        folder = destination_root / f"{safe_name(project_data.get('name'))}_importado"
        counter = 2
        while folder.exists():
            folder = destination_root / f"{safe_name(project_data.get('name'))}_importado_{counter}"
            counter += 1
        folder.mkdir(parents=True)
        for member in members:
            if member.is_dir() or not member.filename.startswith("recursos/"):
                continue
            rel = PurePosixPath(member.filename.replace("\\", "/"))
            target = folder.joinpath(*rel.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            for item in project_data.get("resources", []):
                expected = "recursos/" + str(item.get("path", "")).replace("\\", "/")
                if expected == member.filename:
                    item["path"] = str(PurePosixPath(member.filename).relative_to("recursos"))
        atomic_json(folder / "tutorial.json", project_data)
        return folder / "tutorial.json"
