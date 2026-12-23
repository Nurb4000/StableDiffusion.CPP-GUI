import os
import subprocess
import random
from datetime import datetime
from flask import Flask, render_template, request, send_file, jsonify, after_this_request
from PIL import Image
import io
import base64
import tempfile
import shutil

app = Flask(__name__)

REFIMAGES_DIR = './refimages'
GENERIC_MODELS_DIR = './models/GenericDiffusion'

os.makedirs('output', exist_ok=True)
os.makedirs(REFIMAGES_DIR, exist_ok=True)
os.makedirs(GENERIC_MODELS_DIR, exist_ok=True)

# Configuration for non-generic/special models.
# Generic/stock diffusion models are discovered automatically from GENERIC_MODELS_DIR.
MODEL_CONFIGS = {
    "z Image Turbo": {
        "command": "./bin/sd-cli",
        "args": [
            "--diffusion-model", "./models/z_image_turbo-Q8_0.gguf",
            "--llm", "./models/qwen_3_4b-Q8_0.gguf",
            "-H", "{height}",
            "-W", "{width}",
            "--vae", "./models/ae.safetensors",
            "--vae-conv-direct",
            "--sampling-method", "euler",
            "--scheduler", "smoothstep",
            "--steps", "{steps}",
            "--cfg-scale", "1",
            "-p", "{prompt}",
            "-s", "{seed}"
        ]
    },
    "Qwen Image": {
        "command": "./bin/sd-cli",
        "args": [
            "--diffusion-model", "./models/Qwen_Image-Q6_K.gguf",
            "--llm", "./models/Qwen2.5-VL-7B-Instruct-Q8_0.gguf",
            "--vae", "./models/qwen_image_vae.safetensors",
            "-H", "{height}",
            "-W", "{width}",
            "--sampling-method", "euler",
            "--flow-shift", "3",
            "--steps", "{steps}",
            "--cfg-scale", "2.5",
            "-p", "{prompt}",
            "-s", "{seed}"
        ]
    }
}


def get_generic_model_configs():
    """Scan GENERIC_MODELS_DIR for stock diffusion models and build standard configs."""
    configs = {}
    allowed_exts = {'.safetensors', '.ckpt', '.gguf', '.pth', '.bin'}
    try:
        if os.path.exists(GENERIC_MODELS_DIR) and os.path.isdir(GENERIC_MODELS_DIR):
            for f in sorted(os.listdir(GENERIC_MODELS_DIR)):
                if f.startswith('.'):
                    continue
                full_path = os.path.join(GENERIC_MODELS_DIR, f)
                if not os.path.isfile(full_path):
                    continue
                ext = os.path.splitext(f)[1].lower()
                if ext not in allowed_exts:
                    continue
                name = os.path.splitext(f)[0]
                # Avoid clobbering explicitly configured special models
                if name in configs or name in MODEL_CONFIGS:
                    base = name
                    i = 2
                    while name in configs or name in MODEL_CONFIGS:
                        name = f"{base} ({i})"
                        i += 1
                configs[name] = {
                    "command": "./bin/sd-cli",
                    "args": [
                        "-m", full_path,
                        "-p", "{prompt}",
                        "-H", "{height}",
                        "-W", "{width}",
                        "--sampling-method", "dpm++2m",
                        "--scheduler", "karras",
                        "--steps", "{steps}",
                        "-s", "{seed}"
                    ]
                }
    except Exception as e:
        print(f"Error scanning generic models directory: {e}")
    return configs


def get_all_models():
    """Return special models plus auto-discovered generic models."""
    models = dict(MODEL_CONFIGS)
    models.update(get_generic_model_configs())
    return models

def get_loras():
    lora_dir = "./loras"
    loras = []
    try:
        if os.path.exists(lora_dir) and os.path.isdir(lora_dir):
            for f in os.listdir(lora_dir):
                if os.path.isfile(os.path.join(lora_dir, f)):
                    # Remove extension
                    name = os.path.splitext(f)[0]
                    loras.append(name)
    except Exception as e:
        print(f"Error scanning loras directory: {e}")
    return sorted(loras)

def generate_filename(seed=None):
    if seed is None:
        seed = random.randint(0, 2**32 - 1)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"sd_{timestamp}_{seed}"

def clean_temp_files(files):
    for file in files:
        try:
            if file and os.path.exists(file):
                os.remove(file)
        except Exception as e:
            print(f"Error deleting file {file}: {e}")

def clean_previous_images():
    """Removes all output files except the current one being generated"""
    output_dir = "output"
    if not os.path.exists(output_dir):
        return
    
    # Get all output files
    files = [f for f in os.listdir(output_dir) if f.endswith(('.png', '.txt'))]
    
    # Remove all except the current generation
    for file in files:
        # Skip files that match the current generation pattern
        if file.startswith("sd_") and file.endswith(".png") or file.endswith(".txt"):
            continue
        try:
            os.remove(os.path.join(output_dir, file))
        except Exception as e:
            print(f"Error removing previous file {file}: {e}")

def clean_ref_images():
    """Remove all files in the refimages directory"""
    if not os.path.exists(REFIMAGES_DIR):
        return
    for f in os.listdir(REFIMAGES_DIR):
        try:
            os.remove(os.path.join(REFIMAGES_DIR, f))
        except Exception as e:
            print(f"Error removing ref image {f}: {e}")

@app.route('/')
def index():
    return render_template('index.html',
                          models=list(get_all_models().keys()),
                          loras=get_loras())

@app.route('/upload-ref', methods=['POST'])
def upload_ref():
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    os.makedirs(REFIMAGES_DIR, exist_ok=True)
    clean_ref_images()
    filename = f"ref_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
    filepath = os.path.join(REFIMAGES_DIR, filename)
    file.save(filepath)

    return jsonify({'filename': filename})

@app.route('/generate', methods=['POST'])
def generate():
    # Clean up previous generations before creating new ones
    clean_previous_images()

    # Get form data
    data = request.json
    prompt = data.get('prompt', '')
    height = data.get('height', 768)
    width = data.get('width', 1024)
    steps = data.get('steps', 10)
    seed = data.get('seed')
    use_random_seed = data.get('useRandomSeed', True)
    filename = data.get('filename', '')
    model = data.get('model', '')
    lora_file = data.get('lora', '')
    use_ref_image = data.get('useRefImage', False)
    ref_image = data.get('refImage', '')
    ref_strength = data.get('refStrength', 0.5)

    # Generate random seed if needed
    if use_random_seed or not seed:
        seed = random.randint(0, 2**32 - 1)
    else:
        try:
            seed = int(seed)
        except ValueError:
            return jsonify({'error': 'Seed must be an integer'}), 400

    # Generate filename if needed
    if not filename:
        filename = generate_filename(seed)
    base_filename = os.path.join('output', filename)

    # Create output directory if it doesn't exist
    os.makedirs('output', exist_ok=True)

    # Get model config (special + auto-discovered generic models)
    all_models = get_all_models()
    if not model:
        if not all_models:
            return jsonify({'error': 'No models available'}), 400
        model = next(iter(all_models.keys()))
    if model not in all_models:
        return jsonify({'error': 'Invalid model selected'}), 400

    config = all_models[model]
    command = [config['command']]
    
    # Add lora model directory if lora file is selected
    if lora_file:
        command.extend(['--lora-model-dir', './loras'])

    # Format prompt with lora if selected
    formatted_prompt = f"{prompt} <lora:{lora_file}:1>" if lora_file else prompt

    # Build command arguments
    args = [arg.format(
        prompt=formatted_prompt,
        height=height,
        width=width,
        steps=steps,
        seed=seed
    ) for arg in config['args']]

    command.extend(args)

    # Add ref image arguments if enabled
    if use_ref_image and ref_image:
        ref_path = os.path.join(REFIMAGES_DIR, ref_image)
        command.extend(['-i', ref_path, '--strength', str(ref_strength)])

    # Add output file
    output_image = f"{base_filename}.png"
    command.extend(['-o', output_image])
    
    # Run the command
    try:
        print("Running command:", " ".join(command))
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True
        )
        
        # Read and resize image for display
        img = Image.open(output_image)
        display_size = (512, 512)
        img.thumbnail(display_size, Image.LANCZOS)
        
        # Convert to base64 for display
        buffered = io.BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode('utf-8')
        
        # Save parameters
        params = {
            'prompt': formatted_prompt,
            'height': height,
            'width': width,
            'steps': steps,
            'seed': seed,
            'model': model,
            'lora': lora_file if lora_file else "None",
            'refImage': ref_image if use_ref_image else "",
            'refStrength': ref_strength if use_ref_image else "",
            'filename': filename,
            'command': ' '.join(command)
        }
        
        with open(f"{base_filename}.txt", 'w') as f:
            for key, value in params.items():
                if key != 'command':
                    f.write(f"{key}: {value}\n")
            f.write(f"\nFull command:\n{params['command']}")
        
        return jsonify({
            'image': f"data:image/png;base64,{img_str}",
            'filename': filename,
            'seed': seed,
            'refImage': ref_image if use_ref_image else ""
        })
    except subprocess.CalledProcessError as e:
        return jsonify({'error': f"Generation failed: {e.stderr}"}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/download/<filename>')
def download(filename):
    base_path = os.path.join('output', filename)
    image_path = f"{base_path}.png"
    text_path = f"{base_path}.txt"
    ref_image = request.args.get('ref', '')

    @after_this_request
    def remove_files(response):
        try:
            files_to_clean = [image_path, text_path]
            if ref_image:
                files_to_clean.append(os.path.join(REFIMAGES_DIR, ref_image))
            clean_temp_files(files_to_clean)
        except Exception as e:
            print(f"Error removing files: {e}")
        return response

    # Create zip file
    import zipfile
    from io import BytesIO

    memory_file = BytesIO()
    with zipfile.ZipFile(memory_file, 'w') as zf:
        if os.path.exists(image_path):
            zf.write(image_path, f"{filename}.png")
        if os.path.exists(text_path):
            zf.write(text_path, f"{filename}.txt")
        if ref_image:
            ref_path = os.path.join(REFIMAGES_DIR, ref_image)
            if os.path.exists(ref_path):
                zf.write(ref_path, ref_image)

    memory_file.seek(0)

    # Use attachment_filename for older Flask versions
    # Use download_filename for Flask versions 2.0+
    return send_file(
        memory_file,
        mimetype='application/zip',
        as_attachment=True,
        download_name=f"{filename}.zip"
    )

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=5000)
