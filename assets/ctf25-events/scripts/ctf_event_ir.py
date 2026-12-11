"""Export an editable JSON view of Fusion events and build it against its source."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

from ctf_expression import UnmappedExpression, UnquotedObjectName, decode_expression, encode_expression
from ctf_events import (
    ACT_NAMES, COND_NAMES, TYAL, Obj, Package, UnsupportedBehaviorWrapper, load_catalog, new_event,
    read_payload, require, template,
)
from verify_events import parse as verify_stream

FORMAT = "cf-cnc-v25-event-ir/1"
RECIPE_FORMAT = "cf-cnc-v25-event-recipe/1"
INTEGER_HEADER = bytes.fromhex("0000ffff00000a00")
OPERATORS = ("=", "<>", "<=", "<", ">=", ">")
POSITION_COMPARISONS = ((True, 2, -17), (True, 2, -16))
IMMEDIATE_TEMPLATES = ("keyboard_press", "key_press", "on_loop", "on_foreach")
OVERLAP_TEMPLATES = {"overlap_group", "not_overlap_group"}
LOOP_RECORDS = {(True, -1, -16), (True, 2, -41), (False, -1, 14), (False, 2, 76)}
LOOP_NAME_PREFIX = bytes.fromhex("0000ffff0300")
LOOP_NAME_SUFFIX = b"\0" * 6
EVENT_VERSION = bytes.fromhex("06040100")


class PlanIssue(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


PLAN_ROUTES = {
    "source_mismatch": ("needs_input", "Use the same source export, or export a fresh editable view."),
    "source_format": ("needs_input", "Copy the specific event lines in Fusion and export those events."),
    "source_invalid": ("needs_input", "Check the source export or copy and export the event lines again."),
    "input_file": ("needs_input", "Check the input path or provide the missing file."),
    "object_missing": ("needs_input", "Get a target export containing the exact named object."),
    "object_ambiguous": ("needs_input", "Confirm the exact object and get an unambiguous target export."),
    "object_name_required": ("needs_input", "Resolve the name from the request or target project, or ask for it."),
    "object_undeclared": ("needs_input", "Declare the exact confirmed Active with --active, or use assemble with a target export."),
    "target_export_required": ("needs_input", "Use assemble with a target export to bind the qualifier or object metadata."),
    "unknown_template": ("needs_rule", "Check the template catalog. If the operation is absent, deliver the manual event list or request a minimal export to add a rule separately."),
    "unsupported_object": ("needs_rule", "Check the object's operations in Fusion help and deliver a manual event list."),
    "unmapped_expression": ("needs_rule", "Check Fusion help and provide the native expression for the editor; request a minimal export if binary support is needed."),
    "unsupported_edit": ("needs_rule", "Keep opaque fields unchanged or provide the exact edit for the Fusion editor."),
    "resize_edit": ("needs_rule", "Assemble a new event if the placement and behavior are equivalent; otherwise edit in Fusion."),
    "invalid_plan": ("correct_plan", "Correct the reported recipe field or syntax and retry."),
}


def diagnostic(error):
    if isinstance(error, PlanIssue):
        code = error.code
    elif isinstance(error, UnsupportedBehaviorWrapper):
        code = "source_format"
    elif isinstance(error, OSError):
        code = "input_file"
    elif isinstance(error, UnmappedExpression):
        code = "unmapped_expression"
    else:
        code = "invalid_plan"
    status, next_step = PLAN_ROUTES[code]
    if status == "needs_rule":
        next_step += (
            " Preserve instance selection. Deliver the complete native Fusion event list. "
            "For binary delivery, ask for one copied event line containing the exact missing "
            "condition, action, or expression, with its object, parameters and relevant trigger context. "
            "Do not generate a candidate that drops required filters or changes behavior."
        )
    return {"status": status, "code": code, "message": str(error), "next": next_step}


def parse_source(payload):
    try:
        return Package.from_bytes(payload)
    except (ValueError, struct.error) as exc:
        raise PlanIssue("source_invalid", str(exc)) from exc


def read_loop_name(body):
    if (len(body) < 14 or not body.startswith(LOOP_NAME_PREFIX)
            or not body.endswith(LOOP_NAME_SUFFIX)
            or struct.unpack_from("<H", body, 6)[0] != len(body) - 6):
        return None
    try:
        name = body[8:-6].decode("utf-16-le")
    except UnicodeDecodeError:
        return None
    return None if "\0" in name else name


def constant(body, size=16, comparison=False):
    expected = INTEGER_HEADER[2:] if comparison else INTEGER_HEADER
    start = 2 if comparison else 0
    return len(body) == size and body[start:8] == expected and not any(body[12:])


def editable_fields(record):
    """Map semantic field names to (parameter index, offset, packing format, bounds)."""
    types = tuple(p.type for p in record.params)
    bodies = [p.body for p in record.params]
    identity = record.is_cond, record.type, record.op
    fields = {}
    compare = identity == (True, 2, -27)
    assign = identity in ((False, 2, 31), (False, 2, 32))
    if (compare or assign) and len(types) == 2 and types[1] == (23 if compare else 22):
        if types[0] == 50 and len(bodies[0]) == 6 and bodies[0][4:] == b"\0\0":
            fields["variable_index"] = (0, 0, "<I", 0, 0xFFFFFFFF)
        elif types[0] == 53 and constant(bodies[0]):
            fields["variable_index"] = (0, 8, "<I", 0, 0xFFFFFFFF)
        if compare and len(bodies[1]) >= 2:
            if struct.unpack_from("<H", bodies[1])[0] < len(OPERATORS):
                fields["operator"] = (1, 0, "<H", 0, len(OPERATORS) - 1)
        if constant(bodies[1], comparison=compare):
            fields["value"] = (1, 8, "<i", -(2**31), 2**31 - 1)
    elif identity in POSITION_COMPARISONS and types == (23,) and len(bodies[0]) >= 2:
        if struct.unpack_from("<H", bodies[0])[0] < len(OPERATORS):
            fields["operator"] = (0, 0, "<H", 0, len(OPERATORS) - 1)
            if constant(bodies[0], comparison=True):
                fields["value"] = (0, 8, "<i", -(2**31), 2**31 - 1)
    elif identity == (False, 2, 49) and types == (61, 45):
        if len(bodies[0]) == 6 and bodies[0][4:] == b"\0\0":
            fields["variable_index"] = (0, 0, "<I", 0, 0xFFFFFFFF)
    elif identity in ((True, 2, -25), (True, 2, -24), (False, 2, 35), (False, 2, 36), (False, 2, 37)):
        if types == (22,) and any(constant(bodies[0], size=n) for n in (18, 34)):
            if struct.unpack_from("<I", bodies[0], 8)[0] <= 31:
                fields["flag_index"] = (0, 8, "<I", 0, 31)
    elif identity == (True, -6, -1) and types == (14,) and len(bodies[0]) == 4 and bodies[0][1:] == bytes(3):
        fields["key_code"] = (0, 0, "<I", 1, 254)
    elif identity in ((True, -7, -4), (True, -7, -6)):
        if types == (17,) and len(bodies[0]) == 4:
            mask = struct.unpack_from("<I", bodies[0])[0]
            if 1 <= mask <= 63:
                fields["input_mask"] = (0, 0, "<I", 1, 63)
    elif identity in LOOP_RECORDS and types and types[0] == 45:
        if read_loop_name(bodies[0]) is not None:
            fields["loop_name"] = (0, 0, "loop_name", 0, 32766)
        if identity == (False, -1, 14) and types == (45, 22) and constant(bodies[1]):
            fields["loop_count"] = (1, 8, "<i", -(2**31), 2**31 - 1)
    return fields


def expression_kind(record, layout):
    identity = record.is_cond, record.type, record.op
    if identity in POSITION_COMPARISONS and "operator" in layout:
        return "n"
    if "variable_index" not in layout:
        return None
    if identity == (False, 2, 49):
        return "s"
    if identity in ((False, 2, 31), (False, 2, 32)) or "operator" in layout:
        return "n"
    return None


def expression_body(expression, kind, label, resolve_object):
    try:
        return encode_expression(expression, kind, resolve_object)
    except UnmappedExpression as exc:
        raise PlanIssue("unmapped_expression", f"{label}: {exc}") from exc
    except PlanIssue:
        raise
    except ValueError as exc:
        raise ValueError(f"{label}: {exc}") from exc


def set_expression(record, expression, kind, label, resolve_object, preserve_length=False):
    param = record.params[-1]
    body = expression_body(expression, kind, label, resolve_object)
    if param.type == 23:
        body = param.body[:2] + body[2:]
    if preserve_length and len(body) != len(param.body):
        raise PlanIssue("resize_edit", f"{label}: expression size changed")
    param.body = body


def expression_names(objects):
    counts = Counter(obj.name for obj in objects)
    return {obj.id: obj.name for obj in objects
            if counts[obj.name] == 1 and obj.type in (2, 3)
            and obj.cls == "Sprite" and obj.subtype == 2}


def expression_resolver(names):
    ids = {name: object_id for object_id, name in names.items()}

    def resolve(name):
        if name not in ids:
            raise PlanIssue("object_missing", f"expression object {name!r} needs a unique supported binding in the event package")
        return ids[name]

    return resolve


def record_view(record, index, names, bindings=None):
    labels = COND_NAMES if record.is_cond else ACT_NAMES
    fields = {}
    layout = editable_fields(record)
    for key, (param, offset, fmt, _, _) in layout.items():
        body = record.params[param].body
        value = read_loop_name(body) if fmt == "loop_name" else struct.unpack_from(fmt, body, offset)[0]
        fields[key] = OPERATORS[value] if key == "operator" else value
    kind = expression_kind(record, layout)
    if kind is not None and "value" not in fields:
        param = record.params[-1]
        body = b"\0\0" + param.body[2:] if param.type == 23 else param.body
        expression = decode_expression(body, kind, bindings)
        if expression is not None:
            fields["expression"] = expression
    params = [
        {"type": param.type, "bytes": len(param.body)}
        for param in record.params
    ]
    for param, info in zip(record.params, params):
        if param.type == 1 and len(param.body) == 8:
            object_id = struct.unpack_from("<H", param.body, 2)[0]
            info["object_id"] = object_id
            info["object"] = names.get(object_id)
    return {
        "index": index,
        "name": labels.get((record.type, record.op), "Unknown opcode"),
        "object_type": record.type,
        "opcode": record.op,
        "object_id": record.obj,
        "object": names.get(record.obj) if record.type >= 0 else None,
        "negated": record.inverted,
        "params": params,
        "edit": fields,
    }


def event_view(event, index, names, bindings):
    return {
        "index": index,
        "depth": event.depth,
        "child": bool(event.flags & 0x8000),
        "conditions": [record_view(r, i, names, bindings) for i, r in enumerate(event.conds)],
        "actions": [record_view(r, i, names, bindings) for i, r in enumerate(event.acts)],
    }


def document_header(package, digest):
    return {
        "format": FORMAT,
        "source_sha256": digest,
        "event_count": len(package.events),
        "objects": [{"id": obj.id, "name": obj.name, "qualifier": obj.group_id}
                    for obj in package.objects],
    }


def export_view(payload, start=0, count=None):
    package = Package.from_bytes(payload)
    require(0 <= start <= len(package.events), "start index outside event list")
    require(count is None or count >= 0, "count must be nonnegative")
    end = None if count is None else start + count
    names = {obj.id: obj.name for obj in package.objects}
    bindings = expression_names(package.objects)
    document = document_header(package, hashlib.sha256(payload).hexdigest())
    document["events"] = [event_view(event, i, names, bindings)
                          for i, event in enumerate(package.events[start:end], start)]
    return document


def apply_record(record, spec, index, names, label, bindings, resolve_object):
    expected = record_view(record, index, names, bindings)
    if not isinstance(spec, dict) or set(spec) != set(expected):
        raise ValueError(f"{label}: record schema differs from source")
    # Older views used this placeholder before these actions were named.
    if (not record.is_cond and (record.type, record.op) in ((-1, 14), (2, 76), (2, 49))
            and spec["name"] == "Unknown opcode"):
        expected["name"] = "Unknown opcode"
    if (record.is_cond, record.type, record.op) in POSITION_COMPARISONS and spec["name"] == "Unknown opcode":
        expected["name"] = "Unknown opcode"
    require(all(spec[key] == value for key, value in expected.items() if key != "edit"),
            f"{label}: only fields under edit may change")
    fields = spec["edit"]
    layout = editable_fields(record)
    allowed = set(expected["edit"])
    if expression_kind(record, layout) and "value" in allowed:
        allowed.add("expression")
    if isinstance(fields, dict) and "expression" in fields and "expression" not in allowed:
        raise PlanIssue("unsupported_edit", f"{label}: original expression cannot be edited as text")
    require(isinstance(fields, dict) and set(fields) <= allowed,
            f"{label}: unrecognized edit field")
    if "loop_name" in fields:
        new_name = fields["loop_name"]
        require(isinstance(new_name, str), f"{label}: loop_name must be text")
        if len(new_name.encode("utf-16-le")) != len(expected["edit"]["loop_name"].encode("utf-16-le")):
            raise PlanIssue("resize_edit", f"{label}: changing the loop name length requires a new event")
    values = {**expected["edit"], **fields}
    values.pop("expression", None)
    if "expression" in fields:
        require("value" not in fields, f"{label}: use expression or value, not both")
        values.pop("value", None)
        apply_fields(record, values, {k: v for k, v in layout.items() if k != "value"}, label)
        set_expression(record, fields["expression"], expression_kind(record, layout), label, resolve_object,
                       preserve_length=True)
    else:
        apply_fields(record, values, layout, label)


def apply_fields(record, fields, layout, label):
    require(isinstance(fields, dict) and set(fields) == set(layout),
            f"{label}: expected edit fields {', '.join(layout) or '(none)'}")
    for key, (param, offset, fmt, low, high) in layout.items():
        value = fields[key]
        if fmt == "loop_name":
            require(isinstance(value, str) and "\0" not in value,
                    f"{label}: loop_name must be text without NUL")
            encoded = value.encode("utf-16-le")
            require(len(encoded) <= high, f"{label}: loop name is too long")
            record.params[param].body = (LOOP_NAME_PREFIX + struct.pack("<H", len(encoded) + 8)
                                         + encoded + LOOP_NAME_SUFFIX)
            continue
        if key == "operator":
            require(value in OPERATORS, f"{label}: unsupported operator {value!r}")
            value = OPERATORS.index(value)
        require(type(value) is int and low <= value <= high,
                f"{label}: {key} must be an integer in {low}..{high}")
        body = bytearray(record.params[param].body)
        struct.pack_into(fmt, body, offset, value)
        record.params[param].body = bytes(body)


def build_package(payload, document):
    require(isinstance(document, dict) and document.get("format") == FORMAT,
            "unsupported event JSON format")
    digest = hashlib.sha256(payload).hexdigest()
    if document.get("source_sha256") != digest:
        raise PlanIssue("source_mismatch", "source payload SHA-256 differs from exported JSON")
    package = parse_source(payload)
    if package.to_bytes() != payload:
        raise PlanIssue("source_invalid", "source cannot be rebuilt byte-for-byte")
    names = {obj.id: obj.name for obj in package.objects}
    bindings = expression_names(package.objects)
    resolve_object = expression_resolver(bindings)
    require({k: v for k, v in document.items() if k != "events"} == document_header(package, digest),
            "document metadata differs from source")
    specs = document.get("events")
    require(isinstance(specs, list), "events must be an array")
    seen = set()
    for spec in specs:
        require(isinstance(spec, dict), "event must be an object")
        index = spec.get("index")
        require(type(index) is int and 0 <= index < len(package.events) and index not in seen,
                f"invalid or duplicate event index: {index!r}")
        seen.add(index)
        event = package.events[index]
        require(set(spec) == {"index", "depth", "child", "conditions", "actions"}
                and spec["depth"] == event.depth
                and spec["child"] is bool(event.flags & 0x8000),
                f"event {index}: hierarchy differs from source")
        for key, records in (("conditions", event.conds), ("actions", event.acts)):
            require(isinstance(spec[key], list) and len(spec[key]) == len(records),
                    f"event {index}: {key} count differs from source")
            for j, (record, record_spec) in enumerate(zip(records, spec[key])):
                apply_record(record, record_spec, j, names, f"event {index} {key}[{j}]",
                             bindings, resolve_object)
    return verify_package(package)


def verify_package(package):
    errors = package.verify()
    require(not errors, "; ".join(errors))
    verify_stream(package.to_bytes(), set())
    return package


def recipe_fields(entry, record):
    if entry.get("fixed_fields", False):
        return {}
    return editable_fields(record)


def template_catalog(templates):
    catalog = {}
    for name, entry in templates.items():
        source, event, side, index = entry["source"]
        record = template(name, templates)
        binding = {"object": "Active object name"} if record.type == 2 else {}
        if "object_name" in entry:
            binding["object"] = entry["object_name"]
        elif name in OVERLAP_TEMPLATES:
            binding["other"] = "qualifier name"
        layout = recipe_fields(entry, record)
        kind = expression_kind(record, layout)
        fields = list(layout)
        if kind == "s":
            fields.append("expression")
        catalog[name] = {
            "kind": "condition" if side == "C" else "action",
            "operation": (COND_NAMES if record.is_cond else ACT_NAMES)
            .get((record.type, record.op), name),
            "source": [source, event, side, index],
            **binding,
            "edit_fields": fields,
            "can_generate": True,
            "source_edit_fields": list(editable_fields(record)),
            "next": "Use the template in a recipe. For edits, inspect the target record with export.",
            **({"aliases": entry["aliases"]} if "aliases" in entry else {}),
            **({"expression": {"type": "number", "replaces": "value"}} if kind == "n" else {}),
            **({"position": "first condition of a top-level event"}
               if name in IMMEDIATE_TEMPLATES else {}),
        }
    return catalog


def compile_record(spec, is_cond, objects, catalog, label, resolve_object):
    name = spec.get("template")
    entry = catalog[name]
    record = template(name, catalog)
    require(record.is_cond == is_cond, f"{label}: wrong template kind for {name!r}")
    keys = {"template", "edit"}
    if record.type == 2:
        keys.add("object")
        if "object" not in spec:
            raise PlanIssue("object_name_required", f"{label}: object name is required")
        obj = objects.get(spec.get("object"))
        require(obj is not None and obj.type == 2, f"{label}: object must name an Active")
        if "object_name" in entry:
            require(obj.name == entry["object_name"],
                    f"{label}: template requires object {entry['object_name']!r}")
        if "fixed_object_id" in entry:
            require(obj.id == entry["fixed_object_id"],
                    f"{label}: expression requires original object ID {entry['fixed_object_id']}")
        record.obj = obj.id
    else:
        # System/player/sound templates use the observed placeholder object ID 0.
        require(record.type < 0 and record.obj == 0, f"{label}: unsupported template object binding")
    if name in OVERLAP_TEMPLATES:
        keys.add("other")
        if "other" not in spec:
            raise PlanIssue("object_name_required", f"{label}: qualifier name is required in other")
        other = objects.get(spec.get("other"))
        require(other is not None and other.type == 3, f"{label}: other must name a qualifier")
        require(len(record.params) == 1 and record.params[0].type == 1
                and len(record.params[0].body) == 8, f"{label}: unexpected overlap parameter layout")
        param = record.params[0]
        body = bytearray(param.body)
        struct.pack_into("<H", body, 2, other.id)
        param.body = bytes(body)
    require(set(spec) <= keys, f"{label}: unexpected fields for template {name!r}")
    fields = spec.get("edit", {})
    layout = recipe_fields(entry, record)
    kind = expression_kind(record, layout)
    if isinstance(fields, dict) and "expression" in fields:
        if kind is None:
            raise PlanIssue("unsupported_edit", f"{label}: this template does not accept expression text")
        apply_fields(record, {k: v for k, v in fields.items() if k != "expression"},
                     {k: v for k, v in layout.items() if k != "value"}, label)
        set_expression(record, fields["expression"], kind, label, resolve_object)
    else:
        require(kind != "s", f"{label}: edit.expression is required")
        apply_fields(record, fields, layout, label)
    if name == "start_loop":
        require(spec["edit"]["loop_count"] >= 1, f"{label}: loop_count must be positive")
    if name in ("on_loop", "on_foreach", "start_loop", "start_foreach"):
        require(bool(spec["edit"]["loop_name"]), f"{label}: loop_name must not be empty")
    return record


def compile_recipe(payload, document, catalog=None, *, active_names=()):
    catalog = load_catalog() if catalog is None else catalog
    require(isinstance(document, dict) and set(document) == {"format", "events"}
            and document["format"] == RECIPE_FORMAT, "unsupported event recipe format")
    specs = document["events"]
    require(isinstance(specs, list) and 1 <= len(specs) <= 65535,
            "recipe must contain 1..65535 events")
    referenced = {}
    pinned = set()

    def collect_object(name):
        referenced[name] = None
        return 0  # Validation pass; package IDs are assigned after collecting all references.

    for i, spec in enumerate(specs):
        require(isinstance(spec, dict) and set(spec) == {"conditions", "actions"},
                f"event {i}: expected conditions and actions")
        for key, minimum in (("conditions", 1), ("actions", 0)):
            records = spec[key]
            require(isinstance(records, list) and minimum <= len(records) <= 255,
                    f"event {i}: expected {minimum}..255 {key}")
            for j, record in enumerate(records):
                require(isinstance(record, dict), f"event {i}: record must be an object")
                name = record.get("template")
                require(isinstance(name, str) and name, f"event {i} {key}[{j}]: template name is required")
                if name not in catalog:
                    raise PlanIssue("unknown_template", f"event {i} {key}[{j}]: unknown template {name!r}")
                entry = catalog[name]
                if "fixed_object_id" in entry:
                    require(entry["fixed_object_id"] == 0 and isinstance(entry.get("object_name"), str),
                            f"event {i}: unsupported fixed object binding")
                    pinned.add(entry["object_name"])
                for field in ("object", "other"):
                    if field in record:
                        name = record[field]
                        if not isinstance(name, str) or not name.strip():
                            raise PlanIssue("object_name_required",
                                            f"event {i} {key}[{j}]: {field} must be a name")
                        referenced[name] = None
                        if payload is None and field == "other":
                            raise PlanIssue("target_export_required", f"event {i} {key}[{j}]: qualifier {name!r} requires a target export")
                edits = record.get("edit")
                if isinstance(edits, dict) and "expression" in edits:
                    base = template(record["template"], catalog)
                    kind = expression_kind(base, recipe_fields(entry, base))
                    if kind is not None:
                        expression_body(edits["expression"], kind, f"event {i} {key}[{j}]", collect_object)

    if payload is None:
        require(all(isinstance(name, str) and name.strip() for name in active_names),
                "--active requires a nonblank exact object name")
        require(len(set(active_names)) == len(active_names), "duplicate --active name")
        source_objects = [Obj(i, 2, name) for i, name in enumerate(active_names)]
    else:
        source = parse_source(payload)
        if source.version != EVENT_VERSION:
            raise PlanIssue("source_format", "object catalog comes from an unsupported event format version")
        source_objects = source.objects
    if not referenced:
        # Catch an unnamed Active before reporting the standalone package limitation.
        for i, spec in enumerate(specs):
            for key in ("conditions", "actions"):
                for j, record in enumerate(spec[key]):
                    if template(record["template"], catalog).type == 2:
                        raise PlanIssue("object_name_required",
                                        f"event {i} {key}[{j}]: object name is required")
        raise PlanIssue("unsupported_object", "standalone recipe requires at least one referenced Active")
    require(len(referenced) <= 65536, "recipe references too many objects")
    require(len(pinned) <= 1, "templates require different objects in slot 0")
    bindings = []
    for name in referenced:
        matches = [obj for obj in source_objects if obj.name == name]
        if not matches:
            if payload is None:
                raise PlanIssue("object_undeclared", f"object {name!r} needs an explicit --active declaration")
            raise PlanIssue("object_missing", f"object {name!r} is missing from the target export")
        if len(matches) > 1:
            raise PlanIssue("object_ambiguous", f"object {name!r} is ambiguous in the target export")
        obj = matches[0]
        if obj.cls != "Sprite" or obj.subtype != 2 or obj.type not in (2, 3):
            raise PlanIssue("unsupported_object", f"unsupported object class for {name!r}")
        bindings.append(obj)
    bindings.sort(key=lambda obj: (obj.type, obj.name not in pinned))
    require(bindings[0].type == 2, "recipe must reference at least one Active")
    objects = {obj.name: Obj(i, obj.type, obj.name, group_id=obj.group_id)
               for i, obj in enumerate(bindings)}
    resolve_object = expression_resolver(expression_names(objects.values()))

    events = []
    for i, spec in enumerate(specs):
        for j, record in enumerate(spec["conditions"]):
            require(j == 0 or record.get("template") not in IMMEDIATE_TEMPLATES,
                    f"event {i}: an immediate template must be the first condition")
        conditions = [compile_record(r, True, objects, catalog, f"event {i} condition {j}", resolve_object)
                      for j, r in enumerate(spec["conditions"])]
        actions = [compile_record(r, False, objects, catalog, f"event {i} action {j}", resolve_object)
                   for j, r in enumerate(spec["actions"])]
        event = new_event(conditions, actions, event_id=i + 1, prev=i)
        events.append(event)
    tail = b"TYAL" + struct.pack("<I", len(TYAL)) + TYAL + b"!DNE"
    return verify_package(Package(EVENT_VERSION, 0x30, events, list(objects.values()), tail))


def print_json(data):
    print(json.dumps(data, indent=2, ensure_ascii=False))


def read_plan(args, route):
    document = json.loads(args.document.read_bytes())
    if route == "standalone":
        require(not getattr(args, "source", None), "standalone takes --active names instead of a source export")
        return compile_recipe(None, document, load_catalog(args.extra_templates),
                              active_names=args.active), document
    require(not getattr(args, "active", None), "--active is only supported by standalone")
    if args.source is None:
        raise PlanIssue("input_file", f"{route} requires a source export")
    try:
        payload = read_payload(args.source)
    except UnsupportedBehaviorWrapper:
        raise
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise PlanIssue("source_invalid", str(exc)) from exc
    if route == "assemble":
        package = compile_recipe(payload, document, load_catalog(args.extra_templates))
    else:
        require(not getattr(args, "extra_templates", None), "build does not take extra templates")
        package = build_package(payload, document)
    return package, document


def review_plan(package, document, route, output, payload):
    names = {obj.id: obj.name for obj in package.objects}
    bindings = expression_names(package.objects)
    indices = (range(len(package.events)) if route in ("assemble", "standalone")
               else [spec["index"] for spec in document["events"]])
    return {
        "status": "ready",
        "route": route,
        "output": str(output.resolve()),
        "verification": "local_structure",
        "payload_sha256": hashlib.sha256(payload).hexdigest(),
        "event_count": len(package.events),
        "events": [event_view(package.events[i], i, names, bindings) for i in indices],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="write the readable JSON view")
    export.add_argument("source", type=Path)
    export.add_argument("output", type=Path)
    export.add_argument("--start", type=int, default=0, help="zero-based first event")
    export.add_argument("--count", type=int, help="limit number of events in the view")
    build = commands.add_parser("build", help="apply JSON edits and write clipboard JSON")
    build.add_argument("source", type=Path)
    build.add_argument("document", type=Path)
    build.add_argument("output", type=Path)
    assemble = commands.add_parser("assemble", help="compile a recipe into a standalone event package")
    assemble.add_argument("source", type=Path, help="target export supplying object names and qualifiers")
    assemble.add_argument("document", type=Path)
    assemble.add_argument("output", type=Path)
    standalone = commands.add_parser("standalone", help="compile new top-level events for named Active objects without an export")
    standalone.add_argument("document", type=Path)
    standalone.add_argument("output", type=Path)
    for writer in (build, assemble, standalone):
        writer.add_argument("--review", action="store_true", help="print the built event review as JSON")
        writer.add_argument("--review-output", type=Path, help="write the built event review as UTF-8 JSON")
    preflight = commands.add_parser("preflight", help="check a plan without writing an event package")
    preflight.add_argument("route", choices=("assemble", "standalone", "build"))
    preflight.add_argument("source", type=Path, nargs="?")
    preflight.add_argument("document", type=Path)
    for command in (standalone, preflight):
        command.add_argument("--active", action="append", default=[], help="exact name of an ordinary Active; repeat for each object")
    objects = commands.add_parser("objects", help="list object names and types without dumping events")
    objects.add_argument("source", type=Path)
    templates = commands.add_parser("templates", help="list recipe templates and their editable fields")
    templates.add_argument("--find", help="filter by template name or readable operation label")
    check = commands.add_parser("check-expression", help="validate calculation text without an event export",
                                epilog="For expressions containing double quotes, use --file expression.txt.")
    check.add_argument("text", nargs="?", help="Fusion expression text")
    check.add_argument("--file", type=Path, help="read the expression from a UTF-8 or BOM-marked UTF-16 text file")
    check.add_argument("--type", choices=("number", "string"), default="number")
    for command in (assemble, standalone, preflight, templates):
        command.add_argument("--extra-templates", type=Path, help="append an engine's template catalog")
    args = parser.parse_args()
    try:
        if args.command == "check-expression":
            require((args.text is None) != (args.file is None), "supply expression text or --file")
            expression = args.text
            if args.file is not None:
                data = args.file.read_bytes()
                encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
                expression = data.decode(encoding)
            encode_expression(expression, "n" if args.type == "number" else "s", lambda name: 0)
            print("PASS: expression uses the supported Fusion calculation syntax")
            return
        if args.command == "templates":
            catalog = template_catalog(load_catalog(args.extra_templates))
            if args.find is not None:
                needle = "".join(args.find.casefold().split())
                catalog = {name: entry for name, entry in catalog.items()
                           if any(needle in "".join(term.casefold().split())
                                  for term in (name, entry["operation"], *entry.get("aliases", [])))}
            print_json(catalog)
            return
        if args.command == "objects":
            package = Package.load(args.source)
            print_json([{"name": obj.name, "type": obj.type, "class": obj.cls, "qualifier": obj.group_id}
                        for obj in package.objects])
            return
        if args.command == "preflight":
            package, _ = read_plan(args, args.route)
            print_json({"status": "ready", "route": args.route,
                        "event_count": len(package.events), "verification": "local_structure"})
            return
        inputs = [args.source] if args.command == "export" else [args.document]
        if args.command in ("build", "assemble"):
            inputs.append(args.source)
        if args.command in ("assemble", "standalone") and args.extra_templates is not None:
            inputs.append(args.extra_templates)
        require(all(args.output.resolve() != path.resolve() for path in inputs),
                "output must not overwrite an input")
        review_output = getattr(args, "review_output", None)
        if review_output is not None:
            require(all(review_output.resolve() != path.resolve() for path in [*inputs, args.output]),
                    "review output must differ from inputs and clipboard output")
        if args.command == "export":
            document = export_view(read_payload(args.source), args.start, args.count)
            args.output.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n",
                                   encoding="utf-8")
        else:
            package, document = read_plan(args, args.command)
            payload = package.save(args.output)
            if args.review or review_output is not None:
                review = review_plan(package, document, args.command, args.output, payload)
                if review_output is not None:
                    review_output.write_text(json.dumps(review, indent=2, ensure_ascii=False) + "\n",
                                             encoding="utf-8")
                if args.review:
                    print_json(review)
                    return
        print(args.output)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, struct.error) as exc:
        report = diagnostic(exc)
        if args.command == "check-expression" and args.file is None and isinstance(exc, UnquotedObjectName):
            report["next"] = ("Save the original Fusion expression, including its double quotes, to a UTF-8 "
                              "file and run check-expression --file PATH. Shells can strip inline quotes.")
        if args.command == "preflight":
            print_json({**report, "route": args.route})
            parser.exit(1)
        parser.exit(1, f"FAIL [{report['code']}]: {report['message']}\nNext: {report['next']}\n")


if __name__ == "__main__":
    main()
