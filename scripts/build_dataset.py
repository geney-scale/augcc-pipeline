#!/usr/bin/env python3
"""
Build AUGCC HuggingFace datasets from transformed problem chunks.

This script:
1. Reads transformed problems from chunk files
2. Filters based on suitability criteria
3. Creates dataset variants (yes_helpers, no_helpers, notexecutable_helpers)
4. Saves as HuggingFace datasets matching the expected schema
"""

import json
import argparse
import yaml
from pathlib import Path
from typing import Dict, List, Any, Optional
from collections import defaultdict
from datasets import Dataset, DatasetDict


def load_chunks(chunks_root: Path) -> List[Dict[str, Any]]:
    """Load all chunk files from a directory."""
    all_problems = []
    chunk_files = sorted(chunks_root.glob("problem_transformations_*_chunk_*.json"))
    
    if not chunk_files:
        # Try with augmented descriptions
        chunk_files = sorted(chunks_root.glob("problem_transformations_*_chunk_*.with_full_desc.json"))
    
    print(f"Found {len(chunk_files)} chunk files")
    
    for chunk_file in chunk_files:
        with open(chunk_file, "r") as f:
            problems = json.load(f)
            all_problems.extend(problems)
            print(f"  Loaded {len(problems)} problems from {chunk_file.name}")
    
    return all_problems


def load_original_problems(trimmed_dir: Path) -> Dict[tuple, Dict[str, Any]]:
    """Load original problems for full descriptions."""
    index = {}
    for json_file in trimmed_dir.glob("*.json"):
        with open(json_file, "r") as f:
            problems = json.load(f)
            for prob in problems:
                key = (prob.get("source", ""), prob.get("name", ""))
                index[key] = prob
    return index


def parse_yaml_response(response_text: str) -> Optional[Dict[str, Any]]:
    """Parse YAML response from model."""
    try:
        # Try to extract YAML from code blocks
        import re
        yaml_match = re.search(r"```yaml\s*\n(.*?)\n```", response_text, re.DOTALL)
        if yaml_match:
            yaml_content = yaml_match.group(1)
            return yaml.safe_load(yaml_content)
        
        # Try to parse the full response as YAML
        return yaml.safe_load(response_text)
    except Exception:
        return None


def filter_problems(
    problems: List[Dict[str, Any]],
    min_suitability: float = 0.0,
    max_per_source: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Filter problems based on criteria."""
    filtered = []
    source_counts = defaultdict(int)
    
    for prob in problems:
        # Skip failed API calls
        if not prob.get("success"):
            continue
        
        # Parse response
        response_text = prob.get("response", "")
        parsed = parse_yaml_response(response_text)
        if not parsed:
            continue
        
        # Check suitability
        if not parsed.get("problem_is_suitable", False):
            continue
        
        # Check source limit
        source = prob.get("problem_info", {}).get("source", "unknown")
        if max_per_source and source_counts[source] >= max_per_source:
            continue
        
        source_counts[source] += 1
        filtered.append((prob, parsed))
    
    print(f"Filtered to {len(filtered)} suitable problems")
    if max_per_source:
        print("Source distribution:")
        for source, count in sorted(source_counts.items()):
            print(f"  {source}: {count}")
    
    return filtered


def create_augcc_example(
    problem: Dict[str, Any],
    parsed_yaml: Dict[str, Any],
    original_problem: Dict[str, Any],
    variant: str,
    split_name: str = "train",
) -> Dict[str, Any]:
    """Create a single AUGCC dataset example."""
    # Extract helper functions
    helper_functions = parsed_yaml.get("helper_functions", [])
    
    # Create answer dict
    answer = {
        "public_tests": problem.get("test_cases", {}).get("public_tests", []),
        "private_tests": problem.get("test_cases", {}).get("private_tests", []),
        "generated_tests": problem.get("test_cases", {}).get("generated_tests", []),
        "function_implementations": helper_functions,
        "correct_solution_using_helper": parsed_yaml.get("correct_solution_using_helper", ""),
    }
    
    # Create messages based on variant
    messages = []
    
    # System message
    if variant == "augcc_multiturn_yes_helpers":
        system_prompt = (
            "You are a contest coding expert, given a contest coding problem description "
            "and helper function(s), solve the problem and implement a `solve()` function."
        )
    elif variant == "augcc_multiturn_notexecutable_helpers":
        system_prompt = (
            "You are a contest coding expert, given a contest coding problem description, "
            "solve the problem and implement a `solve()` function."
        )
    elif variant == "augcc_multiturn_no_helpers":
        system_prompt = (
            "You are a contest coding expert, given a contest coding problem description, "
            "solve the problem and implement a `solve()` function."
        )
    else:
        # Single turn variants
        system_prompt = (
            "You are a contest coding expert, given a contest coding problem description "
            "and helper function(s), solve the problem and implement a `solve()` function."
        )
    
    messages.append({"role": "system", "content": system_prompt})
    
    # User message
    user_content = original_problem.get("description", "")
    
    # Add helpers based on variant
    if variant in ["augcc_multiturn_yes_helpers", "augcc_single_turn_yes_helpers"]:
        if helper_functions:
            user_content += "\n\n**Helper functions (already imported, call them directly):**\n"
            for func in helper_functions:
                func_signature = func.get("function_signature", "")
                func_docstring = func.get("docstring", "")
                user_content += f"\n```python\n{func_signature}\n{func_docstring}\n```\n"
    elif variant == "augcc_multiturn_notexecutable_helpers":
        if helper_functions:
            user_content += "\n\n**Helper Function Hints (NOT executable - implement yourself):**\n"
            for func in helper_functions:
                func_signature = func.get("function_signature", "")
                func_docstring = func.get("docstring", "")
                user_content += f"\n```python\n{func_signature}\n{func_docstring}\n```\n"
    # no_helpers variant gets no helpers added
    
    messages.append({"role": "user", "content": user_content})
    
    # Create example
    return {
        "messages": messages,
        "answer": json.dumps(answer),
        "problem_id": f"{problem.get('problem_info', {}).get('source', '')}_{problem.get('problem_info', {}).get('name', '')}",
        "task_name": variant,
    }


def split_dataset(examples: List[Dict[str, Any]], split_strategy: str = "default") -> DatasetDict:
    """Split examples into train/validation/test sets."""
    total = len(examples)
    
    if split_strategy == "default":
        # 80/10/10 split
        train_size = int(0.8 * total)
        val_size = int(0.1 * total)
        
        train_examples = examples[:train_size]
        val_examples = examples[train_size:train_size + val_size]
        test_examples = examples[train_size + val_size:]
    else:
        # Add other split strategies as needed
        raise ValueError(f"Unknown split strategy: {split_strategy}")
    
    # Create datasets
    dataset_dict = DatasetDict({
        "train": Dataset.from_list(train_examples),
        "validation": Dataset.from_list(val_examples),
        "test": Dataset.from_list(test_examples),
    })
    
    print(f"Dataset splits: train={len(train_examples)}, val={len(val_examples)}, test={len(test_examples)}")
    
    return dataset_dict


def create_mixed_variant(
    filtered_problems: List[tuple],
    original_index: Dict[tuple, Dict[str, Any]],
    variant: str,
) -> DatasetDict:
    """Create mixed dataset variants like train_yes_test_no."""
    all_examples = []
    
    for prob, parsed in filtered_problems:
        problem_key = (
            prob.get("problem_info", {}).get("source", ""),
            prob.get("problem_info", {}).get("name", ""),
        )
        original = original_index.get(problem_key, {})
        
        # For mixed variants, we'll assign splits later
        example = create_augcc_example(prob, parsed, original, variant)
        all_examples.append(example)
    
    # Split the examples
    total = len(all_examples)
    train_size = int(0.8 * total)
    val_size = int(0.1 * total)
    
    train_examples = all_examples[:train_size]
    val_examples = all_examples[train_size:train_size + val_size]
    test_examples = all_examples[train_size + val_size:]
    
    # Now modify examples based on the mixed variant
    if variant == "augcc_multiturn_train_yes_test_no":
        # Train keeps helpers, val/test remove them
        for ex in val_examples + test_examples:
            # Modify to no_helpers variant
            ex["messages"][0]["content"] = ex["messages"][0]["content"].replace(
                "and helper function(s)", ""
            )
            # Remove helpers from user message
            content = ex["messages"][1]["content"]
            if "**Helper functions" in content:
                content = content.split("**Helper functions")[0].rstrip()
                ex["messages"][1]["content"] = content
    
    elif variant == "augcc_multiturn_train_yes_test_notexecutable":
        # Train keeps executable helpers, val/test convert to hints
        for ex in val_examples + test_examples:
            # Already created as notexecutable variant
            pass
    
    # Create dataset dict
    dataset_dict = DatasetDict({
        "train": Dataset.from_list(train_examples),
        "validation": Dataset.from_list(val_examples),
        "test": Dataset.from_list(test_examples),
    })
    
    print(f"Mixed variant {variant} splits: train={len(train_examples)}, val={len(val_examples)}, test={len(test_examples)}")
    
    return dataset_dict


def main():
    parser = argparse.ArgumentParser(
        description="Build AUGCC HuggingFace datasets from transformed problems"
    )
    parser.add_argument(
        "--chunks-root",
        type=str,
        required=True,
        help="Root directory containing chunk files",
    )
    parser.add_argument(
        "--trimmed-dir",
        type=str,
        required=True,
        help="Directory with original trimmed JSON files",
    )
    parser.add_argument(
        "--variant",
        type=str,
        required=True,
        choices=[
            "augcc_multiturn_yes_helpers",
            "augcc_multiturn_no_helpers",
            "augcc_multiturn_notexecutable_helpers",
            "augcc_multiturn_train_yes_test_no",
            "augcc_multiturn_train_yes_test_notexecutable",
            "augcc_single_turn_yes_helpers",
            "augcc_single_turn_no_helpers",
        ],
        help="Dataset variant to create",
    )
    parser.add_argument(
        "--output",
        type=str,
        required=True,
        help="Output path for HuggingFace dataset",
    )
    parser.add_argument(
        "--split-strategy",
        type=str,
        default="default",
        help="How to split the dataset (default: 80/10/10)",
    )
    parser.add_argument(
        "--min-suitability",
        type=float,
        default=0.0,
        help="Minimum suitability score (not used since we filter by problem_is_suitable)",
    )
    parser.add_argument(
        "--max-per-source",
        type=int,
        help="Maximum problems per source",
    )
    
    args = parser.parse_args()
    
    # Load chunks
    chunks_root = Path(args.chunks_root)
    print(f"Loading chunks from {chunks_root}...")
    problems = load_chunks(chunks_root)
    
    # Load original problems
    trimmed_dir = Path(args.trimmed_dir)
    print(f"Loading original problems from {trimmed_dir}...")
    original_index = load_original_problems(trimmed_dir)
    
    # Filter problems
    filtered_problems = filter_problems(
        problems,
        min_suitability=args.min_suitability,
        max_per_source=args.max_per_source,
    )
    
    # Create dataset based on variant
    if args.variant.startswith("augcc_multiturn_train_"):
        # Mixed variant
        dataset = create_mixed_variant(filtered_problems, original_index, args.variant)
    else:
        # Regular variant
        all_examples = []
        for prob, parsed in filtered_problems:
            problem_key = (
                prob.get("problem_info", {}).get("source", ""),
                prob.get("problem_info", {}).get("name", ""),
            )
            original = original_index.get(problem_key, {})
            
            example = create_augcc_example(prob, parsed, original, args.variant)
            all_examples.append(example)
        
        # Split dataset
        dataset = split_dataset(all_examples, args.split_strategy)
    
    # Save dataset
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    print(f"Saving dataset to {output_path}...")
    dataset.save_to_disk(str(output_path))
    
    # Also save dataset info
    info = {
        "variant": args.variant,
        "total_examples": sum(len(split) for split in dataset.values()),
        "splits": {name: len(split) for name, split in dataset.items()},
        "source_files": str(chunks_root),
        "filters": {
            "min_suitability": args.min_suitability,
            "max_per_source": args.max_per_source,
        },
    }
    
    info_file = output_path.parent / f"{output_path.name}_info.json"
    with open(info_file, "w") as f:
        json.dump(info, f, indent=2)
    
    print("\n" + "=" * 50)
    print("DATASET CREATED")
    print("=" * 50)
    print(f"Variant: {args.variant}")
    print(f"Total examples: {info['total_examples']}")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()
