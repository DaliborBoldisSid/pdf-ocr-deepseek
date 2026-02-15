# PDF OCR with DeepSeek

A minimal PDF OCR extraction tool using DeepSeek-OCR API for Serbian/Croatian multilingual text.

## Features

- Extract text from PDF files with Cyrillic/Latin/Greek support
- Automatic page-by-page processing with retry logic
- Simple web interface with real-time progress tracking
- Page-numbered output format for easy navigation
- Docker-based deployment for easy setup

## Prerequisites

**Hardware Requirements:**

- NVIDIA GPU with 10GB+ VRAM (tested on RTX 3080)
- 32GB+ system RAM recommended
- Docker Desktop with WSL2 (Windows) or Docker Engine (Linux)

**Software Requirements:**

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) with WSL2 integration (Windows)
2. Install [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)
3. Install [Hugging Face CLI](https://huggingface.co/docs/huggingface_hub/guides/cli):
   ```bash
   pip install huggingface_hub
   ```

## Setup

### Step 1: Download DeepSeek-OCR Model

The model is ~9GB and must be downloaded before first run:

```bash
cd DeekSeek-OCR---Dockerized-API
mkdir -p models
huggingface-cli download deepseek-ai/DeepSeek-OCR --local-dir models/deepseek-ai/DeepSeek-OCR
```

**Alternative (using git):**

```bash
cd DeekSeek-OCR---Dockerized-API
git clone https://huggingface.co/deepseek-ai/DeepSeek-OCR models/deepseek-ai/DeepSeek-OCR
```

### Step 2: Build and Start Services

```bash
docker-compose up --build
```

### Step 3: Wait for Initialization

First startup takes 2-3 minutes for model loading. Watch the logs:

```bash
docker-compose logs -f deepseek-ocr
```

Look for: `"Model initialization complete!"`

## Usage

1. Open http://localhost:5000 in your browser
2. Upload PDF file (drag & drop or click to browse)
3. Wait for processing (~3-5 seconds per page with GPU)
4. Download the generated TXT file with page markers

## Output Format

The generated TXT file includes page markers:

```
<<<PAGE_1_START>>>
[Extracted text from page 1]
<<<PAGE_1_END>>>

<<<PAGE_2_START>>>
[Extracted text from page 2]
<<<PAGE_2_END>>>
```

## Technical Details

- **OCR Model**: DeepSeek-OCR (9GB) with vLLM backend
- **Frontend**: Flask web app with vanilla JavaScript
- **API**: FastAPI service handling PDF → images → OCR
- **Retry Logic**: Up to 2 retries per page if text < 10 characters
- **Processing**: Batch PDF processing via `/ocr/pdf` endpoint

## Ports

- **Flask App**: http://localhost:5000 (Web UI)
- **DeepSeek API**: http://localhost:8000 (Internal)

## Volumes

- `./uploads` - Temporary PDF uploads (Flask app)
- `./outputs` - Generated TXT files (Flask app)
- `./DeekSeek-OCR---Dockerized-API/models` - DeepSeek-OCR model weights (9GB)

## Troubleshooting

**"No such file or directory: models/deepseek-ai/DeepSeek-OCR"**:

- You forgot to download the model first (see Step 1 above)
- Run the `huggingface-cli download` command in the DeekSeek-OCR---Dockerized-API folder

**Healthcheck failing / Container unhealthy**:

```bash
docker-compose down
docker-compose up --build
```

Model loading takes 2-3 minutes on first startup. Check logs:

```bash
docker-compose logs -f deepseek-ocr
```

**GPU not detected**:

```bash
# Verify GPU access
docker run --rm --gpus all nvidia/cuda:11.8.0-base-ubuntu22.04 nvidia-smi

# Check DeepSeek container logs
docker-compose logs deepseek-ocr | grep -i "cuda\|gpu"
```

**Out of VRAM (10GB GPU)**:
Edit `docker-compose.yml` and reduce concurrency:

```yaml
environment:
  - MAX_CONCURRENCY=3  # Lower from 5
  - GPU_MEMORY_UTILIZATION=0.75  # Lower from 0.85
```

**API timeout errors**:
Large PDFs (50+ pages) may need longer timeouts. Edit `app.py`:

```python
timeout=900  # Increase from 600 (10 min)
```

## Limitations

- Single PDF processing at a time (no concurrent jobs)
- No authentication or multi-user support
- TXT output only (no PDF/DOCX export)
- Processing time: ~3-5 seconds per page (GPU) or ~15-20 seconds (CPU)
- Model size: 9GB (requires download before first use)

## Performance Tips

With your RTX 3080 (10GB):

- Optimal concurrency: 3-5 pages
- Expected speed: 3-5 seconds per page
- Max PDF size: ~100 pages recommended

To process larger PDFs, split them first or increase timeout values.

## Stopping the Application

```bash
docker-compose down
```

**Note**: Model weights in `DeekSeek-OCR---Dockerized-API/models/` are preserved (9GB). Only delete if you need to free disk space.
