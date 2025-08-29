#!/usr/bin/env python3
import os
import sys
import json
import ast
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from datasets import DatasetDict

# Ensure rlxf is importable
sys.path.append("/mnt/efs/geneyang/src/models")
from rlxf.tasks.rlvr.tasks.augcc import prepare  # type: ignore


def read_helper_library(lib_path: Path) -> Tuple[str, List[Dict[str, str]]]:
    """Read helper library source and extract function signatures + docstrings.

    Returns:
        (source_code, list_of_func_dicts[{function_signature, docstring}])
    """
    src = lib_path.read_text(encoding="utf-8")
    funcs: List[Dict[str, str]] = []

    # Parse AST to extract docstrings; reconstruct signatures from source lines
    tree = ast.parse(src)
    lines = src.splitlines()

    def get_signature_from_lineno(node: ast.FunctionDef) -> Optional[str]:
        # Reconstruct function signature line from source by reading from function's line
        # and accumulating until a line ending with ':'
        start = node.lineno - 1
        if start < 0 or start >= len(lines):
            return None
        sig_parts = []
        i = start
        while i < len(lines):
            line = lines[i].rstrip()
            sig_parts.append(line)
            if line.endswith(":"):
                break
            i += 1
        sig = " ".join(part.strip() for part in sig_parts)
        # Normalize multiple spaces
        sig = " ".join(sig.split())
        # Ensure it starts with def
        if not sig.strip().startswith("def "):
            return None
        return sig

    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            sig = get_signature_from_lineno(node)
            doc = ast.get_docstring(node) or ""
            if sig:
                funcs.append({"function_signature": sig, "docstring": doc})
        # Skip classes for signature/docstring listing; they'll be included via full implementation

    return src, funcs


def build_helper_hints(funcs: List[Dict[str, str]]) -> str:
    """Build the helper hints block appended to the user message."""
    parts = ["\n\n**Helper functions (already imported, call them directly):**\n"]
    for f in funcs:
        sig = f.get("function_signature", "").strip()
        doc = (f.get("docstring", "") or "").strip()
        parts.append("""
```python
{sig}
{doc}
```
""".strip().format(sig=sig, doc=doc))
    return "\n".join(parts)


def replace_helper_section(user_content: str, new_section: str) -> str:
    """Replace any existing helper sections in user content with the new section."""
    markers = ["**Helper functions (already imported", "**Helper Function Hints (NOT executable"]
    idx = -1
    for m in markers:
        pos = user_content.find(m)
        if pos != -1:
            idx = pos if idx == -1 else min(idx, pos)
    if idx == -1:
        return user_content + new_section
    else:
        return user_content[:idx].rstrip() + new_section


def main():
    out_dir = Path("/mnt/efs/geneyang/augcc_pipeline/datasets/augcc_multiturn_yes_helpers_fixed_gemini.hf")
    lib_path = Path("/mnt/efs/geneyang/augcc_pipeline/experiments/gemini_25_helpers_full_dataset/helper_library_final.py")

    if not lib_path.exists():
        print(f"ERROR: Helper library not found: {lib_path}")
        sys.exit(1)

    # Do not override dataset path with backup; let prepare use local clean/S3
    os.environ.pop("AUGCC_DATASET_PATH", None)
    os.environ.pop("AUGCC_DATASET_HF_DIR", None)
    os.environ["AUGCC_PREPARE_TRANSFORM"] = "true"

    print("Loading base dataset via prepare('augcc_multiturn_yes_helpers') ...")
    ds: DatasetDict = prepare("augcc_multiturn_yes_helpers")

    print("Parsing fixed helper library ...")
    lib_src, funcs = read_helper_library(lib_path)
    print(f"  Found {len(funcs)} function signatures for hints")

    # Build helper hints text
    hints_block = build_helper_hints(funcs)

    # Build function_implementations list: per-function signatures/docstrings (no implementation)
    # plus one entry containing the full implementation code
    per_func = [
        {
            "function_signature": f.get("function_signature", ""),
            "docstring": f.get("docstring", ""),
        }
        for f in funcs
    ]
    full_impl_entry = {"implementation": lib_src}

    def transform_example(ex: Dict[str, Any]) -> Dict[str, Any]:
        # Update answer
        try:
            ans = json.loads(ex["answer"]) if isinstance(ex.get("answer"), str) else (ex.get("answer") or {})
        except json.JSONDecodeError:
            ans = {}
        ans["function_implementations"] = per_func + [full_impl_entry]
        ex["answer"] = json.dumps(ans)

        # Update messages: replace helper section in user content
        if isinstance(ex.get("messages"), list) and len(ex["messages"]) > 1:
            user_content = ex["messages"][1].get("content", "")
            ex["messages"][1]["content"] = replace_helper_section(user_content, hints_block)
        return ex

    print("Applying fixed helpers across all splits ...")
    for split in list(ds.keys()):
        ds[split] = ds[split].map(transform_example, num_proc=1)

    # Quick verification
    print("Verifying helpers in a few samples ...")
    checked = 0
    seen = 0
    for split in ["train", "validation", "test"]:
        if split in ds:
            for i in range(min(30, len(ds[split]))):
                ex = ds[split][i]
                if "**Helper functions" in ex["messages"][1]["content"]:
                    seen += 1
                checked += 1
                if checked >= 20:
                    break
    print(f"Checked {checked}; helper section present in {seen}")

    print(f"Saving rebuilt dataset to {out_dir} ...")
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    ds.save_to_disk(str(out_dir))
    print("Done.")


if __name__ == "__main__":
    main()




