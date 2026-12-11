import io as py_io
import os
import sys
import json
import struct
from pathlib import Path
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import logging
_LOG = logging.getLogger("comfyui-rick-nodes")

# audio
from comfy.comfy_types import IO
import av
import torch

# video
import folder_paths
from comfy_api.latest import io, Input, Types
from comfy.cli_args import args

# images
import numpy as np
from PIL import Image
from PIL.PngImagePlugin import PngInfo

# make RSA Keys
import time
import safetensors.torch

# audio lock
#import torch.nn.functional as F
#import torchaudio
#import comfy.nested_tensor

def make_AES_256_GCM_keys(output_dir: str | Path = ".") -> None:
    # 確保目標資料夾存在（若不存在則自動建立）
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    # 決定不重複的成對檔名（若預設名稱已存在，則自動加上 _1, _2, _3...）
    private_key_path = out_path / "private_key.pem"
    public_key_path = out_path / "public_key.pem"
    counter = 1
    while private_key_path.exists() or public_key_path.exists():
        private_key_path = out_path / f"private_key_{counter}.pem"
        public_key_path = out_path / f"public_key_{counter}.pem"
        counter += 1

    # 1. 產生 2048-bit RSA 私鑰
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    # 2. 匯出私鑰 (請妥善保存在自己電腦)
    private_key_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption() # 也可改用 BestAvailableEncryption(b"密碼") 多加一層保護
        )
    )

    # 3. 匯出公鑰 (這把可以放心放到雲端伺服器上)
    public_key = private_key.public_key()
    public_key_path.write_bytes(
        public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
    )

    _LOG.info(f"=== 金鑰對產生完成，已儲存為：{private_key_path.name} 與 {public_key_path.name}")
    return None
def encrypt_data_with_public_key(raw_bytes: bytes, original_filename: str, public_key_path: str, output_path: str):
    # 1. 讀取公鑰
    with open(public_key_path, "rb") as f:
        public_key = serialization.load_pem_public_key(f.read())

    # 2. 產生一把全新的隨機 AES-256 金鑰 (32 bytes) 與隨機數 Nonce (12 bytes)
    aes_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)

    # 3. 將原始檔名也一起打包進機密資料中（達到「隱藏檔名」的效果）
    header_info = json.dumps({"filename": original_filename}).encode("utf-8")
    # 格式：[檔名長度(4 bytes)] + [檔名內容] + [影片二進位資料]
    payload = struct.pack(">I", len(header_info)) + header_info + raw_bytes

    # 4. 使用 AES-256-GCM 高速加密整份資料
    aesgcm = AESGCM(aes_key)
    encrypted_payload = aesgcm.encrypt(nonce, payload, None)

    # 5. 使用「公鑰」把這把隨機 AES 金鑰鎖起來
    encrypted_aes_key = public_key.encrypt(
        aes_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )

    # 6. 寫入最終加密檔案：[加密金鑰長度(4 bytes)] + [加密後的AES金鑰] + [Nonce(12 bytes)] + [加密後的影片資料]
    with open(output_path, "wb") as f:
        f.write(struct.pack(">I", len(encrypted_aes_key)))
        f.write(encrypted_aes_key)
        f.write(nonce)
        f.write(encrypted_payload)
    return None
def decrypt_file_with_private_key(enc_file_path: str, private_key_path: str, output_dir: str = "."):
    # 1. 讀取私鑰
    if not os.path.exists(private_key_path):
        raise FileNotFoundError(f'private_key_path:{private_key_path} is not valid')
    with open(private_key_path, "rb") as f:
        private_key = serialization.load_pem_private_key(f.read(), password=None)

    # 2. 讀取加密檔案結構
    with open(enc_file_path, "rb") as f:
        key_len = struct.unpack(">I", f.read(4))[0]
        encrypted_aes_key = f.read(key_len)
        nonce = f.read(12)
        encrypted_payload = f.read()

    # 3. 用私鑰解開 AES 金鑰
    aes_key = private_key.decrypt(
        encrypted_aes_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )

    # 4. 用 AES 金鑰解密還原內容
    aesgcm = AESGCM(aes_key)
    payload = aesgcm.decrypt(nonce, encrypted_payload, None)

    # 5. 拆解出隱藏的原始檔名與影片資料
    header_len = struct.unpack(">I", payload[:4])[0]
    header_info = json.loads(payload[4:4 + header_len].decode("utf-8"))
    raw_bytes = payload[4 + header_len:]

    # 6. 儲存回原本的影片檔
    restored_path = os.path.join(output_dir, header_info["filename"])
    with open(restored_path, "wb") as f:
        f.write(raw_bytes)
    print(f'=== 解密成功！已還原檔案：{restored_path}')
    return None
def decrypt_all_enc_with_private_key(private_key_path: str, output_dir: str = "."):
    source_dir = Path(output_dir)
    enc_file_paths = list(source_dir.glob("*.enc"))             #找超過1層請用rglob()
    for local_file in enc_file_paths:
        print(f'=== decoding {local_file} ...')
        decrypt_file_with_private_key(str(local_file), private_key_path, output_dir)
    return None

# ====== 開始 custom class

class TextConcatNode:
    # 1. 定義輸入介面
    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                # 支援輸入連線，也支援手動輸入預設值
                "text_1": ("STRING", {"multiline": True, "default": "Hello"}),
                "text_2": ("STRING", {"multiline": False, "default": "ComfyUI"}),
                # 如果只想要連線點、不要輸入框，加上 "forceInput": True
                "separator": ("STRING", {"default": " ", "forceInput": True}), 
            },
            "optional": {
                # 選填輸入放在這裡
            }
        }

    # 2. 定義輸出資料型別 (必須是 Tuple 元組格式，即使只有一個輸出也要加逗號)
    RETURN_TYPES = ("STRING",)
    # 定義輸出接點的顯示名稱 (可選)
    RETURN_NAMES = ("combined_text",)

    # 3. 指定執行時要呼叫的函式名稱
    FUNCTION = "combine_text"

    # 4. 節點在右鍵選單中的分類路徑
    CATEGORY = "comfyui-rick-nodes/Others"

    # my_test
    OUTPUT_TOOLTIPS = (
        "My output tooltips!",
    )
    OUTPUT_NODE = False
    DESCRIPTION = "My node descrption!"


    # 5. 核心處理邏輯 (函式名稱必須與 FUNCTION 一致，第一個參數固定為 self)
    def combine_text(self, text_1, text_2, separator=""):
        result = f"{text_1}{separator}{text_2}"
        # 回傳值必須是 Tuple，且數量與順序需對應 RETURN_TYPES
        return (result,)

class MakeRSAKeys:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
        }

    RETURN_TYPES = ()
    FUNCTION = "execute"
    CATEGORY = "comfyui-rick-nodes/Others"
    OUTPUT_NODE = True  # 宣告為輸出節點，即使沒有連線也能獨立執行
    DESCRIPTION = "Make RSA keys 'public_key.pem' and 'private_key.pem' to your ComfyUI output directory."

    @classmethod
    def IS_CHANGED(cls):
        # 每次執行回傳新時間戳記，避免 ComfyUI 快取略過執行
        return float(time.time())

    def execute(self):
        output_dir = folder_paths.get_output_directory()
        make_AES_256_GCM_keys(output_dir)
        return ()

class LatentLoaderAdvanced_ToOutput:
    """
    一個進階 Latent 載入器，透過自訂前端 UI 支援從外部拖曳或上傳 .latent/.safetensors 檔案到 output 檔案夾。上限100MB
    """
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "latent_file": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("LATENT",)
    RETURN_NAMES = ("latent",)
    OUTPUT_TOOLTIPS = ("The input latent file",)
    
    FUNCTION = "load_latent"
    
    CATEGORY = "comfyui-rick-nodes/Others"
    DESCRIPTION = "Upload the .latent/.safetensors file to your ComfyUI output directory. (filesize <100Mb)"
    
    def load_latent(self, latent_file):
        output_dir  = os.path.abspath(folder_paths.get_output_directory())
        latent_path = os.path.abspath(os.path.join(output_dir , latent_file))
        # 加上 os.sep（斜線），確保路徑嚴格位於 output_dir  內部, 防止惡意檔案名'../'等導致目錄遍歷攻擊
        if not latent_path.startswith(output_dir  + os.sep):
            raise FileNotFoundError(f"Invalid path specified: {latent_file}")
        
        if not latent_path or not os.path.exists(latent_path):
            raise FileNotFoundError(f"File not found at path: {latent_path}.")

        latent_data = None
        try:
            latent_data = safetensors.torch.load_file(latent_path, device="cpu")
        except Exception:
            try:
                latent_data = torch.load(latent_path, map_location="cpu", weights_only=False)
            except Exception as e:
                raise RuntimeError(f"Failed to load file '{latent_file}'. It's not a valid safetensors or PyTorch file. Error: {e}")
        
        samples = None
        if isinstance(latent_data, dict):
            if 'samples' in latent_data and torch.is_tensor(latent_data['samples']):
                samples = latent_data['samples']
            elif 'latent_tensor' in latent_data and torch.is_tensor(latent_data['latent_tensor']):
                samples = latent_data['latent_tensor']
            else:
                for key, value in latent_data.items():
                    if torch.is_tensor(value) and value.numel() > 0:
                        samples = value
                        break
        elif torch.is_tensor(latent_data):
            samples = latent_data
        
        if samples is not None:
            if samples.numel() == 0:
                raise ValueError(f"The loaded latent file '{latent_file}' is empty or contains an empty tensor.")

            if samples.ndim == 3:
                samples = samples.unsqueeze(0)
            
            if samples.ndim not in [4, 5]:
                raise ValueError(f"Loaded latent tensor from '{latent_file}' has an unsupported shape: {samples.shape}. Expected a 3D, 4D or 5D tensor.")

            return ({"samples": samples},)
        else:
            raise ValueError(f"Could not extract a valid latent tensor from '{latent_file}'. The format may not be recognized.")
    
class LatentLoaderAdvanced_ToInput:
    """
    一個進階 Latent 載入器，透過自訂前端 UI 支援從外部拖曳或上傳 .latent/.safetensors 檔案到 input 檔案夾。上限100MB
    """
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "latent_file": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("LATENT",)
    RETURN_NAMES = ("latent",)
    OUTPUT_TOOLTIPS = ("The input latent file",)
    
    FUNCTION = "load_latent"
    
    CATEGORY = "comfyui-rick-nodes/Others"
    DESCRIPTION = "Upload the .latent/.safetensors file to your ComfyUI input directory. (filesize <100Mb)"
    
    def load_latent(self, latent_file):
        input_dir = os.path.abspath(folder_paths.get_input_directory())
        latent_path = os.path.abspath(os.path.join(input_dir, latent_file))
        # 加上 os.sep（斜線），確保路徑嚴格位於 input_dir 內部, 防止惡意檔案名'../'等導致目錄遍歷攻擊
        if not latent_path.startswith(input_dir + os.sep):
            raise FileNotFoundError(f"Invalid path specified: {latent_file}")
        
        if not latent_path or not os.path.exists(latent_path):
            raise FileNotFoundError(f"File not found at path: {latent_path}.")

        latent_data = None
        try:
            latent_data = safetensors.torch.load_file(latent_path, device="cpu")
        except Exception:
            try:
                latent_data = torch.load(latent_path, map_location="cpu", weights_only=False)
            except Exception as e:
                raise RuntimeError(f"Failed to load file '{latent_file}'. It's not a valid safetensors or PyTorch file. Error: {e}")
        
        samples = None
        if isinstance(latent_data, dict):
            if 'samples' in latent_data and torch.is_tensor(latent_data['samples']):
                samples = latent_data['samples']
            elif 'latent_tensor' in latent_data and torch.is_tensor(latent_data['latent_tensor']):
                samples = latent_data['latent_tensor']
            else:
                for key, value in latent_data.items():
                    if torch.is_tensor(value) and value.numel() > 0:
                        samples = value
                        break
        elif torch.is_tensor(latent_data):
            samples = latent_data
        
        if samples is not None:
            if samples.numel() == 0:
                raise ValueError(f"The loaded latent file '{latent_file}' is empty or contains an empty tensor.")

            if samples.ndim == 3:
                samples = samples.unsqueeze(0)
            
            if samples.ndim not in [4, 5]:
                raise ValueError(f"Loaded latent tensor from '{latent_file}' has an unsupported shape: {samples.shape}. Expected a 3D, 4D or 5D tensor.")

            return ({"samples": samples},)
        else:
            raise ValueError(f"Could not extract a valid latent tensor from '{latent_file}'. The format may not be recognized.")

class SaveEncryptedImage:
    def __init__(self):
        import folder_paths
        self.output_dir = folder_paths.get_output_directory()
        self.type = "output"
        self.prefix_append = ""
        self.compress_level = 4

    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "images": ("IMAGE", {"tooltip": "The images to save."}),
                "filename_prefix": ("STRING", {
                    "default": "ComfyUI_Image",
                    "tooltip": "The prefix for the file to save. This may include formatting information such as %date:yyyy-MM-dd% or %Empty Latent Image.width% to include values from nodes."
                }),
                "public_key_path": ("STRING", {
                    "default": "public_key.pem",
                    "tooltip": "The public_key_path relative to input folder."
                }),
            },
            "hidden": {
                "prompt": "PROMPT", "extra_pnginfo": "EXTRA_PNGINFO"
            },
        }
        
    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("images",)
    OUTPUT_TOOLTIPS = ("The input images",)
    
    FUNCTION = "save_images"

    OUTPUT_NODE = True

    CATEGORY = "comfyui-rick-nodes/Encryption"
    DESCRIPTION = "Saves the encrypted images to your ComfyUI output directory using enc format. The images will be encrypted using AES-256-GCM + RSA."

    def save_images(self, images, filename_prefix="ComfyUI_Image", public_key_path="public_key.pem", prompt=None, extra_pnginfo=None):
        filename_prefix += self.prefix_append
        full_output_folder, filename, counter, subfolder, filename_prefix = folder_paths.get_save_image_path(
            filename_prefix, self.output_dir, images[0].shape[1], images[0].shape[0]
        )
        
        _LOG.info('=== 組合公鑰完整路徑 ...')
        input_dir = folder_paths.get_input_directory()
        public_key_path_full = os.path.join(input_dir, public_key_path)
        
        _LOG.info('=== 讀取圖片列表 ...')
        saved_paths = []
        for (batch_number, image) in enumerate(images):
            i = 255. * image.cpu().numpy()
            img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))
            metadata = None
            if not args.disable_metadata:
                metadata = PngInfo()
                if prompt is not None:
                    metadata.add_text("prompt", json.dumps(prompt))
                if extra_pnginfo is not None:
                    for x in extra_pnginfo:
                        metadata.add_text(x, json.dumps(extra_pnginfo[x]))

            _LOG.info('=== 將圖片與 ComfyUI metadata 寫入記憶體緩衝區，取得 raw_bytes ...')
            img_buffer = py_io.BytesIO()
            img.save(img_buffer, format="PNG", pnginfo=metadata, compress_level=self.compress_level)
            raw_bytes = img_buffer.getvalue()

            _LOG.info('=== 準備原始檔名（寫入密文內）與實際輸出的 .enc 檔名 ...')
            filename_with_batch_num = filename.replace("%batch_num%", str(batch_number))
            original_filename = f"{filename_with_batch_num}_{counter:05}_.png"
            enc_file = f"{filename_with_batch_num}_{counter:05}_.enc"
            output_path = os.path.join(full_output_folder, enc_file)

            _LOG.info('=== 呼叫加密函式輸出 .enc 檔案 ...')
            encrypt_data_with_public_key(
                raw_bytes=raw_bytes,
                original_filename=original_filename,
                public_key_path=public_key_path_full,
                output_path=output_path
            )
            
            _LOG.info('=== 清除明文變數參考 ...')
            del raw_bytes
        
            _LOG.info('=== 組合相對於 output 目錄的路徑（若無子目錄則直接回傳檔名，統一轉為正斜線 /）...')
            rel_path = os.path.join(subfolder, enc_file) if subfolder else enc_file
            saved_paths.append(rel_path.replace("\\", "/"))
            
            counter += 1

        _LOG.info('=== 不回傳 "ui" 欄位，避免前端渲染預覽圖；回傳包含路徑清單的元組')
        return (images,)

def encode_audio_to_bytes(
    waveform: torch.Tensor, sample_rate: int, format: str, quality: str
) -> bytes:
    """使用 ComfyUI 內建的 PyAV (av) 將音訊 Tensor 編碼為指定格式的 bytes，不依賴 torchcodec。"""
    buffer = py_io.BytesIO()

    _LOG.info('=== 對應容器格式與編碼器 ...')
    container_format = "ogg" if format == "opus" else format
    codec_map = {
        "flac": "flac",
        "mp3": "libmp3lame",
        "opus": "libopus",
    }
    codec_name = codec_map[format]

    _LOG.info('=== 設定音訊聲道數與佈局 ...')
    channels = waveform.shape[0]
    layout = "mono" if channels == 1 else "stereo"

    _LOG.info('=== 將 Tensor 轉為連續的 float32 numpy 陣列，形狀 [Channels, Samples] ...')
    audio_np = waveform.detach().cpu().to(torch.float32).numpy()

    _LOG.info('=== Opus 僅支援特定採樣率 (48000, 24000, 16000, 12000, 8000)，若不符則調整為 48000 ...')
    target_sample_rate = sample_rate
    if format == "opus" and sample_rate not in (
        48000,
        24000,
        16000,
        12000,
        8000,
    ):
        target_sample_rate = 48000

    with av.open(buffer, mode="w", format=container_format) as output_container:
        stream = output_container.add_stream(
            codec_name, rate=target_sample_rate, layout=layout
        )

        _LOG.info('=== 設定音質 / 位元率 ...')
        if format == "mp3":
            if quality == "V0":
                stream.codec_context.qscale = 2
            elif quality in ("128k", "320k"):
                stream.bit_rate = int(quality.replace("k", "000"))
        elif format == "opus":
            if quality in ("64k", "96k", "128k", "192k", "320k"):
                stream.bit_rate = int(quality.replace("k", "000"))

        _LOG.info('=== 建立 PyAV AudioFrame (fltp = planar float32) ...')
        frame = av.AudioFrame.from_ndarray(audio_np, format="fltp", layout=layout)
        frame.sample_rate = sample_rate

        _LOG.info('=== 若採樣率不同 (例如 Opus 自動轉 48kHz)，使用 AudioResampler 進行重採樣 ...')
        if target_sample_rate != sample_rate:
            resampler = av.AudioResampler(
                format="fltp", layout=layout, rate=target_sample_rate
            )
            frames = resampler.resample(frame)
        else:
            frames = [frame]

        for f in frames:
            for packet in stream.encode(f):
                output_container.mux(packet)

        _LOG.info('=== Flush 編碼器緩衝區 ...')
        for packet in stream.encode(None):
            output_container.mux(packet)

    return buffer.getvalue()
class SaveEncryptedAudio:
    def __init__(self):
        self.output_dir = folder_paths.get_output_directory()
        self.input_dir = folder_paths.get_input_directory()
        self.type = "output"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO", {"tooltip": "The audio to save."}),
                "filename_prefix": (
                    "STRING",
                    {
                        "default": "ComfyUI_Audio",
                        "tooltip": (
                            "The prefix for the file to save. May include"
                            " formatting tokens such as %date:yyyy-MM-dd%."
                        ),
                    },
                ),
                "public_key_path": (
                    "STRING",
                    {
                        "default": "public_key.pem",
                        "tooltip": (
                            "Path to the RSA public_key.pem relative to the"
                            " ComfyUI input folder."
                        ),
                    },
                ),
                "format": (
                    ["flac", "mp3", "opus"],
                    {
                        "default": "flac",
                        "tooltip": (
                            "The internal audio format before encryption (saved"
                            " inside .enc)."
                        ),
                    },
                ),
                "quality": (
                    ["V0", "64k", "96k", "128k", "192k", "320k"],
                    {
                        "default": "V0",
                        "tooltip": (
                            "Audio quality for mp3 (V0, 128k, 320k) or opus"
                            " (64k-320k). Ignored for flac."
                        ),
                    },
                ),
            },
            "hidden": {
                "prompt": "PROMPT",
                "extra_pnginfo": "EXTRA_PNGINFO",
            },
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "execute"
    CATEGORY = "comfyui-rick-nodes/Encryption"
    OUTPUT_NODE = True

    def execute(
        self,
        audio,
        filename_prefix="ComfyUI_Audio",
        public_key_path="public_key.pem",
        format="flac",
        quality="V0",
        prompt=None,
        extra_pnginfo=None,
    ):
        _LOG.info('=== 解析並驗證相對於 ComfyUI input 資料夾的 RSA Public Key 路徑 ...')
        clean_rel_path = public_key_path.strip().lstrip("/\\")
        base_input_dir = os.path.abspath(self.input_dir)
        key_path = os.path.abspath(os.path.join(base_input_dir, clean_rel_path))

        if (
            os.path.commonpath([base_input_dir, key_path]) != base_input_dir
            or key_path == base_input_dir
        ):
            raise ValueError(
                "Invalid public_key_path: path must be inside ComfyUI's input"
                " folder."
            )

        if not os.path.isfile(key_path):
            raise FileNotFoundError(
                f"RSA public key not found in input folder at: {key_path}"
            )

        _LOG.info('=== 取得儲存路徑與檔名計數器 ...')
        waveform = audio["waveform"]
        sample_rate = audio["sample_rate"]

        full_output_folder, filename, counter, subfolder, filename_prefix = (
            folder_paths.get_save_image_path(
                filename_prefix,
                self.output_dir,
                waveform.shape,
                waveform.shape,
            )
        )

        _LOG.info('=== 逐一處理 Batch 中的音訊並呼叫 encrypt_data_with_public_key 加密儲存 ...')
        for batch_number, single_waveform in enumerate(waveform):
            filename_with_batch_num = filename.replace("%batch_num%", str(batch_number))
            base_name = f"{filename_with_batch_num}_{counter:05}_"

            _LOG.info('=== 組合包含真實副檔名的原始檔名，寫入加密標頭 ...')
            original_filename = f"{base_name}.{format}"
            enc_file = f"{base_name}.enc"
            filepath = os.path.join(full_output_folder, enc_file)

            _LOG.info('=== 使用 PyAV (av) 進行記憶體內編碼，避開 torchcodec 問題 ...')
            raw_bytes = encode_audio_to_bytes(
                waveform=single_waveform,
                sample_rate=sample_rate,
                format=format,
                quality=quality,
            )

            _LOG.info('=== 呼叫加密函式 ...')
            encrypt_data_with_public_key(
                raw_bytes=raw_bytes,
                original_filename=original_filename,
                public_key_path=key_path,
                output_path=filepath,
            )

            counter += 1

        _LOG.info('=== 取消 UI 預覽並回傳 tuple 形式的輸出')
        return (audio,)

class SaveEncryptedVideo:
    # use V1 schema in order to compatible with older version of comfyUI
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "video": ("VIDEO", {
                    "tooltip": "The video to save."
                }),
                "filename_prefix": ("STRING", {
                    "default": "ComfyUI_Video",
                    "tooltip": "The prefix for the file to save. This may include formatting information such as %date:yyyy-MM-dd% or %Empty Latent Image.width% to include values from nodes."
                }),
                "format": (["auto", "mp4", "mkv", "webm", "mov"], {
                    "default": "auto",
                    "tooltip": "Auto uses MOV for ProRes, WebM for AV1, and MP4 otherwise."
                }),
                "codec": (["auto", "h264", "av1", "prores"], {
                    "default": "auto",
                    "tooltip": "The video codec to use."
                }),
                "public_key_path": ("STRING", {
                    "default": "public_key.pem",
                    "tooltip": "The public_key_path relative to input folder."
                }),
            },
            "hidden": {
                "prompt": "PROMPT",
                "extra_pnginfo": "EXTRA_PNGINFO",
            },
        }

    RETURN_TYPES = ("VIDEO",)
    RETURN_NAMES = ("video",)
    OUTPUT_TOOLTIPS = ("The input video.",)

    CATEGORY = "comfyui-rick-nodes/Encryption"
    DESCRIPTION = "Saves the encrypted video to your ComfyUI output directory using enc format. The video will be encrypted using AES-256-GCM + RSA."
    OUTPUT_NODE = True

    FUNCTION = "execute"
    
    @classmethod
    def execute(cls, video: Input.Video, filename_prefix, format: io.DynamicCombo.Type | str, codec: io.DynamicCombo.Type | None = None, public_key_path="public_key.pem", prompt=None, extra_pnginfo=None) -> io.NodeOutput:
        if isinstance(format, dict):
            format_name = format["format"]
            codec = format.get("codec") or codec
        else:
            format_name = format
        if codec is None:
            codec = {"codec": "prores" if format_name == "mov" else "auto"}
        elif isinstance(codec, str):
            _LOG.info('=== 傳入是字串（例如 "h264" 或 "auto"），自動轉換為字典格式 ...')
            codec = {"codec": codec}
        codec_name = codec["codec"]
        if format_name == "auto":
            format_name = {"av1": "webm", "prores": "mov"}.get(codec_name, "mp4")
        encoding = codec.get("encoding") or {}
        width, height = video.get_dimensions()
        full_output_folder, filename, counter, subfolder, filename_prefix = folder_paths.get_save_image_path(
            filename_prefix,
            folder_paths.get_output_directory(),
            width,
            height
        )
        
        saved_metadata = None
        if not args.disable_metadata:
            _LOG.info('=== 安全處理 Metadata（優先使用外部傳入的參數，其次嘗試讀取 cls.hidden）')
            metadata = {}
            hidden_data = getattr(cls, "hidden", None)
            eff_extra_pnginfo = extra_pnginfo if extra_pnginfo is not None else getattr(hidden_data, "extra_pnginfo", None)
            eff_prompt = prompt if prompt is not None else getattr(hidden_data, "prompt", None)

            if eff_extra_pnginfo is not None:
                metadata.update(eff_extra_pnginfo)
            if eff_prompt is not None:
                metadata["prompt"] = eff_prompt
            if len(metadata) > 0:
                saved_metadata = metadata
                
        _LOG.info('=== 組合公鑰完整路徑 ...')
        input_dir = folder_paths.get_input_directory()
        public_key_path_full = os.path.join(input_dir, public_key_path)
        
        _LOG.info('=== 純記憶體中編碼影片（明文完全不經過硬碟與 output）')
        mem_buffer = py_io.BytesIO()
        try:
            video.save_to(
                mem_buffer,
                format=Types.VideoContainer(format_name),
                codec=Types.VideoCodec(codec_name),
                metadata=saved_metadata,
                crf=encoding.get("crf"),
            )
            raw_bytes = mem_buffer.getvalue()
        finally:
            mem_buffer.close()

        _LOG.info('=== 準備原始檔名與最終 .enc 輸出路徑，並呼叫加密函式')
        ext = Types.VideoContainer.get_extension(format_name)
        filename_clean = filename.replace("%batch_num%", "0")
        original_filename = f"{filename_clean}_{counter:05}_.{ext}"
        enc_filename = f"{filename_clean}_{counter:05}_.enc"
        #original_filename = f"{filename}_{counter:05}_.{ext}"
        #enc_filename = f"{filename}_{counter:05}_.enc"
        output_path = os.path.join(full_output_folder, enc_filename)

        encrypt_data_with_public_key(
            raw_bytes=raw_bytes,
            original_filename=original_filename,
            public_key_path=public_key_path_full,
            output_path=output_path,
        )

        _LOG.info('=== 釋放記憶體中的明文位元組')
        del raw_bytes

        return (video,)
    
class AnyType(str):
    def __ne__(self, __value: object) -> bool:
        return False
# 建立實例，字串 "*" 在前端介面會顯示為萬用接點
any_type = AnyType("*")
class DecryptAllEnc:
    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "private_key_path": ("STRING", {
                    "default": "private_key.pem",
                    "tooltip": "The private_key_path relative to output folder."
                }),
            },
            "optional": {
                "wait_for": (any_type, {"forceInput": True, "tooltip": "有需要時,可以連接前置節點以強制本節點在最後執行"}),
            }
        }

    RETURN_TYPES = ()
    FUNCTION = "decryptAllEnc"
    CATEGORY = "comfyui-rick-nodes/Encryption"
    OUTPUT_NODE = True
    DESCRIPTION = "Decrypt all enc files in the output folder."

    def decryptAllEnc(self, private_key_path='private_key.pem', wait_for=None):
        #import folder_paths
        output_dir = folder_paths.get_output_directory()
        private_key_path_full = os.path.join(output_dir, private_key_path)
        _LOG.info(f'=== private_key_path_full: {private_key_path_full}')
        _LOG.info(f'=== output_dir: {output_dir}')
        decrypt_all_enc_with_private_key(private_key_path_full, output_dir)
        return ()
# ====== 結束 custom class