"""A very small text-only PDF writer (A4 landscape, built-in Courier), used for invoices and packing slips.

No third-party dependency. The built-in fonts cover Latin-1 only, so amounts are printed as "Rs." and any other
unsupported character becomes "?". Swap this for a typesetting library if branded layouts are needed.
"""
from __future__ import annotations

PAGE_W, PAGE_H = 842, 595
MARGIN, SIZE, LEADING = 36, 8, 11
COLUMNS = int((PAGE_W - 2 * MARGIN) / (SIZE * 0.6))  # Courier glyphs are 0.6 em wide
ROWS = int((PAGE_H - 2 * MARGIN) / LEADING)


def wrap(text: str, width: int = COLUMNS) -> list[str]:
    words, lines, current = str(text).split(), [], ""
    for word in words:
        while len(word) > width:
            if current:
                lines.append(current)
                current = ""
            lines.append(word[:width])
            word = word[width:]
        candidate = f"{current} {word}".strip()
        if len(candidate) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or [""]


def _escape(line: str) -> bytes:
    clean = "".join(c if c.isprintable() else " " for c in line.replace("₹", "Rs.").replace("—", "-").replace("·", "-"))
    return clean.encode("latin-1", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def render_pdf(lines: list[str]) -> bytes:
    pages = [lines[i : i + ROWS] for i in range(0, len(lines), ROWS)] or [[""]]
    objects: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>"]
    kids = []
    for page in pages:
        body = b"BT /F1 %d Tf %d TL %d %d Td\n" % (SIZE, LEADING, MARGIN, PAGE_H - MARGIN - SIZE)
        body += b"".join(b"(" + _escape(line[:COLUMNS]) + b") Tj T*\n" for line in page) + b"ET"
        page_no = len(objects) + 1
        kids.append(page_no)
        objects.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (PAGE_W, PAGE_H, page_no + 1))
        objects.append(b"<< /Length %d >>\nstream\n" % len(body) + body + b"\nendstream")
    objects[1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(kids), b" ".join(b"%d 0 R" % k for k in kids))

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + obj + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)
