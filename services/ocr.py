import io
import re


def extract_fsc_from_image(image_bytes: bytes) -> str | None:
    """이미지에서 FSC 번호 추출. pytesseract 미설치 시 None 반환."""
    try:
        import pytesseract
        from PIL import Image

        image = Image.open(io.BytesIO(image_bytes))
        # Upscale small images for better OCR accuracy
        w, h = image.size
        if w < 1000:
            image = image.resize((w * 2, h * 2))

        text = pytesseract.image_to_string(image, config="--psm 6")
        normalized = re.sub(r"\s+", "", text.upper())
        match = re.search(r"FSC[-]?C[-]?(\d{6})", normalized)
        if match:
            return f"FSC-C{match.group(1)}"
    except ImportError:
        pass
    except Exception:
        pass
    return None


def is_ocr_available() -> bool:
    try:
        import pytesseract  # noqa: F401
        from PIL import Image  # noqa: F401
        return True
    except ImportError:
        return False
