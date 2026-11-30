#from .nodes import TextConcatNode
from .nodes import DecryptAllEnc, SaveEncryptedImage, SaveEncryptedVideo, SaveEncryptedAudio
#UploadAnyFile, MyLoadImage

# 程式內部識別用的名稱映射 (鍵名必須全域唯一)
NODE_CLASS_MAPPINGS = {
    "MyDecryptAllEnc": DecryptAllEnc,
    "MySaveEncryptedImage": SaveEncryptedImage,
    "MySaveEncryptedVideo": SaveEncryptedVideo,
    "MySaveEncryptedAudio": SaveEncryptedAudio,
    #"MyTextConcatNode": TextConcatNode,
    #"MyUploadAnyFile": UploadAnyFile,
    #"MyLoadImage": MyLoadImage,
}

# ComfyUI 介面上顯示的節點名稱
NODE_DISPLAY_NAME_MAPPINGS = {
    "MyDecryptAllEnc": "Decrypt all enc files in output folder",
    "MySaveEncryptedImage": "Encrypt and save image",
    "MySaveEncryptedVideo": "Encrypt and save video",
    "MySaveEncryptedAudio": "Encrypt and save audio",
    #"MyTextConcatNode": "文字合併節點 (Text Concat)",
    #"UploadAnyFile": "Upload Any File (上傳任意檔案)",
    #"MyLoadImage": "MyLoadImage!!!",
}

#WEB_DIRECTORY = "./js"

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]#, "WEB_DIRECTORY"]