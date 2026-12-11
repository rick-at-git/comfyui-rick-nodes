# ComfyUI Rick Nodes (`comfyui-rick-nodes`)

A collection of ComfyUI custom nodes designed for **privacy protection** and **streamlined file transfer**. It features end-to-end, in-memory media encryption (**RSA-2048 + AES-256-GCM**) for images, videos, and audio, alongside advanced latent loaders with frontend drag-and-drop upload support.

---

## ✨ Key Features

* **Zero Plaintext on Disk**: Images, videos, and audio are encoded and encrypted entirely in memory before being written directly as `.enc` files. Plaintext media and frontend preview thumbnails are never saved to disk or displayed in the UI—ideal for protecting generation privacy on cloud GPU platforms (e.g., Modal, RunPod, Google Colab).
* **Hybrid High-Strength Encryption**: Uses **AES-256-GCM** to encrypt both the media payload and the original filename (hiding the real name and extension), while securing the ephemeral AES key with **RSA-2048 (OAEP-SHA256)**.
* **Frontend Drag & Drop Upload**: Includes custom JavaScript UI extensions that allow you to upload `.latent`, `.safetensors`, or `.pem` key files directly to your ComfyUI `input` or `output` folders via button click or drag-and-drop.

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
3. Enter the cloned directory and install dependencies using your ComfyUI Python environment:
	```bash
	cd comfyui-rick-nodes
	pip install -r requirements.txt
	```
4. Restart ComfyUI.

---

## 🧩 Node Overview

### 1. Encryption & Decryption (`comfyui-rick-nodes/Encryption`)

| Display Name | Internal Name | Description |
| :--- | :--- | :--- |
| **Encrypt and save image** | `MySaveEncryptedImage` | Encodes `IMAGE` to PNG (preserving ComfyUI workflow metadata) in memory and saves it as an `.enc` file in the `output` folder. |
| **Encrypt and save video** | `MySaveEncryptedVideo` | Encodes `VIDEO` (`mp4`, `mkv`, `webm`, `mov` with `h264`, `av1`, or `prores`) in memory and saves it as an `.enc` file. |
| **Encrypt and save audio** | `MySaveEncryptedAudio` | Encodes `AUDIO` via PyAV (`flac`, `mp3`, or `opus`) in memory and saves it as an `.enc` file. |
| **Decrypt all enc files in output folder** | `MyDecryptAllEnc` | Loads `private_key.pem` from the `output` folder to batch-decrypt all `.enc` files in that directory, restoring original filenames and extensions. Includes a `wait_for` wildcard input to enforce execution order. |

### 2. Utilities & Advanced Loaders (`comfyui-rick-nodes/Others`)

| Display Name | Internal Name | Description |
| :--- | :--- | :--- |
| **Generate RSA Keys to output folder** | `MyMakeRSAKeys` | Generates an RSA-2048 key pair (`public_key.pem` and `private_key.pem`) in the `output` folder (auto-incrementing `_1`, `_2`, etc. if files already exist). |
| **Upload latent to input folder** | `MyLatentLoaderAdvanced_Input` | Adds a button and drag-and-drop support (`< 100MB`) to upload `.latent` or `.safetensors` files (as well as `.pem` keys via drag-and-drop) to the `input` folder and load them as `LATENT`. |
| **Upload latent to output folder** | `MyLatentLoaderAdvanced_Output` | Adds a button and drag-and-drop support (`< 100MB`) to upload `.latent` or `.safetensors` files to the `output` folder. |

---

## 🚀 Standard Workflow (Secure Cloud Generation)

### Step 1: Generate Key Pair (Locally)
1. Add the **Generate RSA Keys to output folder** node in your local ComfyUI instance and run it.
2. Retrieve `public_key.pem` and `private_key.pem` from `ComfyUI/output/`.
3. **Keep `private_key.pem` secure on your local machine**. Never upload your private key to untrusted cloud servers.

### Step 2: Encrypt Outputs in the Cloud
1. Place `public_key.pem` into your cloud ComfyUI `input/` directory (you can drag and drop `public_key.pem` directly onto the **Upload latent to input folder** node to upload it).
2. Replace your standard save nodes with:
   * **Encrypt and save image**
   * **Encrypt and save video**
   * **Encrypt and save audio**
3. Verify `public_key_path` is set to `public_key.pem`. When executed, only encrypted `.enc` files will be written to `output/` without generating UI previews.

### Step 3: Decrypt Locally
* **Option A (Via ComfyUI Node)**: Download the `.enc` files to your local `ComfyUI/output/` folder, place `private_key.pem` in the same folder, and run **Decrypt all enc files in output folder**.
* **Option B (Standalone Python)**: Call `decrypt_all_enc_with_private_key("private_key.pem", "./output")` directly from `nodes.py`.

---

## 🔒 `.enc` Binary File Structure

Each `.enc` file consists of the following sequential binary segments:

```text
[4 bytes: Encrypted AES Key Length (Big-Endian uint32)]
[N bytes: RSA-OAEP Encrypted AES-256 Key]
[12 bytes: AES-GCM Random Nonce]
[Remaining bytes: AES-256-GCM Ciphertext]
   └── Decrypted Plaintext Layout:
       [4 bytes: JSON Header Length] + [UTF-8 JSON: {"filename": "..."}] + [Raw Media Bytes]
```

---

## ⚠️ Notes & Caveats

* **Key Safety**: If `private_key.pem` is lost, encrypted `.enc` files **cannot be recovered** by any means.
* **Developer Note**: `MyLatentLoaderAdvanced_Output` uploads files to the `output` directory via the frontend JS extension, while its Python `load_latent` method currently reads from `get_input_directory()`. Ensure `safetensors.torch` and `time` are imported in `nodes.py` if running in a clean environment.

This README.MD is generated by AI.