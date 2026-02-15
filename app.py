import os
import requests
import time
import fitz
import io
from PIL import Image
from flask import Flask, render_template, request, jsonify, send_file

app = Flask(__name__)

DEEPSEEK_API_URL = os.getenv('DEEPSEEK_API_URL', 'http://deepseek-ocr:8000')
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
MAX_RETRIES = 3
MIN_TEXT_LENGTH = 10
MAX_REPEATED_CHARS = 50

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

processing_status = {}
PDF_DPI = 300


def pdf_to_images(pdf_path, dpi=300):
    """Convert PDF to high-quality images"""
    images = []
    pdf_doc = fitz.open(pdf_path)
    zoom = dpi / 72.0
    matrix = fitz.Matrix(zoom, zoom)

    for page_num in range(pdf_doc.page_count):
        page = pdf_doc[page_num]
        pixmap = page.get_pixmap(matrix=matrix, alpha=False)
        img_data = pixmap.tobytes("png")
        img = Image.open(io.BytesIO(img_data))
        images.append(img)

    pdf_doc.close()
    return images


def is_text_corrupted(text):
    """Detect if OCR output is corrupted with repetition or hallucination patterns"""
    if not text or len(text) < 50:
        return False

    # Check for excessive consecutive character repetition
    max_consecutive = 0
    current_char = None
    current_count = 0

    for char in text:
        if char == current_char:
            current_count += 1
            max_consecutive = max(max_consecutive, current_count)
        else:
            current_char = char
            current_count = 1

    if max_consecutive > MAX_REPEATED_CHARS:
        return True

    # Check for single character dominance
    char_counts = {}
    for char in text:
        if char not in [' ', '\n', '\t']:
            char_counts[char] = char_counts.get(char, 0) + 1

    if char_counts:
        max_char_ratio = max(char_counts.values()) / len(text)
        if max_char_ratio > 0.3:
            return True

    # Detect hallucination patterns (model generating instructions instead of content)
    hallucination_phrases = [
        'Do not add or remove',
        'Do not change the',
        'Do not translate',
        'Do not add any',
        'Do not remove any',
    ]
    phrase_count = sum(1 for phrase in hallucination_phrases if phrase in text)
    if phrase_count >= 3:
        return True

    # Check for repeated phrases (same phrase appearing many times)
    words = text.split()
    if len(words) > 20:
        # Check for repeated 4-word sequences
        sequences = [' '.join(words[i:i+4]) for i in range(len(words)-3)]
        sequence_counts = {}
        for seq in sequences:
            sequence_counts[seq] = sequence_counts.get(seq, 0) + 1
        max_seq_count = max(sequence_counts.values()) if sequence_counts else 0
        if max_seq_count > 10:
            return True

    return False


def check_api_health():
    """Check if DeepSeek API is ready"""
    print("Checking DeepSeek API health...")
    try:
        response = requests.get(f"{DEEPSEEK_API_URL}/health", timeout=10)
        health = response.json()
        print(f"API Status: {health}")
        if health.get('model_loaded'):
            print("DeepSeek-OCR API is ready!")
            return True
        return False
    except Exception as e:
        print(f"API health check failed: {e}")
        return False


def process_single_page(image, prompt='<image>\nConvert the document to markdown.', retry_count=0):
    """Process a single page image with retry logic and corruption detection"""
    last_text = None
    last_corrupted = False

    for attempt in range(retry_count + 1):
        try:
            if attempt > 0:
                print(f"Retry attempt {attempt}/{retry_count}")
                time.sleep(2)

            img_byte_arr = io.BytesIO()
            image.save(img_byte_arr, format='PNG')
            img_byte_arr.seek(0)

            files = {'file': ('page.png', img_byte_arr, 'image/png')}
            data = {'prompt': prompt}

            response = requests.post(
                f"{DEEPSEEK_API_URL}/ocr/image",
                files=files,
                data=data,
                timeout=120
            )

            result = response.json()

            if result.get('success'):
                text = result.get('result', '').strip()

                if is_text_corrupted(text):
                    last_text = text
                    last_corrupted = True
                    if attempt < retry_count:
                        print(
                            f"Corrupted output detected (repeated characters), retrying...")
                        continue
                    else:
                        print(
                            f"Max retries reached, returning corrupted text with warning")
                        return text, "corrupted"

                if len(text) >= MIN_TEXT_LENGTH:
                    return text, None
                elif attempt < retry_count:
                    print(f"Text too short ({len(text)} chars), retrying...")
                    continue
                else:
                    print(
                        f"Text too short on final attempt ({len(text)} chars), returning anyway")
                    return text, None

            if attempt >= retry_count:
                return None, result.get('error', 'Unknown error')

        except Exception as e:
            if attempt >= retry_count:
                return None, str(e)
            print(f"Error: {e}, retrying...")

    if last_text and last_corrupted:
        return last_text, "corrupted"

    return None, "Max retries exceeded"


def process_pdf(pdf_path, job_id):
    """Process PDF page by page with real-time progress updates"""
    try:
        print(f"[Job {job_id}] Converting PDF to images at {PDF_DPI} DPI...")
        images = pdf_to_images(pdf_path, dpi=PDF_DPI)
        total_pages = len(images)

        processing_status[job_id] = {
            'status': 'processing',
            'current_page': 0,
            'total_pages': total_pages,
            'message': f'Converted PDF to {total_pages} images, starting OCR...'
        }

        print(f"[Job {job_id}] Processing {total_pages} pages...")

        output_text = []
        # Use simple, direct prompts that DeepSeek-OCR understands well
        # Avoid negative instructions ("Do not...") as they cause hallucinations
        prompt = '<image>\nConvert the document to markdown.'

        for page_num, image in enumerate(images, start=1):
            processing_status[job_id]['current_page'] = page_num
            processing_status[job_id]['message'] = f'Processing page {page_num}/{total_pages}...'

            print(f"[Job {job_id}] Processing page {page_num}/{total_pages}")

            text, error = process_single_page(
                image, prompt, retry_count=MAX_RETRIES)

            if text is not None:
                if error == "corrupted":
                    page_content = f"<<<PAGE_{page_num}_START>>>\n[WARNING: OCR output may contain corrupted/repeated characters]\n\n{text}\n<<<PAGE_{page_num}_END>>>"
                    print(
                        f"[Job {job_id}] Page {page_num} completed with corruption warning ({len(text)} chars)")
                else:
                    page_content = f"<<<PAGE_{page_num}_START>>>\n{text}\n<<<PAGE_{page_num}_END>>>"
                    print(
                        f"[Job {job_id}] Page {page_num} completed ({len(text)} chars)")
            else:
                page_content = f"<<<PAGE_{page_num}_START>>>\n[OCR FAILED: {error}]\n<<<PAGE_{page_num}_END>>>"
                print(f"[Job {job_id}] Page {page_num} failed: {error}")

            output_text.append(page_content)

        final_text = "\n\n".join(output_text)

        output_filename = f"output_{job_id}.txt"
        output_path = os.path.join(OUTPUT_FOLDER, output_filename)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(final_text)

        processing_status[job_id] = {
            'status': 'completed',
            'current_page': total_pages,
            'total_pages': total_pages,
            'message': 'Processing complete!',
            'output_file': output_filename
        }

        print(
            f"[Job {job_id}] Completed successfully! Output saved to {output_filename}")

    except Exception as e:
        processing_status[job_id] = {
            'status': 'error',
            'message': f'Error: {str(e)}'
        }
        print(f"[Job {job_id}] Failed with error: {e}")


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'Only PDF files are allowed'}), 400

    job_id = str(int(time.time() * 1000))

    pdf_path = os.path.join(UPLOAD_FOLDER, f"{job_id}.pdf")
    file.save(pdf_path)

    import threading
    thread = threading.Thread(target=process_pdf, args=(pdf_path, job_id))
    thread.start()

    return jsonify({'job_id': job_id})


@app.route('/status/<job_id>')
def get_status(job_id):
    status = processing_status.get(
        job_id, {'status': 'unknown', 'message': 'Job not found'})
    return jsonify(status)


@app.route('/download/<filename>')
def download_file(filename):
    file_path = os.path.join(OUTPUT_FOLDER, filename)
    if os.path.exists(file_path):
        return send_file(file_path, as_attachment=True, download_name=filename)
    return jsonify({'error': 'File not found'}), 404


if __name__ == '__main__':
    print("Starting Flask application...")
    time.sleep(10)
    check_api_health()
    print("Application ready at http://localhost:5000")
    app.run(host='0.0.0.0', port=5000, debug=False)
