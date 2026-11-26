from .nodes import TextConcatNode, DecryptAllEnc, SaveEncryptedImage, SaveEncryptedVideo
#UploadAnyFile, MyLoadImage

# 程式內部識別用的名稱映射 (鍵名必須全域唯一)
NODE_CLASS_MAPPINGS = {
    "MyTextConcatNode": TextConcatNode,
    "MyDecryptAllEnc": DecryptAllEnc,
    "MySaveEncrtypedImage": SaveEncryptedImage,
    "MySaveEncrtypedVideo": SaveEncryptedVideo,
    #"MyUploadAnyFile": UploadAnyFile,
    #"MyLoadImage": MyLoadImage,
}

# ComfyUI 介面上顯示的節點名稱
NODE_DISPLAY_NAME_MAPPINGS = {
    "MyTextConcatNode": "文字合併節點 (Text Concat)",
    "MyDecryptAllEnc": "Decrypt all enc files in output folder",
    "MySaveEncrtypedImage": "Encrypt and save image",
    "MySaveEncrtypedVideo": "Encrypt and save video",
    #"UploadAnyFile": "Upload Any File (上傳任意檔案)",
    #"MyLoadImage": "MyLoadImage!!!",
}

#WEB_DIRECTORY = "./js"

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]#, "WEB_DIRECTORY"]