# 從上傳檔案取出文字（負責：D）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

from io import BytesIO


def extract_text(filename, data):
    """從上傳的 txt、pdf、pptx 取出文字；圖片回傳空字串（spec 16.1）。
    輸入：filename 檔名 str；data 檔案內容 bytes
    輸出：(文字 str, 訊息 str 或 None)
    """
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension in ("png", "jpg", "jpeg"):
        return "", None

    try:
        if extension == "txt":
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                text = data.decode("cp950")
        elif extension == "pdf":
            from pypdf import PdfReader

            reader = PdfReader(BytesIO(data))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif extension == "pptx":
            from pptx import Presentation

            presentation = Presentation(BytesIO(data))
            text = "\n".join(
                shape.text
                for slide in presentation.slides
                for shape in slide.shapes
                if getattr(shape, "has_text_frame", False) and shape.text.strip()
            )
        else:
            return "", f"{filename} 讀不到文字"
    except (UnicodeDecodeError, OSError, ValueError, Exception):
        return "", f"{filename} 讀不到文字"

    if not text.strip():
        return "", f"{filename} 讀不到文字"
    return text, None
