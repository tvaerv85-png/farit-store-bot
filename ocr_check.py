#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🔍 OCR-проверка скриншотов оплаты
==============================================================================
Проверяет что на скриншоте есть:
  • номер карты 2202 2082 0682 1325
  • сумма перевода (500 / 800 / 1000)

Если ОБА — возвращает True (оплата подтверждена).
"""

import os
import re

try:
    import pytesseract
    from PIL import Image
except ImportError:
    pytesseract = None
    Image = None

# Tesseract путь (Windows)
TESSERACT_CMD = None
for cand in [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Tesseract-OCR\tesseract.exe",
]:
    if os.path.exists(cand):
        TESSERACT_CMD = cand
        break

if TESSERACT_CMD and pytesseract:
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD


# =============================================================================
#  КАРТА И ЦЕНЫ
# =============================================================================
CARD_DIGITS = "2202208206821325"
VALID_AMOUNTS = {"500", "800", "1000", "300"}


def normalize(text):
    """Оставляем только цифры и буквы (нижний регистр)."""
    return re.sub(r"[^0-9a-zA-Zа-яА-ЯёЁ]", "", text)


def digits_only(text):
    return re.sub(r"[^0-9]", "", text)


def ocr_image(path):
    """Распознать текст с картинки. Несколько попыток с разными настройками."""
    if not pytesseract or not Image:
        return ""
    try:
        from PIL import ImageOps, ImageFilter
        img = Image.open(path).convert("L")

        # увеличиваем — мелкий текст лучше распознаётся
        w, h = img.size
        if w < 1200:
            img = img.resize((w * 2, h * 2))
        img = ImageOps.autocontrast(img)

        texts = []
        # несколько PSM
        for psm in (6, 4, 11):
            try:
                t = pytesseract.image_to_string(img, lang="rus+eng", config=f"--psm {psm}")
                texts.append(t)
            except Exception:
                pass

        texts.append(
            pytesseract.image_to_string(
                img.filter(ImageFilter.SHARPEN),
                lang="rus+eng", config="--psm 6"
            )
        )

        return "\n".join(texts)
    except Exception:
        return ""


def check_payment(photo_path, expected_amount=None):
    """
    Проверяет скриншот оплаты.

    Возвращает dict:
      {
        "ok": bool,
        "card_found": bool,
        "amount_found": bool,
        "text": str,       — распознанный текст
        "reason": str,
      }
    """
    text = ocr_image(photo_path)
    d = digits_only(text)

    card_found = CARD_DIGITS in d

    amounts = expected_amount and {str(expected_amount)} or VALID_AMOUNTS
    amount_found = any(a in d for a in amounts)

    ok = card_found and amount_found

    if ok:
        reason = "✅ Оплата подтверждена"
    elif not card_found:
        reason = "❌ Карта не найдена на скриншоте"
    else:
        reason = "❌ Сумма не найдена"

    return {
        "ok": ok,
        "card_found": card_found,
        "amount_found": amount_found,
        "text": text,
        "reason": reason,
    }
