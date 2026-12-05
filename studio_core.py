"""
Core engine for MarkItDown Studio (no window code).
Used by the desktop app and by the command line (markitdown_cli.py).
"""
import html
import importlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

HOME = Path.home()
FOLDER = Path(r"C:\Users\User\Desktop\markitdown")

REQUIRED = {                 # import name -> pinned pip requirement
    "markitdown": "markitdown[all]==0.1.7",
    "pdfplumber": "pdfplumber==0.11.10",
    "pymupdf": "pymupdf==2.2",
}

RULED = {"vertical_strategy": "lines", "horizontal_strategy": "lines"}
MERGE_GAP = 12
EDGE_FRACTION = 0.07
PAGE_NUMBER = re.compile(r"^\s*\d{1,4}\s*$")
MIN_IMAGE_SIDE = 20
SHRINK_PASSES = [(150, 110, 60), (110, 90, 50), (90, 80, 45), (70, 60, 35)]

# Scanning
SCAN_MAX_DEPTH = 6
SCAN_LIMIT = 5000
SCAN_SKIP_DIRS = {"AppData", "node_modules", "Library", "venv", ".venv",
                  "__pycache__", "$RECYCLE.BIN", "System Volume Information"}
DOCUMENT_TYPES = [("Documents", "*.pdf *.docx *.pptx *.xlsx *.xls *.csv *.html *.htm *.json *.xml"),
                  ("PDF files", "*.pdf"),
                  ("All files", "*.*")]


# =====================================================================
# Libraries
# =====================================================================

def missing_packages():
    importlib.invalidate_caches()
    return [pkg for mod, pkg in REQUIRED.items()
            if importlib.util.find_spec(mod) is None]


def python_exe():
    """python.exe (not pythonw.exe) so pip can run quietly in the background."""
    exe = sys.executable
    if exe.lower().endswith("pythonw.exe"):
        candidate = os.path.join(os.path.dirname(exe), "python.exe")
        if os.path.exists(candidate):
            return candidate
    return exe


def install_packages(packages):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    result = subprocess.run(
        [python_exe(), "-m", "pip", "install", *packages],
        capture_output=True, text=True, creationflags=flags)
    return result.returncode == 0, (result.stdout + result.stderr)[-1500:]


# =====================================================================
# Finding files
# =====================================================================

def find_in_folder(name):
    """Look for a file by name (with or without extension) in FOLDER."""
    if not name or not FOLDER.is_dir():
        return None
    wanted = name.lower()
    files = [p for p in FOLDER.iterdir() if p.is_file()]
    for p in files:
        if p.name.lower() == wanted:
            return p
    for p in files:
        if p.stem.lower() == wanted and p.suffix.lower() != ".md":
            return p
    return None


def resolve_source(text):
    """Accept a full path from anywhere, or a name inside the markitdown folder."""
    text = (text or "").strip().strip('"').strip("'")
    if not text:
        return None
    path = Path(text)
    if path.is_file():
        return path
    return find_in_folder(text)


def scan_documents(roots, limit=SCAN_LIMIT, max_depth=SCAN_MAX_DEPTH):
    """Return PDF paths found under the given folders (skips hidden and system folders)."""
    found = []
    seen = set()
    for root in roots:
        root = Path(root)
        if not root.is_dir():
            continue
        base_depth = len(root.parts)
        for dirpath, dirnames, filenames in os.walk(root):
            current = Path(dirpath)
            dirnames[:] = [d for d in dirnames
                           if not d.startswith(".") and d not in SCAN_SKIP_DIRS]
            if len(current.parts) - base_depth >= max_depth:
                dirnames[:] = []
            for name in filenames:
                if name.lower().endswith(".pdf"):
                    path = current / name
                    if path not in seen:
                        seen.add(path)
                        found.append(path)
                        if len(found) >= limit:
                            return sorted(found, key=lambda p: p.name.lower())
    return sorted(found, key=lambda p: p.name.lower())


def scan_roots():
    roots = [HOME]
    if FOLDER.is_dir() and HOME not in FOLDER.parents and FOLDER != HOME:
        roots.append(FOLDER)
    return roots


# =====================================================================
# Markdown helpers (Obsidian-friendly)
# =====================================================================

def escape_text(text):
    """Escape HTML so text from the PDF shows as plain text, never as markup."""
    return html.escape(text, quote=False)


def safe_quote(text):
    """Escape text placed inside double quotes in the YAML header."""
    return escape_text(text).replace('"', '\\"')


def unique_path(path):
    """Never overwrite: return path, or 'name (2)', 'name (3)'... if it exists."""
    path = Path(path)
    if not path.exists():
        return path
    index = 2
    while True:
        candidate = path.with_name(f"{path.stem} ({index}){path.suffix}")
        if not candidate.exists():
            return candidate
        index += 1


def _clean(value):
    lines = [escape_text(re.sub(r"[ \t]+", " ", l).strip())
             for l in (value or "").splitlines()]
    text = "<br>".join(l for l in lines if l)
    return text.replace("|", "\\|")


def _drop_empty_columns(rows):
    if not rows:
        return rows
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    keep = [c for c in range(width) if any(r[c] for r in rows)]
    return [[r[c] for c in keep] for r in rows]


def _is_prose_box(rows):
    cells = [c or "" for r in rows for c in r]
    return len(rows) <= 2 and max((len(c) for c in cells), default=0) > 150


def markdown_table(rows):
    if _is_prose_box(rows):
        return "\n".join(_clean(c).replace("<br>", " ")
                         for r in rows for c in r if c and c.strip())
    rows = _drop_empty_columns([[_clean(c) for c in r] for r in rows])
    rows = [r for r in rows if any(r)]
    if not rows:
        return ""
    width = len(rows[0])
    lines = ["| " + " | ".join(rows[0]) + " |",
             "| " + " | ".join(["---"] * width) + " |"]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def group_tables(tables):
    tables = sorted(tables, key=lambda t: t.bbox[1])
    groups = []
    for table in tables:
        if groups and table.bbox[1] - groups[-1][-1].bbox[3] <= MERGE_GAP:
            groups[-1].append(table)
        else:
            groups.append([table])
    return groups


# =====================================================================
# PDF -> Markdown + images
# =====================================================================

def convert_pdf(src, out_dir, stem, progress=None):
    """Write <out_dir>/<stem>.md and <out_dir>/images/img_NNN.png."""
    import pdfplumber
    import pymupdf

    images_dir = Path(out_dir) / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open(str(src))
    embedded = set()      # xrefs already placed in the text
    counter = 0
    parts = []

    with pdfplumber.open(str(src)) as pdf:
        total = len(pdf.pages)
        for index, (ppage, mpage) in enumerate(zip(pdf.pages, doc), start=1):
            blocks = []

            tables = ppage.find_tables(table_settings=RULED)
            boxes = [t.bbox for t in tables]
            for group in group_tables(tables):
                rows = []
                for table in group:
                    rows.extend(table.extract())
                md = markdown_table(rows)
                if md:
                    blocks.append((group[0].bbox[1], md))

            height = float(ppage.height)
            for line in ppage.extract_text_lines():
                centre_y = (line["top"] + line["bottom"]) / 2
                if any(b[1] - 2 <= centre_y <= b[3] + 2 and
                       b[0] - 2 <= line["x0"] <= b[2] + 2 for b in boxes):
                    continue
                text = line["text"].strip()
                in_margin = (line["top"] < height * EDGE_FRACTION or
                             line["bottom"] > height * (1 - EDGE_FRACTION))
                if in_margin and PAGE_NUMBER.match(text):
                    continue
                if text:
                    blocks.append((line["top"], escape_text(text)))

            infos = sorted(mpage.get_image_info(xrefs=True),
                           key=lambda i: (round(i["bbox"][1]), i["bbox"][0]))
            for info in infos:
                xref = info.get("xref")
                if not xref or info["width"] < MIN_IMAGE_SIDE or info["height"] < MIN_IMAGE_SIDE:
                    continue
                if xref in embedded:
                    continue
                embedded.add(xref)
                blocks.append((info["bbox"][1], f"@@IMG{xref}@@"))

            blocks.sort(key=lambda b: b[0])
            parts.append("\n".join(text for _, text in blocks))

            if progress:
                progress(int(index * 100 / total))

    # Number images in the order they really appear in the text.
    body = "\n\n".join(p for p in parts if p.strip())
    order = []
    for xref in re.findall(r"@@IMG(\d+)@@", body):
        if int(xref) not in order:
            order.append(int(xref))
    for xref in order:
        try:
            pix = pymupdf.Pixmap(doc, xref)
            if pix.n - pix.alpha >= 4:          # CMYK -> RGB
                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
        except Exception:
            body = body.replace(f"@@IMG{xref}@@", "")
            continue
        counter += 1
        name = f"img_{counter:03d}.png"
        pix.save(str(images_dir / name))
        body = body.replace(f"@@IMG{xref}@@", f"![[images/{name}]]")
    doc.close()

    front = (
        "---\n"
        f'title: "{safe_quote(stem)}"\n'
        f'source: "{safe_quote(Path(src).name)}"\n'
        f"pages: {len(parts)}\n"
        f"images: {counter}\n"
        "tags: [converted, markitdown]\n"
        "---\n\n"
    )
    md_path = Path(out_dir) / f"{stem}.md"
    md_path.write_text(front + body + "\n", encoding="utf-8")
    return md_path, counter


# =====================================================================
# Compression
# =====================================================================

def size_bytes(path):
    return Path(path).stat().st_size


def size_text(path):
    size = size_bytes(path)
    if size < 1_000_000:
        return f"{size / 1000:.0f} KB"
    return f"{size / 1_000_000:.1f} MB"


def compress_pdf(src, dst, mode, target_mb, progress=None):
    """mode 'lossless' repacks only; mode 'target' shrinks images pass by pass
    until the file is under target_mb. Returns True if the target was reached."""
    import pymupdf

    tmp_dir = Path(tempfile.mkdtemp(prefix="mdstudio_"))
    current = Path(src)
    steps = 1 if mode == "lossless" else 1 + len(SHRINK_PASSES)
    target_bytes = target_mb * 1_000_000
    try:
        for step in range(steps):
            if step > 0 and size_bytes(current) <= target_bytes:
                break
            doc = pymupdf.open(str(current))
            if step > 0:
                dpi_thr, dpi_tgt, quality = SHRINK_PASSES[step - 1]
                doc.rewrite_images(dpi_threshold=dpi_thr, dpi_target=dpi_tgt,
                                   quality=quality, lossless=False, bitonal=False)
            out = tmp_dir / f"pass{step}.pdf"
            doc.save(str(out), garbage=4, deflate=True, use_objstms=True)
            doc.close()
            current = out
            if progress:
                progress(int((step + 1) * 100 / steps))
        shutil.copyfile(current, dst)
        return size_bytes(dst) <= target_bytes
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# =====================================================================
# Other file types
# =====================================================================

def convert_other(src, out_dir, stem, progress=None):
    from markitdown import MarkItDown

    if progress:
        progress(10)
    text = MarkItDown().convert(str(src)).markdown
    md_path = unique_path(Path(out_dir) / f"{stem}.md")
    md_path.write_text(text, encoding="utf-8")
    if progress:
        progress(100)
    return md_path, 0


