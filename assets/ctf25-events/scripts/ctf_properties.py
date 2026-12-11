"""Convert Fusion object property clipboard data to and from readable JSON."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct

from ctf_events import require


FORMAT = "cf-fusion-object-properties/1"
KINDS = {
    "values": ("MMF2VALUES", 1),
    "strings": ("MMF2STRINGS", 6),
    "flags": ("MMF2FLAGS", 8),
}


def read_clipboard(path, kind):
    doc = json.loads(path.read_bytes())
    require(isinstance(doc, dict) and isinstance(doc.get("Formats"), list),
            "expected clipboard JSON with a Formats array")
    names = {KINDS[kind][0]} if kind else {name for name, _ in KINDS.values()}
    records = [record for record in doc["Formats"] if isinstance(record, dict)
               and record.get("Name") in names and record.get("Storage") == "HGLOBAL"]
    require(len(records) == 1,
            "expected one supported property format; use --kind to select from a mixed capture")
    record = records[0]
    payload = base64.b64decode(record["Base64"], validate=True)
    require(len(payload) == record["Length"], "clipboard payload length mismatch")
    require(hashlib.sha256(payload).hexdigest() == record["SHA256"].lower(),
            "clipboard payload SHA-256 mismatch")
    kind = next(kind for kind, (name, _) in KINDS.items() if name == record["Name"])
    return kind, payload


def decode(kind, payload):
    require(len(payload) >= 8, "truncated property header")
    marker, count = struct.unpack_from("<II", payload)
    require(marker == KINDS[kind][1], "property header does not match clipboard format")
    require(count <= (len(payload) - 8) // 12, "record count exceeds payload size")
    offset = 8
    records = []
    seen = set()

    def number(fmt="<I"):
        nonlocal offset
        require(offset + 4 <= len(payload), f"truncated number at byte {offset}")
        value, = struct.unpack_from(fmt, payload, offset)
        offset += 4
        return value

    def wide():
        nonlocal offset
        size = number() * 2
        require(size <= len(payload) - offset, f"truncated UTF-16 text at byte {offset}")
        result = payload[offset:offset + size].decode("utf-16-le")
        offset += size
        return result

    for _ in range(count):
        index = number()
        require(index not in seen, f"duplicate property index {index}")
        seen.add(index)
        if kind == "strings":
            value = wide()
        elif kind == "flags":
            state = number()
            require(state in (0, 1), f"unsupported Flag state at index {index}: {state}")
            value = bool(state)
        else:
            value = number("<i")
        records.append({"index": index, "name": wide(), "value": value})
    require(offset == len(payload), f"unexpected trailing bytes at byte {offset}")
    return {"format": FORMAT, "kind": kind, "records": records}


def encode(doc):
    require(isinstance(doc, dict) and set(doc) == {"format", "kind", "records"}
            and doc["format"] == FORMAT, f"expected {FORMAT} JSON")
    kind, records = doc["kind"], doc["records"]
    require(isinstance(kind, str) and kind in KINDS, "kind must be values, strings, or flags")
    require(isinstance(records, list), "records must be an array")
    payload = bytearray(struct.pack("<II", KINDS[kind][1], len(records)))
    seen = set()

    def put_text(value, label):
        require(isinstance(value, str), f"{label} must be text")
        encoded = value.encode("utf-16-le")
        payload.extend(struct.pack("<I", len(encoded) // 2))
        payload.extend(encoded)

    for row, record in enumerate(records):
        require(isinstance(record, dict) and set(record) == {"index", "name", "value"},
                f"record {row}: expected index, name, and value")
        index, name, value = record["index"], record["name"], record["value"]
        require(type(index) is int and 0 <= index <= 0xFFFFFFFF,
                f"record {row}: index must be a nonnegative 32-bit integer")
        require(index not in seen, f"duplicate property index {index}")
        seen.add(index)
        payload.extend(struct.pack("<I", index))
        if kind == "strings":
            put_text(value, f"property {index} value")
        elif kind == "flags":
            require(type(value) is bool, f"property {index}: Flag value must be true or false")
            payload.extend(struct.pack("<I", value))
        else:
            require(type(value) is int and -(2**31) <= value < 2**31,
                    f"property {index}: expected a signed 32-bit integer")
            payload.extend(struct.pack("<i", value))
        put_text(name, f"property {index} name")
    return bytes(payload)


def clipboard_document(kind, payload):
    return {"Version": 1, "Formats": [{
        # The bridge registers the real ID by name on import.
        "Id": 0xC000,
        "Name": KINDS[kind][0],
        "Storage": "HGLOBAL",
        "Length": len(payload),
        "SHA256": hashlib.sha256(payload).hexdigest(),
        "Base64": base64.b64encode(payload).decode("ascii"),
    }]}


def write_json(path, doc):
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="decode a clipboard capture to readable JSON")
    build = commands.add_parser("build", help="encode editable JSON to a clipboard package")
    verify = commands.add_parser("verify", help="check integrity and a byte-for-byte round trip")
    for command in (export, build, verify):
        command.add_argument("source", type=Path)
    for command in (export, build):
        command.add_argument("output", type=Path)
    for command in (export, verify):
        command.add_argument("--kind", choices=KINDS, help="select a property format from the capture")
    build.add_argument("--review", action="store_true", help="print the property JSON decoded from the output")
    build.add_argument("--review-output", type=Path, help="write the review as UTF-8 JSON")
    args = parser.parse_args()

    try:
        if args.command != "verify":
            require(args.source.resolve() != args.output.resolve(), "output must not overwrite an input")
        if args.command == "build":
            if args.review_output is not None:
                require(args.review_output.resolve() not in (args.source.resolve(), args.output.resolve()),
                        "review output must differ from input and clipboard output")
            doc = json.loads(args.source.read_bytes())
            payload = encode(doc)
            result = decode(doc["kind"], payload)
            require(result == doc, "readable JSON did not survive the round trip")
            write_json(args.output, clipboard_document(doc["kind"], payload))
            if args.review_output is not None:
                write_json(args.review_output, result)
            if args.review:
                print(json.dumps(result, indent=2, ensure_ascii=False))
                return
        else:
            kind, payload = read_clipboard(args.source, args.kind)
            doc = decode(kind, payload)
            require(encode(doc) == payload, "clipboard payload did not survive the round trip")
            if args.command == "verify":
                print(f"PASS: {KINDS[kind][0]}, {len(doc['records'])} records, {len(payload)} bytes")
                return
            write_json(args.output, doc)
        print(args.output)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, struct.error) as exc:
        parser.exit(1, f"FAIL: {exc}\n")


if __name__ == "__main__":
    main()
