# AUGCC Pipeline

A flexible pipeline for generating augmented code contest (AUGCC) datasets with helper functions, including automatic discovery of general-purpose helper libraries.

## Quick Start

### 1. Prepare Data (if not already done)
```bash
# Convert Riegeli to JSON
python code_contests/convert_riegeli_to_json.py

# Trim to Python solutions only
python code_contests/trim_code_contests.py
```

### 2. Transform Problems with Model
```bash
# Using config file
python scripts/transform.py --config configs/o3_helpers_v3.yaml

# Or with command line args
python scripts/transform.py \
    --input-dir /tmp/dm-code_contests_trimmed \
    --model openai/o3 \
    --prompt prompts/o3_helpers_v1.txt \
    --limit 1000 \
    --chunk-size 100 \
    --parallel 8
```

### 3. Augment Descriptions (optional)
```bash
python scripts/augment_problem_descriptions.py \
    --chunks-root outputs/o3_helpers_v3/run_20250108_120000 \
    --trimmed-dir /tmp/dm-code_contests_trimmed
```

### 4. Build HuggingFace Datasets
```bash
# Build all variants
for variant in yes_helpers no_helpers notexecutable_helpers; do
    python scripts/build_dataset.py \
        --chunks-root outputs/o3_helpers_v3/run_20250108_120000 \
        --trimmed-dir /tmp/dm-code_contests_trimmed \
        --variant augcc_multiturn_$variant \
        --output datasets/augcc_multiturn_$variant.hf
done

# Or build a mixed variant
python scripts/build_dataset.py \
    --chunks-root outputs/o3_helpers_v3/run_20250108_120000 \
    --trimmed-dir /tmp/dm-code_contests_trimmed \
    --variant augcc_multiturn_train_yes_test_no \
    --output datasets/augcc_multiturn_train_yes_test_no.hf
```

### 5. Use in Training
```bash
# Direct path
AUGCC_DATASET_HF_DIR=datasets/augcc_multiturn_yes_helpers.hf \
python train.py --task augcc_multiturn_yes_helpers

# Or from S3
AUGCC_DATASET_HF_DIR=s3://scale-ml/enterprise/rlvr/tasks/augcc_multiturn_yes_helpers.hf \
python train.py --task augcc_multiturn_yes_helpers
```

## Dataset Variants

### Standard Variants
- **augcc_multiturn_yes_helpers**: Executable helper functions provided
- **augcc_multiturn_no_helpers**: No helper functions
- **augcc_multiturn_notexecutable_helpers**: Helper signatures as hints only

### Mixed Variants
- **augcc_multiturn_train_yes_test_no**: Train with helpers, test without
- **augcc_multiturn_train_yes_test_notexecutable**: Train with executable, test with hints

## Environment Variables

### For Pipeline
- `SCALE_API_KEY` or `SGP_API_KEY`: API key for Scale endpoints
- `SCALE_ACCOUNT_ID` or `SGP_ACCOUNT_ID`: Account ID for Scale

### For Dataset Loading (in augcc.py)
- `AUGCC_LOCAL_CLEAN_DIR`: Override local dataset directory
- `AUGCC_DATASET_PATH` or `AUGCC_DATASET_HF_DIR`: Load from specific path
- `AUGCC_PREPARE_TRANSFORM`: Set to "false" to skip transforms

## Helper Discovery (NEW!)

### Discover General Helper Functions

The pipeline includes a flexible system for discovering general-purpose helper functions using different models:

#### Using Configuration Files
```bash
# With o3 model
./scripts/run_helper_discovery.sh --config configs/discover_helpers_o3.yaml

# With GPT-4
./scripts/run_helper_discovery.sh --config configs/discover_helpers_gpt4.yaml

# Custom experiment name
./scripts/run_helper_discovery.sh --config configs/discover_helpers_gpt4.yaml --experiment gpt4_50_helpers
```

#### Direct Parameters
```bash
# Specify model and number of helpers
./scripts/run_helper_discovery.sh --model openai/gpt-4 --num-helpers 30

# With custom input directory
./scripts/run_helper_discovery.sh --model openai/o3 --num-helpers 20 --input-dir /path/to/problems
```

#### Using discover_helpers.py Directly
```bash
python scripts/discover_helpers.py \
    --model openai/gpt-4 \
    --num-helpers 25 \
    --sample-size 200 \
    --temperature 0.7 \
    --prompt-style structured \
    --format-hint auto \
    --output experiments/my_helpers/library.py
```

### Experiment Results

Each experiment creates:
```
experiments/<experiment_name>/
├── helper_library.py         # Generated helper functions
├── helper_library.json       # Metadata and statistics
├── helper_library.prompt.txt # The prompt sent to the model
├── helper_library.raw_response.txt # Raw model response
├── experiment_info.txt       # Experiment configuration
└── discovery.log            # Full execution log
```

### Supported Models

- `openai/o3` - Best for complex reasoning (temperature=1.0 only)
- `openai/gpt-4` - Good balance of quality and cost
- `anthropic/claude-4-opus-20250514` - Alternative strong model
- `gemini/gemini-2.5-pro-exp-03-25` - Google's model (may need format adjustments)

### Response Format Hints

If the model response isn't parsed correctly, try different format hints:
- `auto` - Tries all formats (default)
- `yaml` - YAML list format
- `json` - JSON object format
- `code` - Raw Python code blocks

### Tips for Better Results

1. **Sample Size**: Larger samples (200-500) give better coverage of problem types
2. **Temperature**: Lower (0.3-0.5) for consistency, higher (0.7-0.9) for creativity
3. **Number of Helpers**: 20-30 is a good balance; more may include rarely-used functions
4. **Prompt Style**: Use `structured` for most models, `json` if YAML parsing fails

## Scripts

### transform.py
Main transformation script that calls models to generate helper functions.

Options:
- `--config`: YAML config file
- `--model`: Model to use (e.g., openai/o3)
- `--prompt`: Path to prompt template
- `--limit`: Number of problems to process
- `--parallel`: Number of parallel API calls
- `--chunk-size`: Problems per output file

### build_dataset.py
Builds HuggingFace datasets from transformation outputs.

Options:
- `--chunks-root`: Directory with transformation outputs
- `--trimmed-dir`: Original trimmed problems directory
- `--variant`: Dataset variant to create
- `--max-per-source`: Limit problems per source

### analyze_results.py
Re-analyze existing transformation results.

```bash
python scripts/analyze_results.py \
    --pattern "outputs/**/problem_transformations_*.json" \
    --debug-parsing
```

## Configuration

Example config file (configs/o3_helpers_v3.yaml):
```yaml
exp_name: o3_helpers_v3
input_dir: /tmp/dm-code_contests_trimmed
prompt: prompts/o3_helpers_v1.txt
model: openai/o3
limit: 1000
chunk_size: 100
parallel: 8
temperature: 0.2
```

## Outputs

### Transformation Outputs
```
outputs/<exp_name>/run_<timestamp>/
├── problem_transformations_<model>_chunk_*.json
├── cost_analysis_*.json
├── summary_*.txt
└── manifest.json
```

### Dataset Outputs
```
datasets/
├── augcc_multiturn_yes_helpers.hf/
│   ├── train/
│   ├── validation/
│   └── test/
└── augcc_multiturn_yes_helpers.hf_info.json
```

## Adding New Models

Edit `scripts/providers.py` to add new model providers:

```python
class NewProvider(Provider):
    def make_api_call(self, prompt: str, model: str, **kwargs) -> Dict[str, Any]:
        # Implement API call
        pass
    
    def get_pricing(self, model: str) -> Dict[str, float]:
        # Return {"input": price_per_1M, "output": price_per_1M}
        pass
```

## Cost Tracking

The pipeline tracks:
- Input/output tokens per problem
- Total costs based on model pricing
- Suitability statistics
- All metadata in manifest.json

## Troubleshooting

### No module named 'oldowan'
The Scale API client requires oldowan. Install or adjust providers.py.

### API rate limits
Reduce `--parallel` parameter or add delays between requests.

### Memory issues with large datasets
Reduce `--chunk-size` to process smaller batches.
