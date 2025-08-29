# AUGCC Pipeline Technical Documentation

## Complete File Reference

### Core Pipeline Scripts

#### `scripts/providers.py`
- **Purpose**: Abstracts LLM API providers (OpenAI, Scale EGP, etc.)
- **Classes**:
  - `ModelProvider`: Base abstract class
  - `OpenAIProvider`: Handles OpenAI/compatible APIs
  - `ScaleEGPProvider`: Handles Scale EGP API
- **Key Methods**:
  - `create_client()`: Returns configured API client
  - `prepare_request()`: Formats messages for API
  - `parse_response()`: Extracts content from response
  - `extract_usage()`: Gets token usage statistics

#### `scripts/transform.py`
- **Purpose**: Main transformation script for problems
- **Replaces**: `process_problems_with_o3.py`
- **Arguments**:
  - `--config`: YAML configuration file
  - `--data-dir`: Input JSON files directory
  - `--output`: Output directory for results
  - `--max-problems`: Limit number of problems
  - `--max-workers`: Parallel processing threads
- **Process**:
  1. Loads problems from JSON files
  2. Formats prompts using template
  3. Calls LLM API for transformation
  4. Parses YAML responses
  5. Filters by `problem_is_suitable`
  6. Saves results with metadata
- **Output Structure**:
  ```
  output_dir/
  ├── transformed/
  │   ├── problem_001.json
  │   └── ...
  ├── summary.json
  └── config.yaml
  ```

#### `scripts/discover_helpers.py`
- **Purpose**: Discovers general helper functions from dataset
- **Arguments**:
  - `--config`: YAML configuration file
  - `--data-dir`: Input data directory
  - `--output`: Output directory
  - `--sample-size`: Number of problems to sample
  - `--sample-strategy`: random/stratified/sequential
  - `--prompt-style`: detailed/concise/examples_only
  - `--format-hint`: yaml_list/yaml_dict/code_blocks
- **Process**:
  1. Samples problems based on strategy
  2. Constructs meta-prompt with examples
  3. Calls LLM to propose helpers
  4. Parses and validates responses
  5. Generates Python module
- **Output Files**:
  - `helper_library.py`: Python module with implementations
  - `helper_proposals.yaml`: Structured proposals
  - `prompt.txt`: Generated prompt
  - `raw_response.txt`: Raw LLM output

#### `scripts/build_dataset.py`
- **Purpose**: Builds HuggingFace datasets from transformed problems
- **Arguments**:
  - `--transformed-dir`: Directory with transformed JSONs
  - `--output`: Output HF dataset path
  - `--variant`: Dataset variant type
  - `--helper-library`: Path to helper Python file
  - `--train-ratio`: Training set proportion
  - `--val-ratio`: Validation set proportion
- **Variants**:
  - `yes_helpers`: Full implementations provided
  - `no_helpers`: Only hints, no implementations
  - `notexecutable_helpers`: Mixed (80% yes, 20% no in train)
  - `custom`: Use provided helper library
- **Output Format**: HuggingFace DatasetDict with fields:
  - `messages`: List of chat messages
  - `answer`: JSON with solutions and metadata
  - `problem_id`: Unique identifier

#### `scripts/augment_problem_descriptions.py`
- **Purpose**: Post-processes transformed problems
- **Function**: Injects full problem descriptions, I/O specs, and helper details
- **Key Functions**:
  - `replace_description()`: Updates problem description
  - `helper_spec_from_yaml()`: Formats helper information
  - `load_original_problems()`: Loads source data

#### `scripts/analyze_results.py`
- **Purpose**: Re-analyzes existing transformation outputs
- **Features**:
  - Counts suitable/unsuitable problems
  - Calculates cost statistics
  - Generates summary reports

#### `scripts/extract_partial_gemini.py`
- **Purpose**: Extracts complete YAML blocks from truncated responses
- **Created For**: Handling Gemini's truncated outputs
- **Process**: Parses YAML incrementally, saves complete entries

#### `scripts/build_full_augcc_yes_helpers.py`
- **Purpose**: Builds full dataset using augcc.prepare()
- **Uses**: Existing QWEN3 data from S3/local
- **Output**: Full HuggingFace dataset with 1000+ problems

#### `scripts/rebuild_dataset_with_fixed_helpers.py`
- **Purpose**: Rebuilds dataset with custom helper library
- **Process**:
  1. Loads base dataset via prepare()
  2. Parses custom helper library
  3. Replaces helper sections in all examples
  4. Saves new HuggingFace dataset

### Integration Layer

#### `src/models/rlxf/tasks/rlvr/tasks/augcc.py`
- **Purpose**: Integration with RLXF training framework
- **Key Function**: `prepare(task_name, rlvr_config)`
- **Environment Variables**:
  - `AUGCC_LOCAL_CLEAN_DIR`: Override clean data directory
  - `AUGCC_DATASET_PATH`: Direct dataset path
  - `AUGCC_DATASET_HF_DIR`: HuggingFace dataset directory
  - `AUGCC_PREPARE_TRANSFORM`: Control transformations
- **Data Loading Priority**:
  1. Environment variable paths
  2. S3 paths (s3://scale-ml/...)
  3. Local JSONL files
  4. Fallback locations
- **Transform Logic**:
  - Modifies system prompts based on task variant
  - Injects helper content into user messages
  - Handles both hints and implementations

### Configuration Files

#### Problem Transformation Configs
```yaml
# configs/o3_helpers_v3.yaml
model: sgp/o3
temperature: 1.0
max_problems: 100
prompt_template: prompts/transform_v3.txt
output_cost_per_1m: 20.0
input_cost_per_1m: 20.0
```

#### Helper Discovery Configs
```yaml
# configs/discover_helpers_gemini.yaml
model: gemini/gemini-2.0-pro
temperature: 0.7
max_tokens: 8000
sample_size: 50
sample_strategy: stratified
```

### Data Formats

#### Raw Code Contests JSON
```json
{
  "name": "problem_name",
  "description": "Problem description...",
  "public_tests": {...},
  "private_tests": {...},
  "solutions": {
    "language": [...]
  }
}
```

#### Transformed Problem JSON
```json
{
  "problem_info": {
    "name": "...",
    "description": "...",
    "public_tests": {...}
  },
  "test_cases": [...],
  "response": {
    "problem_description": "...",
    "helper_functions": [...],
    "problem_is_suitable": true
  },
  "usage": {
    "total_tokens": 1234
  }
}
```

#### Final Dataset Format
```json
{
  "messages": [
    {"role": "system", "content": "..."},
    {"role": "user", "content": "..."}
  ],
  "answer": {
    "solution": "...",
    "test_cases": [...],
    "function_implementations": [...]
  },
  "problem_id": "..."
}
```

### Helper Function Format

#### YAML Proposal
```yaml
- function_name: parse_input
  function_signature: "def parse_input() -> List[int]:"
  docstring: "Reads and parses input..."
  implementation: |
    def parse_input() -> List[int]:
        ...
```

#### Python Module
```python
"""Helper functions for competitive programming"""

def parse_input() -> List[int]:
    """Reads and parses input..."""
    ...
```

### Execution Flow

1. **Data Preparation**
   - Run `trim_code_contests.py` to filter problems
   - Ensure 10+ Python solutions per problem

2. **Problem Transformation**
   ```bash
   python scripts/transform.py --config configs/o3_helpers_v3.yaml
   ```

3. **Helper Discovery** (Optional)
   ```bash
   ./scripts/run_helper_discovery.sh configs/discover_helpers_gemini.yaml
   ```

4. **Description Augmentation**
   ```bash
   python scripts/augment_problem_descriptions.py \
     --results-dir experiments/run_001/transformed
   ```

5. **Dataset Building**
   ```bash
   python scripts/build_dataset.py \
     --transformed-dir experiments/run_001/transformed \
     --output datasets/my_dataset.hf \
     --variant yes_helpers
   ```

6. **Training Integration**
   ```python
   dataset = prepare("augcc_multiturn_yes_helpers")
   ```

### Cost Analysis

#### Token Usage
- Input: Problem description + solutions (~2-5K tokens)
- Output: Transformed problem + helpers (~1-3K tokens)
- Total per problem: ~3-8K tokens

#### API Costs
- O3: $20/1M tokens (both input/output)
- GPT-4: $10/1M input, $30/1M output
- Gemini: Variable pricing

#### Dataset Costs
- 100 problems: ~$5-20
- 1000 problems: ~$50-200
- Full dataset (5000+): ~$250-1000

### Error Handling

1. **API Failures**: Automatic retries with exponential backoff
2. **Parsing Errors**: Logged and skipped, continues processing
3. **Rate Limits**: Configurable delays and worker limits
4. **Truncated Responses**: Special extraction scripts

### Performance Optimization

1. **Parallel Processing**: `--max-workers` for concurrent API calls
2. **Caching**: Skips already processed problems
3. **Batch Operations**: Efficient dataset transformations
4. **Memory Management**: Streaming for large datasets

### Modal Execution

The `ModalAUGCCExecutor` in `augcc.py` provides:
- Sandboxed Python execution
- 30-second timeout per test
- Automatic import of helper functions
- Test case validation

### Debugging Tips

1. **Check Raw Responses**: Look in `experiments/*/raw_response.txt`
2. **Validate YAML**: Use `yaml.safe_load()` on response content
3. **API Keys**: Ensure `SGP_API_KEY` or `OPENAI_API_KEY` set
4. **Cost Tracking**: Monitor `summary.json` for usage stats
5. **Helper Parsing**: Test with `--format-hint` options

### Extension Points

1. **New Providers**: Inherit from `ModelProvider` class
2. **Custom Variants**: Add to `VARIANT_CONFIGS` in build_dataset.py
3. **Transform Logic**: Modify `transform_example()` in augcc.py
4. **Helper Discovery**: Customize prompts and parsing logic
