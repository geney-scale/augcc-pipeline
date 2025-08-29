#!/bin/bash
# Run helper discovery experiments with different configurations

set -e

# Default values
INPUT_DIR="${INPUT_DIR:-/tmp/dm-code_contests_trimmed}"
CONFIG_FILE=""
MODEL=""
NUM_HELPERS=""
EXPERIMENT_NAME=""

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --config)
            CONFIG_FILE="$2"
            shift 2
            ;;
        --model)
            MODEL="$2"
            shift 2
            ;;
        --num-helpers)
            NUM_HELPERS="$2"
            shift 2
            ;;
        --experiment)
            EXPERIMENT_NAME="$2"
            shift 2
            ;;
        --input-dir)
            INPUT_DIR="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--config FILE] [--model MODEL] [--num-helpers N] [--experiment NAME] [--input-dir DIR]"
            exit 1
            ;;
    esac
done

# Determine experiment name
if [ -z "$EXPERIMENT_NAME" ]; then
    if [ -n "$CONFIG_FILE" ]; then
        EXPERIMENT_NAME=$(basename "$CONFIG_FILE" .yaml)
    elif [ -n "$MODEL" ]; then
        EXPERIMENT_NAME="${MODEL//\//_}_helpers"
    else
        EXPERIMENT_NAME="experiment_$(date +%Y%m%d_%H%M%S)"
    fi
fi

# Create experiment directory
EXPERIMENT_DIR="experiments/$EXPERIMENT_NAME"
mkdir -p "$EXPERIMENT_DIR"

# Build command
CMD="python scripts/discover_helpers.py --input-dir $INPUT_DIR"

# Add config file or individual parameters
if [ -n "$CONFIG_FILE" ]; then
    # Load config and override with command line args
    echo "Loading configuration from $CONFIG_FILE"
    
    # Extract values from YAML config
    CONFIG_MODEL=$(grep "^model:" "$CONFIG_FILE" | cut -d' ' -f2)
    CONFIG_NUM_HELPERS=$(grep "^num_helpers:" "$CONFIG_FILE" | cut -d' ' -f2)
    CONFIG_SAMPLE_SIZE=$(grep "^sample_size:" "$CONFIG_FILE" | cut -d' ' -f2)
    CONFIG_TEMPERATURE=$(grep "^temperature:" "$CONFIG_FILE" | cut -d' ' -f2)
    CONFIG_PROMPT_STYLE=$(grep "^prompt_style:" "$CONFIG_FILE" | cut -d' ' -f2)
    CONFIG_FORMAT_HINT=$(grep "^format_hint:" "$CONFIG_FILE" | cut -d' ' -f2)
    CONFIG_MAX_TOKENS=$(grep "^max_tokens:" "$CONFIG_FILE" | cut -d' ' -f2)
    
    # Use config values with command line overrides
    MODEL="${MODEL:-$CONFIG_MODEL}"
    NUM_HELPERS="${NUM_HELPERS:-$CONFIG_NUM_HELPERS}"
    
    # Add all parameters
    [ -n "$MODEL" ] && CMD="$CMD --model $MODEL"
    [ -n "$NUM_HELPERS" ] && CMD="$CMD --num-helpers $NUM_HELPERS"
    [ -n "$CONFIG_SAMPLE_SIZE" ] && CMD="$CMD --sample-size $CONFIG_SAMPLE_SIZE"
    [ -n "$CONFIG_TEMPERATURE" ] && CMD="$CMD --temperature $CONFIG_TEMPERATURE"
    [ -n "$CONFIG_PROMPT_STYLE" ] && CMD="$CMD --prompt-style $CONFIG_PROMPT_STYLE"
    [ -n "$CONFIG_FORMAT_HINT" ] && CMD="$CMD --format-hint $CONFIG_FORMAT_HINT"
    [ -n "$CONFIG_MAX_TOKENS" ] && CMD="$CMD --max-tokens $CONFIG_MAX_TOKENS"
else
    # Use command line parameters
    [ -n "$MODEL" ] && CMD="$CMD --model $MODEL"
    [ -n "$NUM_HELPERS" ] && CMD="$CMD --num-helpers $NUM_HELPERS"
fi

# Set output path
CMD="$CMD --output $EXPERIMENT_DIR/helper_library.py"

# Log the experiment
echo "==================================="
echo "Helper Discovery Experiment"
echo "==================================="
echo "Experiment: $EXPERIMENT_NAME"
echo "Directory: $EXPERIMENT_DIR"
echo "Model: ${MODEL:-default}"
echo "Num Helpers: ${NUM_HELPERS:-25}"
echo "Input Dir: $INPUT_DIR"
echo ""
echo "Command: $CMD"
echo "==================================="

# Save experiment info
cat > "$EXPERIMENT_DIR/experiment_info.txt" << EOF
Experiment: $EXPERIMENT_NAME
Date: $(date)
Model: ${MODEL:-default}
Num Helpers: ${NUM_HELPERS:-25}
Input Directory: $INPUT_DIR
Config File: ${CONFIG_FILE:-none}

Command: $CMD
EOF

# Run the discovery
echo ""
echo "Starting helper discovery..."
echo ""

# Set environment variables for Scale API
export SCALE_API_KEY="${SCALE_API_KEY:-$KONERU_EGP_API_KEY}"
export SCALE_ACCOUNT_ID="${SCALE_ACCOUNT_ID:-$DRONGO_EGP_ACCOUNT_ID}"

# Run with logging
$CMD 2>&1 | tee "$EXPERIMENT_DIR/discovery.log"

# Check if successful
if [ -f "$EXPERIMENT_DIR/helper_library.py" ]; then
    echo ""
    echo "==================================="
    echo "Discovery Complete!"
    echo "==================================="
    echo "Helper library: $EXPERIMENT_DIR/helper_library.py"
    echo "Metadata: $EXPERIMENT_DIR/helper_library.json"
    echo "Raw response: $EXPERIMENT_DIR/helper_library.raw_response.txt"
    echo "Prompt used: $EXPERIMENT_DIR/helper_library.prompt.txt"
    echo "Full log: $EXPERIMENT_DIR/discovery.log"
    
    # Show summary
    if [ -f "$EXPERIMENT_DIR/helper_library.json" ]; then
        echo ""
        echo "Summary:"
        python -c "
import json
with open('$EXPERIMENT_DIR/helper_library.json') as f:
    data = json.load(f)
    print(f\"  Helpers generated: {data.get('num_helpers_generated', 'unknown')}\")
    print(f\"  Model used: {data.get('model', 'unknown')}\")
    names = data.get('helper_names', [])
    if names:
        print(f\"  Functions: {', '.join(names[:5])}{'...' if len(names) > 5 else ''}\")
"
    fi
else
    echo ""
    echo "ERROR: Helper discovery failed!"
    echo "Check the log file: $EXPERIMENT_DIR/discovery.log"
    exit 1
fi
