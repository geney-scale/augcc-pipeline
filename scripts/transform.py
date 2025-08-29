#!/usr/bin/env python3
"""
Unified script to process competitive programming problems using various LLM APIs.

This script:
1. Reads problems from trimmed JSON files
2. Formats them using the provided prompt template
3. Makes API calls to specified model for problem transformation
4. Saves outputs with cost tracking and manifests
"""

import json
import yaml
import time
import argparse
import re
import os
import subprocess
from glob import glob
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from providers import get_provider


def load_prompt_template(prompt_path: str) -> str:
    """Load the prompt template from file."""
    return Path(prompt_path).read_text(encoding="utf-8")


def load_config(config_path: str) -> Dict[str, Any]:
    """Load configuration from YAML file."""
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def extract_problems_from_json(
    json_file: Path, limit: Optional[int] = None
) -> List[Dict[str, Any]]:
    """Extract problems from a JSON file."""
    with open(json_file, "r", encoding="utf-8") as f:
        problems = json.load(f)
    
    if limit:
        problems = problems[:limit]
    
    return problems


def format_problem_for_api(problem: Dict[str, Any], prompt_template: str) -> Optional[str]:
    """Format a problem using the prompt template."""
    # Extract problem description
    problem_description = problem.get("description", "")
    
    # Extract first Python solution (language == 3)
    solutions = problem.get("solutions", [])
    if not solutions:
        return None
    
    # Find first Python solution
    python_solution = None
    for sol in solutions:
        if sol.get("language") == 3:
            python_solution = sol.get("solution", "")
            break
    
    if not python_solution:
        return None
    
    # Format the prompt
    formatted_prompt = prompt_template.format(
        problem_description=problem_description,
        solution_code=python_solution
    )
    
    return formatted_prompt


def is_parseable_yaml_response(response_text: str) -> bool:
    """Check if the response contains parseable YAML with problem_is_suitable field."""
    try:
        # First try direct regex search
        yaml_match = re.search(r"problem_is_suitable:\s*(true|false)", response_text, re.IGNORECASE)
        if yaml_match:
            return True
        
        # Try to extract YAML from code blocks
        yaml_match = re.search(r"```yaml\s*\n(.*?)\n```", response_text, re.DOTALL)
        if yaml_match:
            yaml_content = yaml_match.group(1)
            # Try regex on the YAML content
            direct_match = re.search(
                r"problem_is_suitable:\s*(true|false)", yaml_content, re.IGNORECASE
            )
            if direct_match:
                return True
            
            # If regex fails, try YAML parsing
            try:
                parsed = yaml.safe_load(yaml_content)
                if isinstance(parsed, dict) and "problem_is_suitable" in parsed:
                    return True
            except yaml.YAMLError:
                pass
        
        # Try to parse the full response as YAML
        parsed = yaml.safe_load(response_text)
        if isinstance(parsed, dict) and "problem_is_suitable" in parsed:
            return True
        
        return False
    except Exception:
        return False


def parse_response_suitability(response_text: str) -> bool:
    """Parse the YAML response to extract problem suitability."""
    try:
        # First try direct regex search
        yaml_match = re.search(r"problem_is_suitable:\s*(true|false)", response_text, re.IGNORECASE)
        if yaml_match:
            return yaml_match.group(1).lower() == "true"
        
        # Try to extract YAML from code blocks
        yaml_match = re.search(r"```yaml\s*\n(.*?)\n```", response_text, re.DOTALL)
        if yaml_match:
            yaml_content = yaml_match.group(1)
            # Try regex on the YAML content
            direct_match = re.search(
                r"problem_is_suitable:\s*(true|false)", yaml_content, re.IGNORECASE
            )
            if direct_match:
                return direct_match.group(1).lower() == "true"
            
            # If regex fails, try YAML parsing
            try:
                parsed = yaml.safe_load(yaml_content)
                if isinstance(parsed, dict) and "problem_is_suitable" in parsed:
                    return parsed.get("problem_is_suitable", False)
            except yaml.YAMLError:
                pass
        
        # Try to parse the full response as YAML
        parsed = yaml.safe_load(response_text)
        if isinstance(parsed, dict) and "problem_is_suitable" in parsed:
            return parsed.get("problem_is_suitable", False)
        
        return False
    except Exception:
        return False


def process_single_problem(
    problem: Dict[str, Any],
    prompt_template: str,
    provider: Any,
    model: str,
    temperature: float = 0.7,
    max_tokens: Optional[int] = None,
) -> Dict[str, Any]:
    """Process a single problem."""
    formatted_prompt = format_problem_for_api(problem, prompt_template)
    if not formatted_prompt:
        return {
            "success": False,
            "error": "No valid Python solution found",
            "problem_info": {
                "name": problem.get("name", ""),
                "source": problem.get("source", ""),
            },
        }
    
    # Make API call
    result = provider.make_api_call(
        formatted_prompt,
        model,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    
    # Add problem metadata
    result["problem_info"] = {
        "name": problem.get("name", ""),
        "source": problem.get("source", ""),
        "difficulty": problem.get("difficulty", ""),
        "cf_rating": problem.get("cf_rating", ""),
    }
    
    # Save test cases for evaluation
    result["test_cases"] = {
        "public_tests": problem.get("public_tests", []),
        "private_tests": problem.get("private_tests", []),
        "generated_tests": problem.get("generated_tests", []),
    }
    
    result["timestamp"] = datetime.now().isoformat()
    
    return result


def save_chunk(
    chunk_results: List[Dict[str, Any]], output_dir: Path, chunk_num: int, model: str
) -> Path:
    """Save a chunk of results to a separate file."""
    model_safe = model.replace("/", "_")
    chunk_file = output_dir / f"problem_transformations_{model_safe}_chunk_{chunk_num:03d}.json"
    with open(chunk_file, "w", encoding="utf-8") as f:
        json.dump(chunk_results, f, indent=2, ensure_ascii=False)
    return chunk_file


def calculate_costs_and_statistics(
    results: List[Dict[str, Any]], provider: Any, model: str
) -> Dict[str, Any]:
    """Calculate API costs and suitability statistics from results."""
    total_input_tokens = 0
    total_output_tokens = 0
    suitable_problems = 0
    unsuitable_problems = 0
    unparseable_responses = 0
    
    # Get pricing for the model
    pricing = provider.get_pricing(model)
    
    for result in results:
        if result.get("success"):
            # Calculate token usage
            if result.get("usage"):
                usage = result["usage"]
                total_input_tokens += usage["prompt_tokens"]
                total_output_tokens += usage["completion_tokens"]
            
            # Parse suitability
            response_text = result.get("response", "")
            if response_text:
                is_suitable = parse_response_suitability(response_text)
                if is_suitable:
                    suitable_problems += 1
                else:
                    # Check if it's a valid response but marked as unsuitable
                    if is_parseable_yaml_response(response_text):
                        unsuitable_problems += 1
                    else:
                        unparseable_responses += 1
            else:
                unparseable_responses += 1
    
    input_cost = (total_input_tokens / 1_000_000) * pricing["input"]
    output_cost = (total_output_tokens / 1_000_000) * pricing["output"]
    total_cost = input_cost + output_cost
    
    return {
        "input_tokens": total_input_tokens,
        "output_tokens": total_output_tokens,
        "input_cost": input_cost,
        "output_cost": output_cost,
        "total_cost": total_cost,
        "suitable_problems": suitable_problems,
        "unsuitable_problems": unsuitable_problems,
        "unparseable_responses": unparseable_responses,
        "suitability_rate": suitable_problems / len(results) if results else 0,
        "model": model,
    }


def save_manifest(
    output_dir: Path,
    exp_name: str,
    model: str,
    prompt_path: str,
    costs: Dict[str, Any],
    config: Dict[str, Any],
) -> None:
    """Save experiment manifest."""
    # Get git SHA
    try:
        git_sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, cwd=Path(__file__).parent
        ).strip()
    except:
        git_sha = "unknown"
    
    # Calculate prompt hash
    import hashlib
    prompt_content = Path(prompt_path).read_text()
    prompt_hash = hashlib.sha256(prompt_content.encode()).hexdigest()[:16]
    
    manifest = {
        "exp_name": exp_name,
        "timestamp": datetime.now().isoformat(),
        "model": model,
        "prompt_path": prompt_path,
        "prompt_hash": prompt_hash,
        "git_sha": git_sha,
        "dataset_version": "1.0",
        "config": config,
        "costs": costs,
        "counts": {
            "suitable_problems": costs["suitable_problems"],
            "unsuitable_problems": costs["unsuitable_problems"],
            "unparseable_responses": costs["unparseable_responses"],
        },
    }
    
    manifest_file = output_dir / "manifest.json"
    with open(manifest_file, "w") as f:
        json.dump(manifest, f, indent=2)


def main():
    parser = argparse.ArgumentParser(
        description="Process competitive programming problems with various LLM APIs"
    )
    parser.add_argument("--config", type=str, help="Path to config YAML file")
    parser.add_argument("--input-dir", type=str, help="Input directory with JSON files")
    parser.add_argument("--output-dir", type=str, default="outputs/", help="Output directory")
    parser.add_argument("--model", type=str, help="Model to use")
    parser.add_argument("--prompt", type=str, help="Path to prompt template")
    parser.add_argument("--limit", type=int, help="Number of problems to process")
    parser.add_argument("--chunk-size", type=int, default=100, help="Problems per chunk")
    parser.add_argument("--parallel", type=int, default=1, help="Number of parallel workers")
    parser.add_argument("--temperature", type=float, default=0.7, help="Temperature")
    parser.add_argument("--max-tokens", type=int, help="Max tokens per response")
    parser.add_argument("--exp-name", type=str, help="Experiment name")
    
    args = parser.parse_args()
    
    # Load config if provided
    config = {}
    if args.config:
        config = load_config(args.config)
        # Override with any command line args
        for key, value in vars(args).items():
            if value is not None and key != "config":
                config[key] = value
    else:
        # Use command line args
        config = {k: v for k, v in vars(args).items() if v is not None and k != "config"}
    
    # Validate required parameters
    required = ["input_dir", "model", "prompt"]
    missing = [k for k in required if k not in config or config[k] is None]
    if missing:
        parser.error(f"Missing required parameters: {missing}")
    
    # Set defaults
    config.setdefault("exp_name", f"{config['model'].replace('/', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    config.setdefault("limit", 25)
    config.setdefault("chunk_size", 100)
    config.setdefault("parallel", 1)
    config.setdefault("temperature", 0.7)
    
    # Create output directory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = Path(config.get("output_dir", "outputs")) / config["exp_name"] / f"run_{timestamp}"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Starting experiment: {config['exp_name']}")
    print(f"Output directory: {output_dir}")
    
    # Load prompt template
    print("Loading prompt template...")
    prompt_template = load_prompt_template(config["prompt"])
    
    # Get provider
    provider = get_provider(config["model"])
    
    # Load problems
    input_dir = Path(config["input_dir"])
    print(f"Loading problems from {input_dir}...")
    all_problems = []
    json_files = list(input_dir.glob("*.json"))
    
    if not json_files:
        print(f"No JSON files found in {input_dir}")
        return
    
    for json_file in json_files:
        problems = extract_problems_from_json(json_file)
        all_problems.extend(problems)
        if len(all_problems) >= config["limit"]:
            break
    
    # Limit to requested number
    problems_to_process = all_problems[:config["limit"]]
    print(f"Processing {len(problems_to_process)} problems with model {config['model']}...")
    
    # Process problems
    all_results = []
    chunk_files = []
    current_chunk = []
    chunk_num = 1
    
    if config["parallel"] > 1:
        # Parallel processing
        print(f"Using {config['parallel']} parallel workers")
        with ThreadPoolExecutor(max_workers=config["parallel"]) as executor:
            futures = []
            for problem in problems_to_process:
                future = executor.submit(
                    process_single_problem,
                    problem,
                    prompt_template,
                    provider,
                    config["model"],
                    config["temperature"],
                    config.get("max_tokens"),
                )
                futures.append((future, problem))
            
            for i, (future, problem) in enumerate(futures):
                try:
                    result = future.result(timeout=60)
                    print(f"Processed {i+1}/{len(problems_to_process)}: {problem.get('name', 'Unknown')}")
                except Exception as e:
                    result = {
                        "success": False,
                        "error": str(e),
                        "problem_info": {
                            "name": problem.get("name", ""),
                            "source": problem.get("source", ""),
                        },
                    }
                
                current_chunk.append(result)
                all_results.append(result)
                
                # Save chunk when it reaches the specified size
                if len(current_chunk) >= config["chunk_size"]:
                    chunk_file = save_chunk(current_chunk, output_dir, chunk_num, config["model"])
                    chunk_files.append(chunk_file)
                    print(f"  Saved chunk {chunk_num} with {len(current_chunk)} problems")
                    current_chunk = []
                    chunk_num += 1
    else:
        # Sequential processing
        for i, problem in enumerate(problems_to_process):
            print(f"Processing problem {i+1}/{len(problems_to_process)}: {problem.get('name', 'Unknown')}")
            
            result = process_single_problem(
                problem,
                prompt_template,
                provider,
                config["model"],
                config["temperature"],
                config.get("max_tokens"),
            )
            
            current_chunk.append(result)
            all_results.append(result)
            
            if result.get("success"):
                print("  ✓ Successfully processed")
            else:
                print(f"  ✗ Failed: {result.get('error', 'Unknown error')}")
            
            # Save chunk when it reaches the specified size
            if len(current_chunk) >= config["chunk_size"]:
                chunk_file = save_chunk(current_chunk, output_dir, chunk_num, config["model"])
                chunk_files.append(chunk_file)
                print(f"  Saved chunk {chunk_num} with {len(current_chunk)} problems")
                current_chunk = []
                chunk_num += 1
            
            # Small delay between requests
            if config["parallel"] == 1:
                time.sleep(1)
    
    # Save any remaining problems in the last chunk
    if current_chunk:
        chunk_file = save_chunk(current_chunk, output_dir, chunk_num, config["model"])
        chunk_files.append(chunk_file)
        print(f"  Saved final chunk {chunk_num} with {len(current_chunk)} problems")
    
    # Calculate costs and statistics
    costs = calculate_costs_and_statistics(all_results, provider, config["model"])
    
    # Save manifest
    save_manifest(output_dir, config["exp_name"], config["model"], config["prompt"], costs, config)
    
    # Save cost analysis
    cost_file = output_dir / f"cost_analysis_{timestamp}.json"
    with open(cost_file, "w") as f:
        json.dump(costs, f, indent=2)
    
    # Save summary
    summary_file = output_dir / f"summary_{timestamp}.txt"
    with open(summary_file, "w") as f:
        f.write("Problem Transformation Summary\n")
        f.write("============================\n\n")
        f.write(f"Experiment: {config['exp_name']}\n")
        f.write(f"Model: {config['model']}\n")
        f.write(f"Timestamp: {timestamp}\n")
        f.write(f"Total problems processed: {len(all_results)}\n")
        f.write(f"Successful: {sum(1 for r in all_results if r.get('success'))}\n")
        f.write(f"Failed: {sum(1 for r in all_results if not r.get('success'))}\n")
        f.write(f"Total cost: ${costs['total_cost']:.2f}\n\n")
        f.write("Helper Function Suitability:\n")
        f.write(f"- Suitable for helper functions: {costs['suitable_problems']}\n")
        f.write(f"- Unsuitable for helper functions: {costs['unsuitable_problems']}\n")
        f.write(f"- Unparseable responses: {costs['unparseable_responses']}\n")
        f.write(f"- Suitability rate: {costs['suitability_rate']:.1%}\n")
    
    # Print summary
    print("\n" + "=" * 50)
    print("PROCESSING COMPLETE")
    print("=" * 50)
    print(f"Output directory: {output_dir}")
    print(f"Chunk files created: {len(chunk_files)}")
    print(f"Total cost: ${costs['total_cost']:.2f}")
    print(f"Suitability rate: {costs['suitability_rate']:.1%}")


if __name__ == "__main__":
    main()
