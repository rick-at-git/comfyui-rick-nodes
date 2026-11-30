# ComfyUI-Rick-Nodes (End-to-End Media Encryption)

A custom node suite for **ComfyUI** designed for end-to-end media encryption. Using a hybrid **AES-256-GCM + RSA-2048 (OAEP-SHA256)** encryption scheme, your generated images, videos, and audio are **encoded and encrypted entirely in memory**—ensuring plaintext data never touches the disk. Outputs are saved securely as `.enc` files, making this ideal for protecting privacy and creative assets on cloud servers, rented GPU instances, or shared environments.

---

## ✨ Key Features

* **Hybrid Cryptography**: Generates a fresh random `AES-256` key and `12-byte Nonce` for every file to perform high-speed authenticated encryption, then wraps the AES key using your `RSA-2048` public key.
* **Zero Plaintext Disk Writes**: Images (including ComfyUI workflow metadata), videos, and audio are encoded in memory buffers (`BytesIO`), encrypted immediately, and explicitly dereferenced after saving—leaving zero plaintext residue on the filesystem.
* **Filename Obfuscation**: The original filename and true extension (e.g., `.png`, `.mp4`, `.flac`) are embedded inside the encrypted payload header. External observers only see `.enc` files, while decryption automatically restores original filenames and formats.
* **No Frontend Preview Leaks**: Save nodes omit UI preview payloads to prevent sensitive outputs from appearing in the web interface or browser cache.

---

## 📦 Installation

1. Navigate to your ComfyUI `custom_nodes` directory:
   ```bash
   cd ComfyUI/custom_nodes/
   ```
2. Clone this repository (replace with your actual repository URL):
   ```bash
   git clone https://github.com/rick-at-git/comfyui-rick-nodes
   ```
3. Enter the cloned directory and install dependencies using your ComfyUI Python environment:
   ```bash
   cd comfyui-rick-nodes
   pip install -r requirements.txt
   ```
   *(Note: If you use ComfyUI Portable on Windows, run `..\..\..\python_embeded\python.exe -m pip install -r requirements.txt` instead.)*
4. Restart ComfyUI.

---

## 🔑 Step 1: Generate an RSA Key Pair

Before using the encryption nodes, generate an RSA key pair (`public_key.pem` and `private_key.pem`) on your local machine using the built-in helper function:

```python
# Run inside custom_nodes/comfyui-rick-nodes or adjust the import path accordingly
from nodes import make_AES_256_GCM_keys

# Generates public_key.pem and private_key.pem in the target directory
make_AES_256_GCM_keys("./keys")
```

### Key Placement
* **Public Key (`public_key.pem`)**: Upload and place this inside ComfyUI's **`input/`** directory (safe to store on cloud/remote servers).
* **Private Key (`private_key.pem`)**: **Keep this strictly on your local machine.** Never upload it to a cloud generation server. Only place it in the `output/` folder when decrypting locally (or use the standalone offline script below).

---

## 🧩 Nodes Overview

All nodes can be found under the **`comfyui-rick-nodes`** (and `audio`) categories in the ComfyUI node menu:

### 1. Encrypt and save image (`MySaveEncryptedImage`)
Encodes generated images (with workflow metadata) as PNG in memory and saves them as `.enc` files.
* **Inputs**:
  * `images`: Image tensor batch to save.
  * `filename_prefix`: Output filename prefix (supports ComfyUI formatting tokens like `%date:yyyy-MM-dd%`).
  * `public_key_path`: Path to `public_key.pem` relative to ComfyUI's `input/` directory (default: `public_key.pem`).
* **Outputs**: Passes through `images` for downstream chaining.

### 2. Encrypt and save video (`MySaveEncryptedVideo`)
Encodes video streams in an in-memory buffer and saves them as `.enc` files.
* **Inputs**:
  * `video`: Video object to save.
  * `filename_prefix`: Output filename prefix.
  * `format`: Container format (`auto`, `mp4`, `mkv`, `webm`, `mov`).
  * `codec`: Video codec (`auto`, `h264`, `av1`, `prores`).
  * `public_key_path`: Path to `public_key.pem` relative to ComfyUI's `input/` directory (default: `public_key.pem`).
* **Outputs**: Passes through `video`.

### 3. Encrypt and save audio (`MySaveEncryptedAudio`)
Encodes audio in memory via PyAV (`av`, avoiding `torchcodec` dependencies) and saves it as `.enc`.
* **Inputs**:
  * `audio`: Audio dictionary (`waveform` and `sample_rate`) to save.
  * `filename_prefix`: Output filename prefix.
  * `public_key_path`: Path to `public_key.pem` relative to ComfyUI's `input/` directory (default: `public_key.pem`).
  * `format`: Audio format prior to encryption (`flac`, `mp3`, `opus`).
  * `quality`: Bitrate/quality preset (`V0`, `64k` – `320k`; ignored for lossless `flac`).
* **Outputs**: Passes through `audio`.

### 4. Decrypt all enc files in output folder (`MyDecryptAllEnc`)
Batch-decrypts all `.enc` files located in the root of ComfyUI's `output/` directory.
* **Inputs**:
  * `private_key_path`: Path to `private_key.pem` relative to ComfyUI's `output/` directory (default: `private_key.pem`).
  * `wait_for` *(optional)*: Wildcard (`*`) input to enforce execution order at the end of a workflow.

---

## 💻 Local Offline Decryption (Recommended)

For maximum security, download your `.enc` files from the cloud server to your local machine and decrypt them offline using Python so your private key never leaves your local environment:

```python
from nodes import decrypt_all_enc_with_private_key

# Point to your local private key and the folder containing downloaded .enc files
decrypt_all_enc_with_private_key(
    private_key_path="path/to/your/private_key.pem",
    output_dir="path/to/downloaded_enc_files"
)
```

---

## 🔒 Binary File Format Specification

Each `.enc` file follows this binary layout:

```text
+-----------------------------------+-----------------------------------+--------------+-----------------------------------+

| Encrypted Key Length (4B, Big-End)| RSA-OAEP Encrypted AES-256 Key    | Nonce (12 B) | AES-256-GCM Encrypted Payload     |
+-----------------------------------+-----------------------------------+--------------+-----------------------------------+
```
The decrypted **Payload** consists of: `[JSON Header Length (4 bytes)] + [{"filename": "original_name.ext"}] + [Raw Media Bytes]`.

---

## ⚠️ Important Notes

1. **Irrecoverable Data Without Private Key**: Standard asymmetric/symmetric cryptography is used. If you lose `private_key.pem`, encrypted `.enc` files cannot be recovered.
2. **Directory Scope**: For path-traversal security, `public_key_path` must reside inside ComfyUI's `input/` folder. `DecryptAllEnc` scans only the top-level `output/` directory (`*.enc`) and does not recurse into subdirectories.


README.MD is generated by AI.