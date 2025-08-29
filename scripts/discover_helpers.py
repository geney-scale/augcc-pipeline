#!/usr/bin/env python3
"""
Discover general helper functions for competitive programming by analyzing a sample of problems.

This script:
1. Samples problems from the dataset
2. Asks a strong model to propose general-purpose helper functions
3. Consolidates and ranks the proposals
4. Outputs a helper library
"""

import json
import yaml
import argparse
import random
from pathlib import Path
from typing import Dict, List, Any, Optional
from collections import defaultdict, Counter
from datetime import datetime

from providers import get_provider


def load_problems_sample(
    input_dir: Path,
    sample_size: int = 500,
    stratify_by: Optional[str] = "source",
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """Load a sample of problems from the dataset."""
    random.seed(seed)
    
    all_problems = []
    for json_file in input_dir.glob("*.json"):
        with open(json_file, "r") as f:
            problems = json.load(f)
            all_problems.extend(problems)
    
    print(f"Total problems available: {len(all_problems)}")
    
    if stratify_by:
        # Group by stratification key
        grouped = defaultdict(list)
        for prob in all_problems:
            key = prob.get(stratify_by, "unknown")
            grouped[key].append(prob)
        
        # Sample proportionally from each group
        sampled = []
        for key, probs in grouped.items():
            n_samples = min(len(probs), max(1, int(sample_size * len(probs) / len(all_problems))))
            sampled.extend(random.sample(probs, n_samples))
        
        # Shuffle and trim to exact size
        random.shuffle(sampled)
        sampled = sampled[:sample_size]
        
        print(f"Sampled {len(sampled)} problems stratified by {stratify_by}")
        
        # Show distribution
        dist = Counter(prob.get(stratify_by, "unknown") for prob in sampled)
        print("Sample distribution:")
        for key, count in dist.most_common():
            print(f"  {key}: {count}")
        
        return sampled
    else:
        # Simple random sample
        return random.sample(all_problems, min(sample_size, len(all_problems)))


def analyze_problem_patterns(problems: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Analyze patterns in the problem set."""
    patterns = {
        "io_formats": Counter(),
        "topics": Counter(),
        "common_operations": Counter(),
        "difficulty_distribution": Counter(),
    }
    
    for prob in problems:
        # Analyze I/O patterns
        desc = prob.get("description", "").lower()
        
        # I/O formats
        if "first line" in desc or "n on the first line" in desc:
            patterns["io_formats"]["line_by_line"] += 1
        if "test cases" in desc or "t test cases" in desc:
            patterns["io_formats"]["multiple_test_cases"] += 1
        if "grid" in desc or "matrix" in desc:
            patterns["io_formats"]["grid/matrix"] += 1
        if "graph" in desc or "edges" in desc:
            patterns["io_formats"]["graph"] += 1
        
        # Topics
        if "gcd" in desc or "greatest common" in desc:
            patterns["topics"]["number_theory"] += 1
        if "prime" in desc:
            patterns["topics"]["primes"] += 1
        if "sort" in desc:
            patterns["topics"]["sorting"] += 1
        if "binary search" in desc or "bisect" in desc:
            patterns["topics"]["binary_search"] += 1
        if "dynamic programming" in desc or "dp" in desc:
            patterns["topics"]["dynamic_programming"] += 1
        if "graph" in desc or "tree" in desc or "dfs" in desc or "bfs" in desc:
            patterns["topics"]["graphs"] += 1
        if "geometry" in desc or "distance" in desc or "angle" in desc:
            patterns["topics"]["geometry"] += 1
        if "modulo" in desc or "mod " in desc:
            patterns["topics"]["modular_arithmetic"] += 1
        
        # Difficulty
        difficulty = prob.get("difficulty", "unknown")
        cf_rating = prob.get("cf_rating", 0)
        if cf_rating:
            if cf_rating < 1200:
                patterns["difficulty_distribution"]["easy"] += 1
            elif cf_rating < 1600:
                patterns["difficulty_distribution"]["medium"] += 1
            else:
                patterns["difficulty_distribution"]["hard"] += 1
        else:
            patterns["difficulty_distribution"][difficulty] += 1
    
    return patterns


def create_discovery_prompt(
    problems_sample: List[Dict[str, Any]],
    patterns: Dict[str, Any],
    num_helpers: int = 25,
    prompt_style: str = "structured",
) -> str:
    """Create a prompt for discovering helper functions."""
    
    # Create problem summaries
    problem_summaries = []
    for i, prob in enumerate(problems_sample[:20]):  # Show first 20 as examples
        summary = f"Problem {i+1} ({prob.get('source', 'unknown')}, rating: {prob.get('cf_rating', 'N/A')}):\n"
        desc_lines = prob.get("description", "").split("\n")[:5]  # First 5 lines
        summary += "  " + "\n  ".join(desc_lines) + "..."
        problem_summaries.append(summary)
    
    base_prompt = f"""You are designing a reusable helper library for competitive programming contests. 
Based on analyzing {len(problems_sample)} problems, design {num_helpers} general-purpose helper functions that would be most useful across many problems.

Problem Set Analysis:
- Total problems analyzed: {len(problems_sample)}
- Common I/O formats: {dict(patterns['io_formats'].most_common(5))}
- Common topics: {dict(patterns['topics'].most_common(10))}
- Difficulty distribution: {dict(patterns['difficulty_distribution'])}

Example problems from the dataset:
{chr(10).join(problem_summaries[:10])}

Design {num_helpers} helper functions covering these categories:
1. **I/O Helpers** (3-4 functions): Common input parsing patterns
2. **Math Utilities** (5-6 functions): GCD, LCM, modular arithmetic, combinatorics
3. **Graph/Tree Helpers** (4-5 functions): BFS, DFS, shortest path, tree operations
4. **Array/String Helpers** (4-5 functions): Common manipulations and algorithms
5. **Geometry Helpers** (2-3 functions): Distance, area, angle calculations
6. **Data Structure Helpers** (2-3 functions): Useful data structure operations
7. **General Utilities** (2-3 functions): Binary search variants, coordinate compression, etc.

For each helper function, provide:
- A clear, descriptive name
- Complete Python function signature with type hints
- Comprehensive docstring explaining purpose, parameters, returns, and examples
- Efficient, correct implementation

Focus on functions that:
- Are genuinely reusable across multiple problems
- Save significant implementation time
- Handle edge cases properly
- Are not trivial one-liners
"""

    if prompt_style == "structured":
        base_prompt += """

Output as a YAML list where each helper has these fields:
- function_name: The function name
- function_signature: The complete signature with type hints
- docstring: The docstring (as a multiline string)
- implementation: The complete implementation (as a multiline string)

Example format:
```yaml
- function_name: gcd
  function_signature: "def gcd(a: int, b: int) -> int:"
  docstring: |
    Calculate greatest common divisor of two numbers.
    
    Args:
        a: First number
        b: Second number
    
    Returns:
        Greatest common divisor
  implementation: |
    def gcd(a: int, b: int) -> int:
        while b:
            a, b = b, a % b
        return a
```"""
    elif prompt_style == "json":
        base_prompt += """

Output as a JSON object with a "helper_functions" array. Each helper should have:
- "function_name": The function name
- "function_signature": The complete signature
- "docstring": The docstring
- "implementation": The complete implementation

Ensure proper JSON escaping for multiline strings."""
    
    return base_prompt


def parse_helper_proposals(response_text: str, format_hint: str = "auto") -> List[Dict[str, Any]]:
    """Parse helper function proposals from model response."""
    helpers = []
    
    # Try different parsing strategies
    strategies = []
    
    if format_hint == "yaml" or format_hint == "auto":
        strategies.append(("yaml", _parse_yaml_format))
    if format_hint == "json" or format_hint == "auto":
        strategies.append(("json", _parse_json_format))
    if format_hint == "code" or format_hint == "auto":
        strategies.append(("code", _parse_code_format))
    
    for name, parser in strategies:
        try:
            parsed = parser(response_text)
            if parsed:
                print(f"  Successfully parsed using {name} format")
                helpers = parsed
                break
        except Exception as e:
            print(f"  {name} parsing failed: {e}")
    
    if not helpers and format_hint == "auto":
        # Last resort: try to extract any Python functions
        helpers = _extract_raw_functions(response_text)
        if helpers:
            print(f"  Extracted {len(helpers)} functions using pattern matching")
    
    # Normalize field names
    normalized = []
    for helper in helpers:
        if isinstance(helper, dict):
            # Ensure required fields
            if 'function_name' not in helper and 'name' in helper:
                helper['function_name'] = helper['name']
            if 'function_signature' not in helper and 'signature' in helper:
                helper['function_signature'] = helper['signature']
            
            # Ensure implementation includes the signature
            if 'implementation' in helper and 'function_signature' in helper:
                impl = helper['implementation'].strip()
                sig = helper['function_signature'].strip()
                if not impl.startswith('def ') and sig.startswith('def '):
                    helper['implementation'] = sig + '\n' + impl
            
            normalized.append(helper)
    
    return normalized


def _parse_yaml_format(response_text: str) -> List[Dict[str, Any]]:
    """Parse YAML format response."""
    import re
    
    # Extract YAML block if present
    yaml_match = re.search(r"```ya?ml\s*\n(.*?)\n```", response_text, re.DOTALL | re.IGNORECASE)
    if yaml_match:
        yaml_content = yaml_match.group(1)
    else:
        yaml_content = response_text
    
    parsed = yaml.safe_load(yaml_content)
    
    if isinstance(parsed, dict) and "helper_functions" in parsed:
        return parsed["helper_functions"]
    elif isinstance(parsed, list):
        return parsed
    
    return []


def _parse_json_format(response_text: str) -> List[Dict[str, Any]]:
    """Parse JSON format response."""
    import re
    
    # Extract JSON block if present
    json_match = re.search(r"```json\s*\n(.*?)\n```", response_text, re.DOTALL | re.IGNORECASE)
    if json_match:
        json_content = json_match.group(1)
    else:
        json_content = response_text
    
    parsed = json.loads(json_content)
    
    if isinstance(parsed, dict) and "helper_functions" in parsed:
        return parsed["helper_functions"]
    elif isinstance(parsed, list):
        return parsed
    
    return []


def _parse_code_format(response_text: str) -> List[Dict[str, Any]]:
    """Parse code blocks with function definitions."""
    import re
    
    helpers = []
    
    # Find all code blocks
    code_blocks = re.findall(r"```python\s*\n(.*?)\n```", response_text, re.DOTALL)
    
    for block in code_blocks:
        # Extract function definition
        func_match = re.search(r"def\s+(\w+)\s*\([^)]*\)[^:]*:", block)
        if func_match:
            func_name = func_match.group(1)
            
            # Extract docstring if present
            docstring_match = re.search(r'"""(.*?)"""', block, re.DOTALL)
            docstring = docstring_match.group(1).strip() if docstring_match else ""
            
            helpers.append({
                "function_name": func_name,
                "function_signature": func_match.group(0),
                "docstring": docstring,
                "implementation": block.strip()
            })
    
    return helpers


def _extract_raw_functions(response_text: str) -> List[Dict[str, Any]]:
    """Extract any Python function definitions from text."""
    import re
    
    helpers = []
    
    # Find function definitions - improved pattern to capture full implementation
    # Look for def followed by the function body (including docstring and code)
    func_pattern = r"(def\s+\w+\s*\([^)]*\)[^:]*:(?:\s*(?:\"\"\"[^\"]*\"\"\"|'''[^']*'''|#[^\n]*))?.*?)(?=\ndef\s+\w+|$)"
    matches = re.findall(func_pattern, response_text, re.DOTALL | re.MULTILINE)
    
    for match in matches:
        # Extract function name and signature
        func_match = re.search(r"def\s+(\w+)\s*(\([^)]*\)[^:]*:)", match)
        if func_match:
            func_name = func_match.group(1)
            func_sig = "def " + func_name + func_match.group(2)
            
            # Extract docstring if present
            docstring = ""
            docstring_match = re.search(r'"""(.*?)"""', match, re.DOTALL)
            if docstring_match:
                docstring = docstring_match.group(1).strip()
            
            helpers.append({
                "function_name": func_name,
                "function_signature": func_sig,
                "docstring": docstring,
                "implementation": match.strip()
            })
    
    return helpers


def consolidate_helpers(
    all_proposals: List[List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    """Consolidate helper proposals from multiple runs."""
    # For now, just take the first set if only one run
    if len(all_proposals) == 1:
        return all_proposals[0]
    
    # TODO: Implement clustering and ranking for multiple runs
    consolidated = []
    seen_names = set()
    
    for proposals in all_proposals:
        for helper in proposals:
            name = helper.get("function_name", "")
            if name and name not in seen_names:
                seen_names.add(name)
                consolidated.append(helper)
    
    return consolidated


def generate_helper_library(
    helpers: List[Dict[str, Any]],
    output_path: Path,
) -> None:
    """Generate a Python module with the helper functions."""
    
    header = '''"""
General-purpose helper library for competitive programming.

Auto-generated on {timestamp}
Contains {num_helpers} helper functions covering:
- I/O parsing
- Math utilities
- Graph algorithms
- Array/string operations
- Geometry calculations
- Data structures
"""

import sys
import math
from typing import List, Tuple, Dict, Set, Optional, Any
from collections import defaultdict, deque, Counter
from itertools import combinations, permutations
from functools import lru_cache
import heapq
import bisect


'''.format(timestamp=datetime.now().isoformat(), num_helpers=len(helpers))
    
    # Group helpers by category (based on name patterns)
    categories = {
        "I/O Helpers": [],
        "Math Utilities": [],
        "Graph Helpers": [],
        "Array/String Helpers": [],
        "Geometry Helpers": [],
        "Data Structure Helpers": [],
        "General Utilities": [],
    }
    
    for helper in helpers:
        name = helper.get("function_name", "").lower()
        impl = helper.get("implementation", "")
        
        # Skip if no implementation
        if not impl or not impl.strip():
            continue
        
        # Categorize based on name
        if any(x in name for x in ["read", "parse", "input", "multi_test"]):
            categories["I/O Helpers"].append(helper)
        elif any(x in name for x in ["gcd", "lcm", "mod", "prime", "factorial", "comb", "perm"]):
            categories["Math Utilities"].append(helper)
        elif any(x in name for x in ["graph", "dfs", "bfs", "dijkstra", "tree", "cycle"]):
            categories["Graph Helpers"].append(helper)
        elif any(x in name for x in ["array", "string", "sort", "reverse", "rotate"]):
            categories["Array/String Helpers"].append(helper)
        elif any(x in name for x in ["dist", "angle", "area", "point", "line", "circle"]):
            categories["Geometry Helpers"].append(helper)
        elif any(x in name for x in ["heap", "stack", "queue", "trie", "segment"]):
            categories["Data Structure Helpers"].append(helper)
        else:
            categories["General Utilities"].append(helper)
    
    # Generate the library file
    content = header
    
    for category, helpers_in_cat in categories.items():
        if helpers_in_cat:
            content += f"\n# {'=' * 60}\n"
            content += f"# {category}\n"
            content += f"# {'=' * 60}\n\n"
            
            for helper in helpers_in_cat:
                impl = helper.get("implementation", "").strip()
                if impl:
                    # Ensure proper formatting
                    if not impl.startswith("def "):
                        sig = helper.get("function_signature", "")
                        if sig:
                            impl = sig + "\n    " + impl
                    
                    # Add docstring if not in implementation
                    docstring = helper.get("docstring", "").strip()
                    if docstring and '"""' not in impl:
                        lines = impl.split('\n')
                        if lines:
                            lines.insert(1, f'    """{docstring}"""')
                            impl = '\n'.join(lines)
                    
                    content += impl + "\n\n"
    
    # Write the library
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        f.write(content)
    
    print(f"\nGenerated helper library: {output_path}")
    print(f"Total functions: {sum(len(cat) for cat in categories.values())}")
    for category, helpers_in_cat in categories.items():
        if helpers_in_cat:
            print(f"  {category}: {len(helpers_in_cat)}")


def main():
    parser = argparse.ArgumentParser(
        description="Discover general helper functions for competitive programming"
    )
    parser.add_argument(
        "--input-dir",
        type=str,
        default="/tmp/dm-code_contests_trimmed",
        help="Directory with trimmed problem JSON files",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="openai/gpt-4",
        help="Model to use for discovery",
    )
    parser.add_argument(
        "--sample-size",
        type=int,
        default=500,
        help="Number of problems to sample",
    )
    parser.add_argument(
        "--num-helpers",
        type=int,
        default=25,
        help="Number of helper functions to generate",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="library/helper_library_v1.py",
        help="Output path for helper library",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.7,
        help="Temperature for model",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for sampling",
    )
    parser.add_argument(
        "--prompt-style",
        type=str,
        choices=["structured", "json"],
        default="structured",
        help="Prompt style for output format",
    )
    parser.add_argument(
        "--format-hint",
        type=str,
        choices=["auto", "yaml", "json", "code"],
        default="auto",
        help="Hint for parsing model response",
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=4000,
        help="Maximum tokens for response",
    )
    
    args = parser.parse_args()
    
    # Load problem sample
    print(f"Loading problems from {args.input_dir}...")
    input_dir = Path(args.input_dir)
    problems_sample = load_problems_sample(
        input_dir,
        sample_size=args.sample_size,
        stratify_by="source",
        seed=args.seed,
    )
    
    # Analyze patterns
    print("\nAnalyzing problem patterns...")
    patterns = analyze_problem_patterns(problems_sample)
    
    # Create discovery prompt
    print(f"\nCreating discovery prompt for {args.num_helpers} helpers...")
    prompt = create_discovery_prompt(
        problems_sample, 
        patterns, 
        args.num_helpers,
        args.prompt_style
    )
    
    # Save prompt for reference
    output_path = Path(args.output)
    prompt_file = output_path.with_suffix(".prompt.txt")
    prompt_file.parent.mkdir(parents=True, exist_ok=True)
    with open(prompt_file, "w") as f:
        f.write(prompt)
    print(f"Prompt saved to: {prompt_file}")
    
    # Get provider and make API call
    print(f"\nCalling {args.model} to discover helpers...")
    provider = get_provider(args.model)
    
    result = provider.make_api_call(
        prompt,
        args.model,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
    )
    
    if not result.get("success"):
        print(f"Error: API call failed - {result.get('error')}")
        return
    
    # Save raw response for debugging
    response_file = output_path.with_suffix(".raw_response.txt")
    with open(response_file, "w") as f:
        f.write(result["response"])
    print(f"Raw response saved to: {response_file}")
    
    # Parse proposals
    print(f"\nParsing helper proposals (format hint: {args.format_hint})...")
    proposals = parse_helper_proposals(result["response"], args.format_hint)
    
    if not proposals:
        print("Error: No helper functions found in response")
        print("Response preview:", result["response"][:500])
        print("\nTry running with different --format-hint options: yaml, json, or code")
        return
    
    print(f"Found {len(proposals)} helper function proposals")
    
    # Generate library
    generate_helper_library(proposals, output_path)
    
    # Save metadata
    metadata = {
        "timestamp": datetime.now().isoformat(),
        "model": args.model,
        "sample_size": args.sample_size,
        "num_helpers_requested": args.num_helpers,
        "num_helpers_generated": len(proposals),
        "patterns": {k: dict(v.most_common(10)) for k, v in patterns.items()},
        "helper_names": [h.get("function_name", "unknown") for h in proposals],
        "prompt_style": args.prompt_style,
        "format_hint": args.format_hint,
        "temperature": args.temperature,
    }
    
    metadata_path = output_path.with_suffix(".json")
    with open(metadata_path, "w") as f:
        json.dump(metadata, f, indent=2)
    
    print(f"\nMetadata saved to: {metadata_path}")
    print("\nDiscovery complete!")


if __name__ == "__main__":
    main()