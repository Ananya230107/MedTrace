from datetime import datetime, timezone


def _pdf_string(value: str) -> str:
    safe = value.encode("ascii", "replace").decode("ascii")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_investigation_brief(lines: list[str]) -> bytes:
    content_lines = lines[:48]
    operations = ["BT", "/F1 10 Tf", "50 790 Td", "14 TL"]
    for line in content_lines:
        operations.append(f"({_pdf_string(line[:110])}) Tj")
        operations.append("T*")
    operations.append("ET")
    stream = "\n".join(operations).encode("ascii")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n"
        + stream
        + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii"))
        output.extend(obj)
        output.extend(b"\nendobj\n")

    xref_offset = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(output)


def brief_filename(batch_id: str) -> str:
    safe_batch_id = "".join(
        character for character in batch_id if character.isalnum() or character in "-_"
    )
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"medtrace-investigation-{safe_batch_id}-{timestamp}.pdf"
