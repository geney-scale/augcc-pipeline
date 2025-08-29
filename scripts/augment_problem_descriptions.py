#!/usr/bin/env python3
"""
augment_problem_descriptions.py

Post-process o3 transformation chunk files so that
`modified_problem_description` is replaced by:
  1. the *full* original problem description
  2. an explicit I/O specification telling students to implement `solve()`
  3. an auto-generated Helper-Function section listing the provided helper
     function signature(s).

The script is **purely local** – no additional API calls.

Usage
-----
python augment_problem_descriptions.py \
        --trimmed-dir /tmp/dm-code_contests_trimmed \
        --chunks-root /tmp/problem_transformations

Options
-------
--trimmed-dir : directory containing the trimmed JSON dataset.
--chunks-root : root directory where chunk files live.  All files matching
                `**/problem_transformations_chunk_*.json` underneath this
                root will be processed.
--io-file     : optional path to a text file whose contents will be appended
                verbatim as the I/O spec paragraph.  If omitted, a default
                spec paragraph is used.

Output
------
For each chunk file  Xxx.json → Xxx.with_full_desc.json  is written next to it.
Original files are untouched.
"""

from __future__ import annotations
import json
import re
import argparse
from pathlib import Path
from typing import Dict, Any, List
import yaml
import glob

DEFAULT_IO_SPEC = (
    "\n\nImplementation requirements\n"
    "---------------------------\n"
    "Write a function `solve()` that:\n"
    "  • reads the input described above from **stdin** (no additional prompts),\n"
    "  • writes the required answer to **stdout**, each test case on its own line.\n"
    "You may use the provided helper function(s).\n"
)


def load_trimmed(trimmed_dir: Path) -> Dict[tuple, Dict[str, Any]]:
    """Index original problems by (source, name)."""
    idx: Dict[tuple, Dict[str, Any]] = {}
    for fp in trimmed_dir.glob("*.json"):
        try:
            for prob in json.loads(fp.read_text()):
                idx[(prob["source"], prob["name"])] = prob
        except (json.JSONDecodeError, KeyError):
            continue
    return idx


def helper_spec_from_yaml(yaml_text: str) -> str:
    """Extract helper function signatures and return formatted text block."""
    try:
        parsed = yaml.safe_load(yaml_text)
        if not isinstance(parsed, dict):
            return ""
        helpers = parsed.get("helper_functions", [])
        if not helpers:
            return ""
        lines: List[str] = ["\nHelper function(s) available\n---------------------------"]
        for h in helpers:
            sig = h.get("function_signature", "<signature missing>")
            brief = h.get("docstring", "").strip().split("\n")[0]
            lines.append(f"• `{sig}`  –  {brief}")
        return "\n".join(lines) + "\n"
    except yaml.YAMLError:
        return ""


def replace_description(yaml_text: str, new_desc: str) -> str:
    """Replace the block after modified_problem_description: | with new_desc."""
    pattern = re.compile(
        r"(modified_problem_description:\s*\|\s*\n)([ \t]*)(?:.*?)(\n[^ \t]|$)", re.DOTALL
    )
    indent = "  "  # two spaces
    indented_desc = indent + new_desc.rstrip().replace("\n", "\n" + indent) + "\n"

    def _repl(m: re.Match) -> str:  # type: ignore[type-arg]
        return m.group(1) + indented_desc + m.group(3)

    return pattern.sub(_repl, yaml_text)


def process_chunk(chunk_path: Path, idx: Dict[tuple, Dict[str, Any]], io_spec: str) -> Path | None:
    try:
        records = json.loads(chunk_path.read_text())
    except json.JSONDecodeError:
        print(f"  ! Skipping {chunk_path.name} (invalid JSON)")
        return None

    changed = False

    for rec in records:
        if not rec.get("success"):
            continue

        key = (rec["problem_info"].get("source"), rec["problem_info"].get("name"))
        orig = idx.get(key)
        if not orig:
            continue  # cannot find original statement

        # Compose new full description text
        new_desc = orig["description"].rstrip() + io_spec + helper_spec_from_yaml(rec["response"])

        # --- extract YAML text (strip fences if present) ---
        yaml_text = rec["response"].strip()
        if yaml_text.startswith("```"):
            # remove leading ```yaml and trailing ```
            yaml_text = re.sub(r"^```yaml\s*\n", "", yaml_text)
            yaml_text = re.sub(r"```\s*$", "", yaml_text)

        try:
            yaml_obj: Dict[str, Any] = yaml.safe_load(yaml_text)  # type: ignore[assignment]
            if not isinstance(yaml_obj, dict):
                continue
        except yaml.YAMLError:
            continue

        # Remove existing description keys if present
        yaml_obj.pop("modified_problem_description", None)
        yaml_obj["problem_description"] = new_desc

        # Dump back to YAML (without sorting keys to preserve order as much as possible)
        new_yaml_text = yaml.safe_dump(yaml_obj, sort_keys=False)
        # re-wrap in ```yaml fences to match original style
        rec["response"] = f"```yaml\n{new_yaml_text}```"
        changed = True

    if not changed:
        return None

    out_path = chunk_path.with_suffix(".with_full_desc.json")
    out_path.write_text(json.dumps(records, indent=2, ensure_ascii=False))
    return out_path


def main():
    ap = argparse.ArgumentParser(
        description="Augment o3 chunk files with full descriptions and IO specs"
    )
    ap.add_argument("--trimmed-dir", required=True, type=Path)
    ap.add_argument("--chunks-root", required=True, type=Path)
    ap.add_argument("--io-file", type=Path, help="Optional text file containing IO spec paragraph")
    args = ap.parse_args()

    io_spec = args.io_file.read_text() if args.io_file else DEFAULT_IO_SPEC

    print("Indexing original problems …")
    index = load_trimmed(args.trimmed_dir)
    print(f"  {len(index):,} problems indexed")

    chunk_paths = [
        Path(p)
        for p in glob.glob(
            str(args.chunks_root / "**/problem_transformations_chunk_*.json"), recursive=True
        )
    ]
    if not chunk_paths:
        print("No chunk files found – nothing to do")
        return

    written = []
    for cp in chunk_paths:
        print(f"Processing {cp.relative_to(args.chunks_root.parent)}")
        out = process_chunk(cp, index, io_spec)
        if out:
            written.append(out)
            print(f"  → wrote {out.name}")
        else:
            print("  (no changes)")

    print("\nDone.")
    if written:
        print("Created/updated files:")
        for w in written:
            print("  ", w)
    else:
        print("Nothing changed – all descriptions already replaced?")


if __name__ == "__main__":
    main()
