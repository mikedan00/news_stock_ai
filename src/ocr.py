from __future__ import annotations

import tempfile
from pathlib import Path
from PIL import Image


def ocr_image(uploaded_file) -> str:
    """Return OCR text. PaddleOCR is attempted first if installed, then pytesseract."""
    suffix = Path(uploaded_file.name).suffix if hasattr(uploaded_file, "name") else ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded_file.getbuffer())
        image_path = tmp.name

    # PaddleOCR path
    try:
        from paddleocr import PaddleOCR  # type: ignore
        ocr = PaddleOCR(lang="korean", use_angle_cls=True, show_log=False)
        result = ocr.ocr(image_path, cls=True)
        lines: list[str] = []
        for page in result or []:
            for line in page or []:
                try:
                    lines.append(line[1][0])
                except Exception:
                    pass
        if lines:
            return "\n".join(lines)
    except Exception:
        pass

    # Tesseract fallback
    try:
        import pytesseract  # type: ignore
        img = Image.open(image_path)
        return pytesseract.image_to_string(img, lang="kor+eng")
    except Exception as e:
        return f"[OCR 실패] OCR 엔진을 설치하거나 아래 OCR 보정 텍스트에 직접 붙여넣으세요. 원인: {e}"
