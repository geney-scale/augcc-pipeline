#!/usr/bin/env python3
import os
import sys
from pathlib import Path
from datasets import DatasetDict

# Ensure rlxf is importable if not in PYTHONPATH
sys.path.append("/mnt/efs/geneyang/src/models")

from rlxf.tasks.rlvr.tasks.augcc import prepare  # type: ignore


def main():
    # Force using S3 mapping in prepare, not the backup; do not override with AUGCC_DATASET_PATH
    os.environ.pop("AUGCC_DATASET_PATH", None)
    os.environ.pop("AUGCC_DATASET_HF_DIR", None)
    os.environ["AUGCC_PREPARE_TRANSFORM"] = "true"  # ensure proper helper injection

    print("Loading full augcc_multiturn_yes_helpers via prepare() ...")
    ds: DatasetDict = prepare("augcc_multiturn_yes_helpers")

    out_dir = Path("/mnt/efs/geneyang/augcc_pipeline/datasets/augcc_multiturn_yes_helpers_full.hf")
    out_dir.parent.mkdir(parents=True, exist_ok=True)

    # Quick sanity check: verify helpers exist in a few samples
    print("Verifying helper inclusion in user messages...")
    samples_checked = 0
    helpers_seen = 0
    for split in ["train", "validation", "test"]:
        if split in ds:
            for i in range(min(50, len(ds[split]))):
                ex = ds[split][i]
                if ex and isinstance(ex, dict) and "messages" in ex and len(ex["messages"]) > 1:
                    user_msg = ex["messages"][1]["content"]
                    samples_checked += 1
                    if "**Helper functions" in user_msg:
                        helpers_seen += 1
                if samples_checked >= 20:
                    break
    print(f"Checked {samples_checked} examples; helpers present in {helpers_seen}")

    print(f"Saving dataset to {out_dir} ...")
    ds.save_to_disk(str(out_dir))
    print("Done. You can upload this directory to S3.")


if __name__ == "__main__":
    main()




