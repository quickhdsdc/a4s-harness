"""Extract local PCD evidence with rendered pages, OCR and DOCX table structure.

Original files are read only. Output belongs under work/records or work/temp;
OCR is evidence for review and is never auto-promoted into a process recipe.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pypdfium2 as pdf


def extract(source, output):
    output.mkdir(parents=True, exist_ok=True)
    documents, jobs = [], []
    engine = shutil.which("tesseract")
    if not engine:
        raise RuntimeError("Tesseract with chi_sim and eng data is required for scanned PCD pages")
    for path in sorted(source.glob("PCD-*.pdf")):
        folder = output / path.stem
        folder.mkdir(exist_ok=True)
        pages = []
        with pdf.PdfDocument(path) as doc:
            for i in range(len(doc)):
                page = doc[i]
                textpage = page.get_textpage()
                text = textpage.get_text_range()
                textpage.close()
                image = folder / f"page-{i + 1:02}.png"
                page.render(scale=2.5).to_pil().save(image)
                row = {
                    "page": i + 1,
                    "image": str(image),
                    "text_layer": text,
                    "method": "text_layer" if len(text.strip()) > 100 else "ocr",
                }
                pages.append(row)
                if row["method"] == "ocr":
                    jobs.append((row, image, folder / f"page-{i + 1:02}"))
                else:
                    row["text"] = text
                page.close()
        documents.append(
            {
                "file": path.name,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "pages": pages,
            }
        )

    def ocr(job):
        row, image, base = job
        result = subprocess.run(
            [engine, str(image), str(base), "-l", "chi_sim+eng", "--psm", "3"],
            capture_output=True,
            timeout=150,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode:
            raise RuntimeError(
                f"OCR failed on {image.name}: {result.stderr.decode(errors='replace')[:200]}"
            )
        row["text"] = base.with_suffix(".txt").read_text(encoding="utf-8")
        print(f"OCR {image.parent.name} p.{row['page']}", flush=True)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(ocr, jobs))
    for doc in documents:
        (output / (Path(doc["file"]).stem + ".txt")).write_text(
            "\n\n".join(
                f"--- Page {r['page']} ({r['method']}) ---\n{r['text']}" for r in doc["pages"]
            ),
            encoding="utf-8",
        )
    for path in source.glob("*.docx"):
        if path.name.startswith("~$"):
            continue
        with ZipFile(path) as archive:
            root = ET.fromstring(archive.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        content = []
        for element in root.find("w:body", ns):
            if element.tag.endswith("}p"):
                content.append(
                    {"paragraph": "".join(n.text or "" for n in element.findall(".//w:t", ns))}
                )
            elif element.tag.endswith("}tbl"):
                rows = []
                for row in element.findall("w:tr", ns):
                    rows.append(
                        [
                            "\n".join(
                                "".join(n.text or "" for n in p.findall(".//w:t", ns))
                                for p in cell.findall("w:p", ns)
                            )
                            for cell in row.findall("w:tc", ns)
                        ]
                    )
                content.append({"table": rows})
        doc = {
            "file": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "content": content,
        }
        (output / (path.stem + ".json")).write_text(
            json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    (output / "pcd-evidence.json").write_text(
        json.dumps(documents, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "documents": len(documents),
                "pages": sum(len(d["pages"]) for d in documents),
                "ocr_pages": len(jobs),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument(
        "--output", type=Path, default=Path("work/records/drilling-pcd-review-20261103")
    )
    args = parser.parse_args()
    extract(args.source, args.output)
