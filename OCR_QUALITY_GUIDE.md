# DeepSeek OCR Quality Optimization Guide

## Current Configuration

### Image Resolution

- **PDF DPI**: 200 (configured in both `app.py` and `start_server.py`)
- **Processing Mode**: Gundam mode (optimized for documents)
- **Base Size**: 1024
- **Image Size**: 640
- **Crop Mode**: Enabled
- **Max Crops**: 6 (range: 2-9)

### Processing Settings

- **Max Concurrency**: 100
- **GPU Memory Utilization**: 0.9 (90%)
- **Max Model Length**: 8192 tokens
- **Temperature**: 0.0 (deterministic)

## Recommendations to Improve OCR Quality

### 1. Increase Image Resolution (DPI)

**Current**: 200 DPI  
**Recommended**: 300-400 DPI for high-quality OCR

**How to change**:

- Edit `app.py` line 21: Change `PDF_DPI = 200` to `PDF_DPI = 300` or `PDF_DPI = 400`

**Trade-offs**:

- ✅ Better text recognition, especially for small fonts
- ✅ More accurate character recognition
- ❌ Larger image sizes (3-4x more memory per page)
- ❌ Slower processing (~1.5-2x longer per page)
- ❌ Higher GPU memory usage

### 2. Adjust Processing Mode

**Current**: Gundam mode (BASE_SIZE=1024, IMAGE_SIZE=640, CROP_MODE=True)

**Available modes** (edit `custom_config.py` lines 12-16):

```python
# Tiny - Fastest, lowest quality
BASE_SIZE = 512
IMAGE_SIZE = 512
CROP_MODE = False

# Small - Fast, moderate quality
BASE_SIZE = 640
IMAGE_SIZE = 640
CROP_MODE = False

# Base - Balanced
BASE_SIZE = 1024
IMAGE_SIZE = 1024
CROP_MODE = False

# Large - Best quality, slowest
BASE_SIZE = 1280
IMAGE_SIZE = 1280
CROP_MODE = False

# Gundam - CURRENT (crop-based, good for documents)
BASE_SIZE = 1024
IMAGE_SIZE = 640
CROP_MODE = True
```

**Recommendation**: Try **Large mode** for maximum quality:

```python
BASE_SIZE = 1280
IMAGE_SIZE = 1280
CROP_MODE = False
MAX_CROPS = 6  # Not used when CROP_MODE = False
```

### 3. Increase Maximum Crops

**Current**: `MAX_CROPS = 6`  
**Recommended**: `MAX_CROPS = 9` (if using Gundam/crop mode)

Edit `custom_config.py` line 16:

```python
MAX_CROPS = 9
```

**Note**: Only applicable when `CROP_MODE = True`. Higher crops = better detail but more GPU memory.

### 4. Optimize Prompt for Better Results

**Current**: `'<image>\nFree OCR.'` (no layout preservation)

**Available prompts** (see `custom_config.py` lines 33-43):

```python
# For documents with layout (RECOMMENDED for books/papers)
'<image>\n<|grounding|>Convert the document to markdown.'

# For general OCR with layout details
'<image>\n<|grounding|>OCR this image.'

# For plain text only (current)
'<image>\nFree OCR.'

# For figures and diagrams
'<image>\nParse the figure.'

# For detailed image description
'<image>\nDescribe this image in detail.'
```

**Recommendation**: Use markdown conversion for better structure:

```python
# In app.py line 117, change:
prompt = '<image>\n<|grounding|>Convert the document to markdown.'
```

### 5. Adjust GPU Memory Settings

**Current**: `gpu_memory_utilization = 0.9`

For better quality with larger images, you may need to reduce concurrency:

Edit `start_server.py` line 96:

```python
max_num_seqs=10,  # Reduce from 100 to 10 for higher quality
gpu_memory_utilization=0.95,  # Increase to 95%
```

### 6. Increase Model Context Length

**Current**: `max_model_len = 8192`

For very detailed documents:

```python
max_model_len = 16384  # Double the context
```

Edit `start_server.py` line 93.

## Recommended Configuration for Maximum Quality

### Step 1: Edit `app.py`

```python
PDF_DPI = 300  # Line 21
prompt = '<image>\n<|grounding|>Convert the document to markdown.'  # Line 117
```

### Step 2: Edit `custom_config.py`

```python
BASE_SIZE = 1280
IMAGE_SIZE = 1280
CROP_MODE = False
MAX_CROPS = 6  # Ignored when CROP_MODE = False
MAX_CONCURRENCY = 10  # Reduced for quality
```

### Step 3: Edit `start_server.py`

```python
# Line 93-96
max_model_len=16384,
max_num_seqs=10,
gpu_memory_utilization=0.95,
```

## Performance vs Quality Trade-off Matrix

| Configuration           | Quality    | Speed      | GPU Memory | Best For        |
| ----------------------- | ---------- | ---------- | ---------- | --------------- |
| Tiny (512px, 150 DPI)   | ⭐         | ⭐⭐⭐⭐⭐ | Low        | Quick drafts    |
| Small (640px, 200 DPI)  | ⭐⭐       | ⭐⭐⭐⭐   | Low        | Standard docs   |
| **Current** (Gundam)    | ⭐⭐⭐     | ⭐⭐⭐     | Medium     | General use     |
| Base (1024px, 300 DPI)  | ⭐⭐⭐⭐   | ⭐⭐       | Medium     | High quality    |
| Large (1280px, 400 DPI) | ⭐⭐⭐⭐⭐ | ⭐         | High       | Maximum quality |

## Testing Quality Changes

After making changes:

1. **Rebuild Docker container** (if changing `custom_config.py` or `start_server.py`):

   ```bash
   docker-compose down
   docker-compose build
   docker-compose up
   ```

2. **Restart Flask app** (if only changing `app.py`):

   ```bash
   docker-compose restart web
   ```

3. **Test with sample page** to verify quality improvement

4. **Monitor GPU memory** during processing:
   ```bash
   docker exec -it deepseek-ocr-api nvidia-smi
   ```

## Expected Results

### Current Setup (200 DPI, Gundam mode)

- Processing speed: ~5-6 seconds/page
- Quality: Good for standard documents
- GPU memory: ~8-10 GB

### Recommended Setup (300 DPI, Large mode, Markdown prompt)

- Processing speed: ~10-15 seconds/page
- Quality: Excellent for detailed documents
- GPU memory: ~12-16 GB
- Better preservation of formatting and structure
