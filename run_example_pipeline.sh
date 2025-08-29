#!/bin/bash
# Example end-to-end AUGCC pipeline run

set -e  # Exit on error

# Configuration
EXPERIMENT_NAME="o3_helpers_demo"
INPUT_DIR="/tmp/dm-code_contests_trimmed"
LIMIT=100  # Process 100 problems for demo
PARALLEL=4

echo "Starting AUGCC Pipeline Demo"
echo "==========================="

# Step 1: Transform problems with o3
echo ""
echo "Step 1: Transforming problems with o3..."
python scripts/transform.py \
    --input-dir "$INPUT_DIR" \
    --model openai/o3 \
    --prompt prompts/o3_helpers_v1.txt \
    --limit $LIMIT \
    --chunk-size 50 \
    --parallel $PARALLEL \
    --exp-name "$EXPERIMENT_NAME" \
    --temperature 0.2

# Find the output directory
OUTPUT_DIR=$(ls -td outputs/${EXPERIMENT_NAME}/run_* | head -1)
echo "Transformation output: $OUTPUT_DIR"

# Step 2: Augment descriptions (optional)
echo ""
echo "Step 2: Augmenting problem descriptions..."
python scripts/augment_problem_descriptions.py \
    --chunks-root "$OUTPUT_DIR" \
    --trimmed-dir "$INPUT_DIR"

# Step 3: Build dataset variants
echo ""
echo "Step 3: Building dataset variants..."

# Build yes_helpers variant
echo "  Building augcc_multiturn_yes_helpers..."
python scripts/build_dataset.py \
    --chunks-root "$OUTPUT_DIR" \
    --trimmed-dir "$INPUT_DIR" \
    --variant augcc_multiturn_yes_helpers \
    --output datasets/demo_augcc_multiturn_yes_helpers.hf

# Build no_helpers variant
echo "  Building augcc_multiturn_no_helpers..."
python scripts/build_dataset.py \
    --chunks-root "$OUTPUT_DIR" \
    --trimmed-dir "$INPUT_DIR" \
    --variant augcc_multiturn_no_helpers \
    --output datasets/demo_augcc_multiturn_no_helpers.hf

# Build notexecutable_helpers variant
echo "  Building augcc_multiturn_notexecutable_helpers..."
python scripts/build_dataset.py \
    --chunks-root "$OUTPUT_DIR" \
    --trimmed-dir "$INPUT_DIR" \
    --variant augcc_multiturn_notexecutable_helpers \
    --output datasets/demo_augcc_multiturn_notexecutable_helpers.hf

# Step 4: Analyze results
echo ""
echo "Step 4: Analyzing transformation results..."
python scripts/analyze_results.py \
    --pattern "$OUTPUT_DIR/problem_transformations_*.json" \
    --output "$OUTPUT_DIR/analysis.json"

echo ""
echo "==========================="
echo "Pipeline Complete!"
echo ""
echo "Outputs:"
echo "- Transformation results: $OUTPUT_DIR"
echo "- Datasets created in: datasets/"
echo ""
echo "To use a dataset in training:"
echo "  AUGCC_DATASET_HF_DIR=datasets/demo_augcc_multiturn_yes_helpers.hf python train.py --task augcc_multiturn_yes_helpers"
