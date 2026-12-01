"""Extract Word source-directory paragraphs using python-docx into JSON.

Run this with the bundled document runtime or an environment that provides
python-docx. The JSON manifest contains document paragraphs and can then be
imported by the backend runtime without network access.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: extract_source_directory_manifest.py <input.docx> <output.json>")
    source, output = (Path(argument).resolve() for argument in sys.argv[1:])
    if not source.is_file():
        raise SystemExit(f"Input document does not exist: {source}")
    output.parent.mkdir(parents=True, exist_ok=True)
    document = Document(source)
    output.write_text(
        json.dumps(
            {"paragraphs": [paragraph.text for paragraph in document.paragraphs]},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Extracted {len(document.paragraphs)} paragraphs to {output}")


if __name__ == "__main__":
    main()
