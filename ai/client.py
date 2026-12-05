# 共用的 AI 呼叫（負責：D）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

import base64
import json
import logging
import os

from dotenv import load_dotenv
from openai import OpenAI

logger = logging.getLogger(__name__)


def call_ai(prompt, images=None, timeout=15):
    """呼叫 AI 服務（連線設定見 spec 5.5）。
    輸入：prompt 提示詞 str；images 圖片 list[(MIME 類型 str, bytes)]；逾時秒數
    輸出：(AI 回傳文字 str 或 None, 錯誤種類 str 或 None)
    """
    error_kind = None
    try:
        load_dotenv()
        base_url = os.getenv("AI_BASE_URL")
        model = os.getenv("AI_MODEL")
        api_key = os.getenv("AI_API_KEY")

        if not base_url or not model or not api_key:
            logger.warning("AI 呼叫失敗：no_key")
            return None, "no_key"

        request_options: dict[str, object] = {
            "response_format": {"type": "json_object"}
        }
        if "generativelanguage.googleapis.com" in base_url.lower():
            request_options["reasoning_effort"] = "minimal"

        content = [{"type": "text", "text": prompt}]
        for mime_type, image_data in images or []:
            encoded_image = base64.b64encode(image_data).decode("ascii")
            content.append(
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{mime_type};base64,{encoded_image}"
                    },
                }
            )

        client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=0,
        )
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": content if images else prompt,
                }
            ],
            **request_options,
        )
        if not response.choices:
            logger.warning("AI 呼叫失敗：error")
            return None, "error"

        content = response.choices[0].message.content
        if not isinstance(content, str) or not content.strip():
            logger.warning("AI 呼叫失敗：error")
            return None, "error"
        return content, None
    except Exception as error:
        if getattr(error, "status_code", None) == 429 or "RateLimit" in type(error).__name__:
            error_kind = "quota"
        elif isinstance(error, TimeoutError) or "Timeout" in type(error).__name__:
            error_kind = "timeout"
        else:
            error_kind = "error"
        # 先記下服務回傳的原因（例如 503 模型忙碌、400 參數不被接受），方便從終端機判斷問題
        logger.warning("AI 錯誤原因：%s：%s", type(error).__name__, str(error)[:200])
        logger.warning("AI 呼叫失敗：%s", error_kind)
        return None, error_kind


# ---------- v2.0 空殼（D 實作，spec 5.4、16.1） ----------

def parse_ai_json(text):
    """把 AI 回傳文字解析成 dict 或 list（spec 5.4）。
    輸入：text AI 回傳文字 str
    輸出：dict、list 或 None
    """
    if not isinstance(text, str):
        return None

    cleaned = text.strip()
    if cleaned.startswith("```"):
        first_newline = cleaned.find("\n")
        if first_newline >= 0:
            cleaned = cleaned[first_newline + 1 :]
        else:
            cleaned = cleaned[3:]
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3].strip()

    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, (dict, list)) else None
    except json.JSONDecodeError:
        pass

    for opening, closing in (("{", "}"), ("[", "]")):
        start = cleaned.find(opening)
        end = cleaned.rfind(closing)
        if start < 0 or end < start:
            continue
        try:
            parsed = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, (dict, list)):
            return parsed
    return None
