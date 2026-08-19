"""Local FreeCAD bridge for Codex.

Run this file inside FreeCAD's Python console.  It listens only on loopback,
queues requests from a background socket thread, and performs all FreeCAD API
work on the GUI thread through a Qt timer.
"""

from __future__ import annotations

import builtins
import json
import queue
import socketserver
import threading
import traceback
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide import QtCore


BRIDGE_VERSION = "0.1.0"
HOST = "127.0.0.1"
PORT = 49321
ROOT_DIR = Path(__file__).resolve().parent
COMMANDS_DIR = (ROOT_DIR / "commands").resolve()
OUTPUT_DIR = (ROOT_DIR / "output").resolve()
MAX_REQUEST_BYTES = 1024 * 1024


def _bounded_number(value, name, minimum=0.01, maximum=10000.0):
    number = float(value)
    if not minimum <= number <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return number


def _safe_child(base: Path, relative_name: str, suffix: str | None = None) -> Path:
    candidate = Path(relative_name)
    if candidate.is_absolute():
        raise ValueError("Only relative paths are allowed")
    resolved = (base / candidate).resolve()
    if base != resolved and base not in resolved.parents:
        raise ValueError("Path must stay inside the bridge directory")
    if suffix and resolved.suffix.lower() != suffix.lower():
        raise ValueError(f"File must use the {suffix} extension")
    return resolved


def _active_or_named_document(name=None):
    if name:
        try:
            document = App.getDocument(str(name))
        except NameError:
            raise ValueError(f"Document not found: {name}")
        return document
    if App.ActiveDocument is None:
        raise ValueError("No active FreeCAD document")
    return App.ActiveDocument


def _test_part_shape(obj):
    length = _bounded_number(obj.Length, "Length")
    width = _bounded_number(obj.Width, "Width")
    height = _bounded_number(obj.Height, "Height")
    diameter = _bounded_number(obj.HoleDiameter, "HoleDiameter")
    if diameter >= min(length, width):
        raise ValueError("HoleDiameter must be smaller than both Length and Width")

    box = Part.makeBox(length, width, height)
    hole = Part.makeCylinder(
        diameter / 2.0,
        height + 2.0,
        App.Vector(length / 2.0, width / 2.0, -1.0),
    )
    obj.Shape = box.cut(hole)


def _test_part_values(obj):
    return {
        "length": float(obj.Length),
        "width": float(obj.Width),
        "height": float(obj.Height),
        "holeDiameter": float(obj.HoleDiameter),
        "volume": float(obj.Shape.Volume),
    }


def _create_test_part(payload):
    document_name = str(payload.get("documentName", "CodexBridgeTest"))
    try:
        document = App.getDocument(document_name)
    except NameError:
        document = App.newDocument(document_name)

    obj = document.getObject("TestPart")
    if obj is None:
        obj = document.addObject("PartDesign::Feature", "TestPart")
        obj.Label = "Codex Bridge Test Part"
        obj.addProperty("App::PropertyLength", "Length", "Parameters")
        obj.addProperty("App::PropertyLength", "Width", "Parameters")
        obj.addProperty("App::PropertyLength", "Height", "Parameters")
        obj.addProperty("App::PropertyLength", "HoleDiameter", "Parameters")

    obj.Length = _bounded_number(payload.get("length", 50.0), "length")
    obj.Width = _bounded_number(payload.get("width", 30.0), "width")
    obj.Height = _bounded_number(payload.get("height", 10.0), "height")
    obj.HoleDiameter = _bounded_number(
        payload.get("holeDiameter", 12.0), "holeDiameter"
    )
    _test_part_shape(obj)
    document.recompute()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    model_path = OUTPUT_DIR / f"{document_name}.FCStd"
    document.saveAs(str(model_path))
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
    return {
        "document": document.Name,
        "object": obj.Name,
        "modelPath": str(model_path),
        **_test_part_values(obj),
    }


def _update_test_part(payload):
    document = _active_or_named_document(payload.get("documentName"))
    obj = document.getObject(str(payload.get("objectName", "TestPart")))
    if obj is None:
        raise ValueError("TestPart was not found; create it first")

    updates = {
        "length": "Length",
        "width": "Width",
        "height": "Height",
        "holeDiameter": "HoleDiameter",
    }
    for request_name, property_name in updates.items():
        if request_name in payload and payload[request_name] is not None:
            setattr(
                obj,
                property_name,
                _bounded_number(payload[request_name], request_name),
            )

    if payload.get("lengthDelta") is not None:
        obj.Length = _bounded_number(
            float(obj.Length) + float(payload["lengthDelta"]), "length"
        )

    _test_part_shape(obj)
    document.recompute()
    if document.FileName:
        document.save()
    Gui.activeDocument().activeView().fitAll()
    return {"document": document.Name, "object": obj.Name, **_test_part_values(obj)}


def _model_info(payload):
    document = _active_or_named_document(payload.get("documentName"))
    objects = []
    for obj in document.Objects:
        entry = {
            "name": obj.Name,
            "label": obj.Label,
            "typeId": obj.TypeId,
            "properties": {},
        }
        for property_name in obj.PropertiesList:
            if property_name in {"Length", "Width", "Height", "HoleDiameter"}:
                entry["properties"][property_name] = float(getattr(obj, property_name))
        if hasattr(obj, "Shape") and not obj.Shape.isNull():
            entry["shape"] = {
                "volume": float(obj.Shape.Volume),
                "solids": len(obj.Shape.Solids),
            }
        objects.append(entry)
    return {
        "document": document.Name,
        "fileName": document.FileName,
        "objects": objects,
    }


def _export_stl(payload):
    import Mesh

    document = _active_or_named_document(payload.get("documentName"))
    object_name = str(payload.get("objectName", "TestPart"))
    obj = document.getObject(object_name)
    if obj is None:
        raise ValueError(f"Object not found: {object_name}")

    file_name = str(payload.get("fileName", f"{object_name}.stl"))
    output_path = _safe_child(OUTPUT_DIR, file_name, ".stl")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    Mesh.export([obj], str(output_path))
    return {
        "document": document.Name,
        "object": obj.Name,
        "stlPath": str(output_path),
        "bytes": output_path.stat().st_size,
    }


def _run_macro(payload):
    macro_path = _safe_child(COMMANDS_DIR, str(payload["macroFile"]), ".py")
    if not macro_path.is_file():
        raise ValueError(f"Macro not found: {macro_path.name}")
    namespace = {
        "App": App,
        "Gui": Gui,
        "Part": Part,
        "__file__": str(macro_path),
        "__name__": "__freecad_codex_macro__",
    }
    exec(compile(macro_path.read_text(encoding="utf-8"), str(macro_path), "exec"), namespace)
    return {
        "macroFile": macro_path.name,
        "activeDocument": App.ActiveDocument.Name if App.ActiveDocument else None,
    }


def _dispatch(payload):
    action = payload.get("action")
    if action == "ping":
        return {
            "bridgeVersion": BRIDGE_VERSION,
            "freecadVersion": ".".join(App.Version()[:3]),
            "activeDocument": App.ActiveDocument.Name if App.ActiveDocument else None,
        }
    if action == "create_test_part":
        return _create_test_part(payload)
    if action == "update_test_part":
        return _update_test_part(payload)
    if action == "model_info":
        return _model_info(payload)
    if action == "export_stl":
        return _export_stl(payload)
    if action == "run_macro":
        return _run_macro(payload)
    raise ValueError(f"Unsupported action: {action}")


class _BridgeRequestHandler(socketserver.StreamRequestHandler):
    def handle(self):
        raw = self.rfile.readline(MAX_REQUEST_BYTES + 1)
        if len(raw) > MAX_REQUEST_BYTES:
            response = {"ok": False, "error": "Request is too large"}
        else:
            try:
                payload = json.loads(raw.decode("utf-8"))
                event = threading.Event()
                job = {"payload": payload, "event": event, "response": None}
                self.server.bridge.request_queue.put(job)
                if not event.wait(60.0):
                    response = {"ok": False, "error": "FreeCAD request timed out"}
                else:
                    response = job["response"]
            except Exception as exc:
                response = {"ok": False, "error": str(exc)}
        self.wfile.write((json.dumps(response, ensure_ascii=False) + "\n").encode("utf-8"))


class _LoopbackServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class FreeCADCodexBridge:
    def __init__(self):
        self.request_queue = queue.Queue()
        self.server = _LoopbackServer((HOST, PORT), _BridgeRequestHandler)
        self.server.bridge = self
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            name="FreeCADCodexBridge",
            daemon=True,
        )
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self._drain_queue)

    def start(self):
        self.thread.start()
        self.timer.start(50)

    def stop(self):
        self.timer.stop()
        self.server.shutdown()
        self.server.server_close()

    def _drain_queue(self):
        while True:
            try:
                job = self.request_queue.get_nowait()
            except queue.Empty:
                break
            try:
                job["response"] = {"ok": True, "result": _dispatch(job["payload"])}
            except Exception as exc:
                job["response"] = {
                    "ok": False,
                    "error": str(exc),
                    "traceback": traceback.format_exc(),
                }
            finally:
                job["event"].set()


existing = getattr(builtins, "_freecad_codex_bridge", None)
if existing is not None and existing.thread.is_alive():
    print(f"FreeCAD Codex bridge already running on {HOST}:{PORT}")
else:
    bridge = FreeCADCodexBridge()
    bridge.start()
    builtins._freecad_codex_bridge = bridge
    print(f"FreeCAD Codex bridge {BRIDGE_VERSION} running on {HOST}:{PORT}")
