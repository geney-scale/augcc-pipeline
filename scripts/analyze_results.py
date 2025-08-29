#!/usr/bin/env python3
"""
Re-analyze existing transformation results for suitability statistics.

This script can process multiple chunk files and recalculate statistics.
"""

import json
import yaml
import re
import argparse
from glob import glob
from pathlib import Path
from typing import Dict, List, Any
from datetime import datetime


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


def analyze_results_file(file_path: Path, debug_parsing: bool = False) -> Dict[str, Any]:
    """Analyze a single results file."""
    with open(file_path, "r") as f:
        results = json.load(f)
    
    if not isinstance(results, list):
        return None
    
    suitable_problems = 0
    unsuitable_problems = 0
    unparseable_responses = 0
    failed_calls = 0
    
    for result in results:
        if not result.get("success"):
            failed_calls += 1
            continue
        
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
                    if debug_parsing:
                        print(f"DEBUG: Unparseable response in {file_path.name}:")
                        print(f"  Preview: {response_text[:200]}...")
        else:
            unparseable_responses += 1
    
    return {
        "file": file_path.name,
        "total_problems": len(results),
        "successful_calls": len(results) - failed_calls,
        "failed_calls": failed_calls,
        "suitable_problems": suitable_problems,
        "unsuitable_problems": unsuitable_problems,
        "unparseable_responses": unparseable_responses,
        "suitability_rate": suitable_problems / len(results) if results else 0,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Re-analyze existing transformation results"
    )
    parser.add_argument(
        "--pattern",
        type=str,
        required=True,
        help="File pattern or path to analyze (supports glob)",
    )
    parser.add_argument(
        "--debug-parsing",
        action="store_true",
        help="Print debug information about unparseable responses",
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Output file for analysis results (JSON)",
    )
    
    args = parser.parse_args()
    
    # Find matching files
    matching_files = glob(args.pattern, recursive=True)
    
    if not matching_files:
        # Try as a direct path if glob didn't find anything
        json_path = Path(args.pattern)
        if json_path.exists():
            matching_files = [str(json_path)]
        else:
            print(f"Error: No files found matching pattern {args.pattern}")
            return
    
    print(f"Found {len(matching_files)} file(s) to analyze")
    
    # Analyze each file
    all_analyses = []
    total_stats = {
        "total_problems": 0,
        "successful_calls": 0,
        "failed_calls": 0,
        "suitable_problems": 0,
        "unsuitable_problems": 0,
        "unparseable_responses": 0,
    }
    
    for file_path in matching_files:
        print(f"\nAnalyzing {file_path}...")
        analysis = analyze_results_file(Path(file_path), args.debug_parsing)
        
        if analysis:
            all_analyses.append(analysis)
            
            # Update totals
            for key in total_stats:
                if key in analysis:
                    total_stats[key] += analysis[key]
            
            # Print file summary
            print(f"  Total: {analysis['total_problems']}")
            print(f"  Successful API calls: {analysis['successful_calls']}")
            print(f"  Failed API calls: {analysis['failed_calls']}")
            print(f"  Suitable: {analysis['suitable_problems']}")
            print(f"  Unsuitable: {analysis['unsuitable_problems']}")
            print(f"  Unparseable: {analysis['unparseable_responses']}")
            print(f"  Suitability rate: {analysis['suitability_rate']:.1%}")
    
    # Calculate overall suitability rate
    if total_stats['total_problems'] > 0:
        total_stats['suitability_rate'] = (
            total_stats['suitable_problems'] / total_stats['total_problems']
        )
    else:
        total_stats['suitability_rate'] = 0
    
    # Print overall summary
    print("\n" + "=" * 60)
    print("OVERALL ANALYSIS")
    print("=" * 60)
    print(f"Files analyzed: {len(all_analyses)}")
    print(f"Total problems: {total_stats['total_problems']}")
    print(f"Successful API calls: {total_stats['successful_calls']}")
    print(f"Failed API calls: {total_stats['failed_calls']}")
    print(f"Suitable for helper functions: {total_stats['suitable_problems']}")
    print(f"Unsuitable for helper functions: {total_stats['unsuitable_problems']}")
    print(f"Unparseable responses: {total_stats['unparseable_responses']}")
    print(f"Overall suitability rate: {total_stats['suitability_rate']:.1%}")
    
    # Save results if requested
    if args.output:
        output_data = {
            "timestamp": datetime.now().isoformat(),
            "pattern": args.pattern,
            "files_analyzed": len(all_analyses),
            "file_analyses": all_analyses,
            "total_stats": total_stats,
        }
        
        with open(args.output, "w") as f:
            json.dump(output_data, f, indent=2)
        
        print(f"\nAnalysis saved to {args.output}")


if __name__ == "__main__":
    main()
