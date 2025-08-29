# AUGCC Pipeline Overview

## What is AUGCC?

AUGCC (Augmented Code Contests) is a pipeline for transforming competitive programming problems into educational datasets enhanced with helper functions and hints. The pipeline uses LLMs to:

1. **Transform problems**: Rewrite problem descriptions to use pre-defined helper functions
2. **Generate hints**: Create problem-solving guidance for students
3. **Discover helpers**: Automatically identify common patterns and generate reusable helper functions
4. **Build datasets**: Package everything into HuggingFace-compatible datasets for training

## Quick Start

### 1. Transform Problems with O3/GPT-4
```bash
cd /mnt/efs/geneyang/augcc_pipeline
python scripts/transform.py \
    --config configs/o3_helpers_v3.yaml \
    --output experiments/my_run
```

### 2. Build HuggingFace Dataset
```bash
python scripts/build_dataset.py \
    --transformed-dir experiments/my_run/transformed \
    --output datasets/my_dataset.hf \
    --variant yes_helpers
```

### 3. Use in Training
```python
from rlxf.tasks.rlvr.tasks.augcc import prepare
dataset = prepare("augcc_multiturn_yes_helpers")
```

## Key Components

### 1. **Transformation** (`scripts/transform.py`)
- Takes raw code contest problems
- Calls LLM APIs to rewrite problems using helper functions
- Filters based on suitability criteria
- Outputs: JSON files with transformed problems

### 2. **Helper Discovery** (`scripts/discover_helpers.py`)
- Samples problems from dataset
- Uses LLMs to identify common patterns
- Generates general-purpose helper functions
- Outputs: Python module with helper implementations

### 3. **Dataset Building** (`scripts/build_dataset.py`)
- Combines transformed problems with helper libraries
- Creates train/validation/test splits
- Supports multiple variants (with/without helpers)
- Outputs: HuggingFace DatasetDict

### 4. **Integration** (`augcc.py prepare()`)
- Loads datasets for training pipelines
- Handles multiple data formats (JSONL, HF, S3)
- Applies runtime transformations
- Provides Modal execution environment

## Directory Structure

```
augcc_pipeline/
├── scripts/              # Core pipeline scripts
│   ├── transform.py      # Problem transformation
│   ├── discover_helpers.py # Helper discovery
│   ├── build_dataset.py  # Dataset creation
│   └── providers.py      # LLM API abstractions
├── configs/              # YAML configuration files
├── experiments/          # Experiment outputs
├── datasets/            # Built HuggingFace datasets
└── library/             # Helper function libraries
```

## Dataset Variants

- **yes_helpers**: Problems with helper function implementations
- **no_helpers**: Problems with hints but no implementations
- **notexecutable_helpers**: Mixed training approach
- **fixed_gemini**: Using Gemini-discovered helpers

## Configuration

All major operations are configured via YAML files:

```yaml
model: openai/gpt-4
temperature: 0.7
max_problems: 100
prompt_template: prompts/transform_v3.txt
```

## Environment Variables

- `AUGCC_LOCAL_CLEAN_DIR`: Override default clean data directory
- `AUGCC_DATASET_PATH`: Custom dataset path
- `AUGCC_PREPARE_TRANSFORM`: Control runtime transformations
- `SGP_API_KEY`: Scale EGP API key
- `OPENAI_API_KEY`: OpenAI API key

## Cost Considerations

- O3 API: ~$20 per 1M tokens
- GPT-4: ~$10-30 per 1M tokens
- Full dataset transformation: ~$100-500 depending on size
- Use `--max-problems` to limit costs during experimentation
