from .schemas import OCRBlock, OCRProviderResult, OCRTextBlock
from .service import OCRService
from .sidecar_provider import is_ocr_sidecar, load_sidecar_ocr, sidecar_candidates

__all__ = [
    "OCRBlock",
    "OCRProviderResult",
    "OCRService",
    "OCRTextBlock",
    "is_ocr_sidecar",
    "load_sidecar_ocr",
    "sidecar_candidates",
]
