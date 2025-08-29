# Helper Discovery Experimentation Guide

## Overview

The AUGCC pipeline now includes a flexible system for discovering general-purpose helper functions using different language models. This guide explains how to experiment with different models and configurations.

## Key Features

### 1. **Multi-Model Support**
- Easily swap between models (o3, GPT-4, Claude, Gemini)
- Each model may require different parameters (e.g., o3 requires temperature=1.0)

### 2. **Flexible Response Parsing**
- Automatic format detection (YAML, JSON, code blocks)
- Manual format hints for problematic responses
- Fallback to pattern matching for unstructured outputs

### 3. **Experiment Tracking**
- Each run creates a separate experiment directory
- Saves prompts, raw responses, and all metadata
- Easy comparison between different configurations

## Quick Experiments

### Experiment 1: Compare Models
```bash
# Run with different models
./scripts/run_helper_discovery.sh --model openai/o3 --num-helpers 20 --experiment o3_20_helpers
./scripts/run_helper_discovery.sh --model openai/gpt-4 --num-helpers 20 --experiment gpt4_20_helpers

# Compare results
diff experiments/o3_20_helpers/helper_library.py experiments/gpt4_20_helpers/helper_library.py
```

### Experiment 2: Vary Helper Count
```bash
# Test different numbers of helpers
for n in 10 20 30 40; do
    ./scripts/run_helper_discovery.sh \
        --model openai/gpt-4 \
        --num-helpers $n \
        --experiment gpt4_${n}_helpers
done
```

### Experiment 3: Temperature Effects
```bash
# Create custom configs with different temperatures
for temp in 0.3 0.5 0.7 0.9; do
    cat > configs/temp_${temp}.yaml << EOF
model: openai/gpt-4
num_helpers: 25
sample_size: 200
temperature: $temp
prompt_style: structured
format_hint: auto
EOF
    ./scripts/run_helper_discovery.sh --config configs/temp_${temp}.yaml
done
```

## Advanced Usage

### Custom Prompts
Edit `create_discovery_prompt()` in `discover_helpers.py` to customize:
- Problem analysis presentation
- Helper categories
- Output format instructions

### New Model Providers
Add to `providers.py`:
```python
class NewModelProvider(Provider):
    def make_api_call(self, prompt: str, model: str, **kwargs) -> Dict[str, Any]:
        # Implement API call
        pass
    
    def get_pricing(self, model: str) -> Dict[str, float]:
        return {"input": X, "output": Y}
```

### Response Format Debugging
If a model's response isn't parsing:
1. Check `experiments/<name>/helper_library.raw_response.txt`
2. Try different `--format-hint` options
3. Add custom parser to `parse_helper_proposals()`

## Workflow for Production

### 1. Experiment Phase
```bash
# Try multiple configurations
./scripts/run_helper_discovery.sh --config configs/discover_helpers_gpt4.yaml
./scripts/run_helper_discovery.sh --config configs/discover_helpers_minimal.yaml
```

### 2. Review and Select
```bash
# Review generated helpers
cat experiments/*/helper_library.json | jq '.helper_names'

# Test quality by inspecting implementations
less experiments/gpt4_helpers/helper_library.py
```

### 3. Integrate Best Results
```bash
# Copy best helper library to production
cp experiments/best_experiment/helper_library.py library/production_helpers.py

# Use in dataset generation
python scripts/build_dataset.py \
    --helper-library library/production_helpers.py \
    ...
```

## Configuration Reference

### YAML Config Fields
```yaml
model: "openai/gpt-4"       # Model to use
num_helpers: 25             # Number of helpers to generate
sample_size: 200            # Problems to analyze
temperature: 0.7            # Model temperature (0.0-1.0)
prompt_style: "structured"  # "structured" or "json"
format_hint: "auto"         # "auto", "yaml", "json", "code"
max_tokens: 4000           # Max response tokens
```

### Environment Variables
```bash
export SCALE_API_KEY="your-key"
export SCALE_ACCOUNT_ID="your-account-id"
```

## Tips for Best Results

1. **Start Small**: Test with 10-15 helpers first
2. **Use Lower Temperature**: 0.3-0.5 for consistency
3. **Larger Sample Size**: 200+ problems for better coverage
4. **Review Raw Responses**: Check what the model actually generated
5. **Iterate on Prompts**: Adjust categories based on your dataset

## Common Issues

### Issue: Model returns empty response
- Solution: Increase `max_tokens`
- Solution: Simplify prompt or reduce `num_helpers`

### Issue: Parsing fails
- Solution: Check raw response format
- Solution: Try different `format_hint`
- Solution: Add custom parser for that model

### Issue: Poor quality helpers
- Solution: Improve problem sampling
- Solution: Adjust prompt categories
- Solution: Try different model or temperature

## Example Analysis Script
```bash
#!/bin/bash
# Compare helper libraries across experiments

echo "Helper Function Analysis"
echo "======================="

for exp in experiments/*/; do
    if [ -f "$exp/helper_library.json" ]; then
        name=$(basename "$exp")
        count=$(jq '.num_helpers_generated' "$exp/helper_library.json")
        model=$(jq -r '.model' "$exp/helper_library.json")
        echo "$name: $count helpers using $model"
    fi
done
```
