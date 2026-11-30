# ComfyUI Rick Nodes (Media Encryption & Decryption)

A custom node suite for **ComfyUI** that provides end-to-end media encryption and decryption using a hybrid **RSA-2048 + AES-256-GCM** cryptographic scheme. All images, videos, and audio files are encoded and encrypted **entirely in memory** before being written to disk. Plaintext files never touch the storage drive, and both original filenames and ComfyUI workflow metadata are sealed inside the encrypted payload—making this ideal for cloud GPU environments and privacy-sensitive workflows.

---

## ✨ Key Features

* **Military-Grade Hybrid Encryption**: Combines `AES-256-GCM` (for high-speed authenticated encryption) with `RSA-2048 OAEP-SHA256` (to securely wrap a freshly generated per-file AES key).
* **Zero Plaintext on Disk**: Media encoding and encryption happen strictly in memory (`BytesIO`), preventing temporary file leaks. Plaintext buffers are explicitly dereferenced immediately after encryption.
* **Filename & Metadata Privacy**: Original filenames (including file extensions) and embedded ComfyUI Prompt/Workflow metadata are packed into the encrypted header. Only `.enc` files are visible on disk.
* **No Frontend Previews**: Encryption nodes suppress UI thumbnails and media previews to prevent sensitive outputs from caching in your browser or leaking during screen sharing.
* **Multi-Media Support**: Supports Images (`PNG`), Videos (`MP4`, `MKV`, `WebM`, `MOV`), and Audio (`FLAC`, `MP3`, `Opus`).

---

## 📦 Installation

1. Navigate to your ComfyUI `custom_nodes` directory:
   ```bash
   cd ComfyUI/custom_nodes/
   ```
2. Clone this repository:
   ```bash
   git clone https://github.com/rick-at-git/comfyui-rick-nodes
   ```
3. Install the required dependencies:
   ```bash
   cd comfyui-rick-nodes
   pip install -r requirements.txt
   ```
   *(If you use ComfyUI Portable on Windows, run: `..\..\..\python_embeded\python.exe -m pip install -r requirements.txt`)*
4. Restart ComfyUI.

---

## 🔑 Prerequisites: Generating RSA Keys

Before using the nodes, you need to generate a 2048-bit RSA key pair (`public_key.pem` and `private_key.pem`).

You can generate them by running the built-in helper function `make_AES_256_GCM_keys()` in Python:

```python
# Run from inside custom_nodes/comfyui-rick-nodes
from nodes import make_AES_256_GCM_keys

# Generates public_key.pem and private_key.pem in the current directory
make_AES_256_GCM_keys(".")
```

### Key Placement Rules
* **Public Key (`public_key.pem`)**: Place this inside ComfyUI's **`input`** directory. It is safe to upload to cloud servers.
* **Private Key (`private_key.pem`)**: Keep this safely on your local machine. To decrypt files inside ComfyUI, place it in ComfyUI's **`output`** directory (remove it after decryption if using a shared machine).

---

## 🧩 Node Reference

### 1. Encrypt and save image
* **Category**: `comfyui-rick-nodes/Encrypt`
* **Description**: Encodes images with ComfyUI workflow metadata into PNG bytes in memory and saves them as `.enc` files.
* **Inputs**:
  * `images` (`IMAGE`): The batch of images to encrypt and save.
  * `filename_prefix` (`STRING`): Output filename prefix. Supports ComfyUI formatting tokens like `%date:yyyy-MM-dd%` (default: `ComfyUI`).
  * `public_key_path` (`STRING`): Path to the RSA public key relative to the `input` folder (default: `public_key.pem`).
* **Outputs**: `images` (`IMAGE`) — passes the input tensor through for downstream chaining.

### 2. Encrypt and save video
* **Category**: `comfyui-rick-nodes/Encrypt`
* **Description**: Encodes video streams in memory and saves them as `.enc` files.
* **Inputs**:
  * `video` (`VIDEO`): The video input to encrypt and save.
  * `filename_prefix` (`STRING`): Output filename prefix (default: `video/ComfyUI`).
  * `format`: Container format (`auto`, `mp4`, `mkv`, `webm`, `mov`).
  * `codec`: Video codec (`auto`, `h264`, `av1`, `prores`). When set to `auto`, AV1 defaults to WebM, ProRes defaults to MOV, and others default to MP4.
  * `public_key_path` (`STRING`): Path to the RSA public key relative to the `input` folder (default: `public_key.pem`).
* **Outputs**: `video` (`VIDEO`).

### 3. Encrypt and save audio
* **Category**: `audio`
* **Description**: Uses PyAV (`av`) to encode audio waveforms in memory without relying on `torchcodec`, then saves them as `.enc` files.
* **Inputs**:
  * `audio` (`AUDIO`): The audio input to encrypt and save.
  * `filename_prefix` (`STRING`): Output filename prefix (default: `audio_enc`).
  * `public_key_path` (`STRING`): Path to the RSA public key relative to the `input` folder (default: `public_key.pem`).
  * `format`: Internal audio format before encryption (`flac`, `mp3`, `opus`; default: `flac`).
  * `quality`: Bitrate/quality preset (`V0`, `64k`, `96k`, `128k`, `192k`, `320k`). Applies to `mp3` and `opus`; ignored for `flac`.
* **Outputs**: `audio` (`AUDIO`).

### 4. Decrypt all enc files in output folder
* **Category**: `comfyui-rick-nodes/Decrypt`
* **Description**: Scans the root of ComfyUI's `output` directory for `.enc` files and decrypts them back to their original filenames and formats.
* **Inputs**:
  * `private_key_path` (`STRING`): Path to the RSA private key relative to the `output` folder (default: `private_key.pem`).
  * `wait_for` (`*`, Optional): Universal wildcard trigger input. Connect this to an upstream encryption node's output to ensure decryption runs only after encryption finishes.

---

## 🔒 Binary File Format (`.enc` Structure)

Each `.enc` file is structured as follows:

```text
[4 Bytes: Length of RSA-encrypted AES key (Big-Endian uint32)]
[N Bytes: 32-byte AES-256 key encrypted with RSA-OAEP (SHA-256)]
[12 Bytes: Random AES-GCM Nonce]
[M Bytes: AES-256-GCM ciphertext (includes authentication tag)]
```

Once decrypted, the inner plaintext payload follows this layout:

```text
[4 Bytes: Length of JSON header (Big-Endian uint32)]
[K Bytes: UTF-8 JSON header, e.g., {"filename": "ComfyUI_00001_.png"}]
[Remaining Bytes: Raw binary media data]
```

---

## ⚠️ Important Notes

1. **Private Key Security**: If you lose `private_key.pem`, all `.enc` files encrypted with its corresponding `public_key.pem` will be **permanently unrecoverable**.
2. **Cloud GPU Best Practices**: On rented cloud instances, upload **only** `public_key.pem` to `ComfyUI/input/`. Download the generated `.enc` files to your local machine and decrypt them locally. Never upload `private_key.pem` to an untrusted server.
3. **Subfolder Limitations**: The `Decrypt all enc files in output folder` node uses `glob("*.enc")`, meaning it only scans the top level of the `output` directory. If you save files into a subfolder (e.g., the default `video/ComfyUI` prefix in the video node), move the `.enc` files to the root `output` folder before running the node, or call `decrypt_all_enc_with_private_key()` via Python on that specific subfolder.
