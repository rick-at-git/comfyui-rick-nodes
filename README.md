# ComfyUI-Rick-Nodes

A custom node pack for ComfyUI designed to protect your generated images and videos using hybrid encryption (**AES-256-GCM + RSA-2048**). Plaintext media and metadata are processed strictly in memory and saved directly as encrypted `.enc` files without leaving unencrypted traces on disk.

## ✨ Features
* **Zero Plaintext Disk Writes**: Encodes images and videos in memory and encrypts them before writing to the output directory.
* **Hybrid Encryption (AES-256-GCM + RSA-OAEP)**: Uses a unique 256-bit AES key per file for fast encryption, secured by a 2048-bit RSA public key.
* **Filename & Metadata Privacy**: Hides the original filename (and embedded ComfyUI workflow metadata) inside the encrypted payload.
* **Batch Decryption**: Easily decrypt all `.enc` files in your output directory using your RSA private key.
* **Text Utility**: Includes a simple text concatenation node with custom separator support.

---

## 📦 Installation

### Manual Installation
1. Navigate to your ComfyUI `custom_nodes` directory:
   ```bash
   cd ComfyUI/custom_nodes/
   ```
2. Clone this repository:
   ```bash
   git clone https://github.com<your-username>/ComfyUI-Rick-Nodes.git
   ```
3. Install the required dependency (`cryptography`):
   ```bash
   cd ComfyUI-Rick-Nodes
   pip install -r requirements.txt
   ```
   *(Note: If you use the ComfyUI Windows Portable version, run `..\..\..\python_embeded\python.exe -m pip install -r requirements.txt` instead.)*
4. Restart ComfyUI.

---

## 🔑 Key Generation (Setup)

Before using the encryption nodes, you need an RSA key pair (`public_key.pem` and `private_key.pem`). You can generate them using the helper function included in `nodes.py` via Python:

```python
from nodes import make_AES_256_GCM_keys

# Generates public_key.pem and private_key.pem in the specified directory
make_AES_256_GCM_keys(output_dir="./my_keys")
```

* **For Encryption**: Place `public_key.pem` inside your ComfyUI `input/` directory (safe to upload to cloud GPUs).
* **For Decryption**: Keep `private_key.pem` safe on your local machine. When ready to decrypt, place it in your ComfyUI `output/` directory (or specify its relative path).

---

## 🧩 Nodes Overview

### 1. Encrypt and save image
* **Category**: `comfyui-rick-nodes/Encrypt`
* **Description**: Converts image batches to PNG in memory (preserving ComfyUI workflow metadata unless disabled) and saves them as `.enc` files in the `output/` folder. Does not trigger UI image previews.
* **Inputs**:
  * `images` (`IMAGE`): The images to encrypt and save.
  * `filename_prefix` (`STRING`): Prefix for the output `.enc` file (supports ComfyUI formatting tags).
  * `public_key_path` (`STRING`): Path to `public_key.pem` relative to the ComfyUI `input/` folder (default: `public_key.pem`).
* **Outputs**: `images` (`IMAGE`) — Passes through the input images.

### 2. Encrypt and save video
* **Category**: `comfyui-rick-nodes/Encrypt`
* **Description**: Encodes video in memory and saves it directly as an encrypted `.enc` file in the `output/` folder.
* **Inputs**:
  * `video` (`VIDEO`): The video to encrypt and save.
  * `filename_prefix` (`STRING`): Prefix for the output `.enc` file (default: `video/ComfyUI`).
  * `format` (`COMBO`): Container format (`auto`, `mp4`, `mkv`, `webm`, `mov`).
  * `codec` (`COMBO`): Video codec (`auto`, `h264`, `av1`, `prores`).
  * `public_key_path` (`STRING`): Path to `public_key.pem` relative to the ComfyUI `input/` folder (default: `public_key.pem`).
* **Outputs**: `video` (`VIDEO`) — Passes through the input video.

### 3. Decrypt all enc files in output folder
* **Category**: `comfyui-rick-nodes/Decrypt`
* **Description**: Scans the ComfyUI `output/` directory for all `.enc` files and restores them to their original filenames and formats.
* **Inputs**:
  * `private_key_path` (`STRING`): Path to `private_key.pem` relative to the ComfyUI `output/` folder (default: `private_key.pem`).
  * `wait_for` (`*`, *Optional*): Any-type input to enforce execution order (connect an upstream node so decryption runs last).

### 4. 文字合併節點 (Text Concat)
* **Category**: `comfyui-rick-nodes/Others`
* **Description**: Concatenates two strings using a specified separator.
* **Inputs**:
  * `text_1` (`STRING`): First text block (multiline).
  * `text_2` (`STRING`): Second text block.
  * `separator` (`STRING`): Separator string (force input connection).
* **Outputs**: `combined_text` (`STRING`).

---

## 🔒 Security Note
* **Never upload `private_key.pem` to shared or untrusted cloud environments** while running generation workflows. Only `public_key.pem` is required for encryption.
* Make sure `requirements.txt` in this repository contains:
  ```text
  cryptography
  ```

## 📝 License
MIT License