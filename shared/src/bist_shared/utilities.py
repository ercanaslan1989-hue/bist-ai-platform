"""Modüller arası paylaşılan genel yardımcı (utility) fonksiyonlar.

Bu modül, framework/DB bağımsız saf fonksiyonlar içerir; herhangi bir dış
pakete bağımlı değildir (stdlib dışında).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone


def utcnow() -> datetime:
    """Zaman dilimi bilgisi (UTC) içeren, tutarlı bir "şimdi" değeri döner.

    Veritabanına yazılan veya loglara düşen tüm zaman damgaları bu fonksiyon
    üzerinden üretilmelidir; ``datetime.now()`` (naive) doğrudan kullanılmaz.
    """
    return datetime.now(timezone.utc)


def generate_request_id() -> str:
    """32 karakterlik, hex biçiminde benzersiz bir istek kimliği üretir."""
    return uuid.uuid4().hex


def mask_email(email: str) -> str:
    """E-postayı loglarda güvenli biçimde göstermek için maskeler.

    KVKK ve genel log-güvenliği ilkeleri gereği (bkz. Belge 07, madde 11),
    kullanıcı e-postaları ham haliyle loglara yazılmamalıdır.

    Örnekler:
        >>> mask_email("johndoe@example.com")
        'j*****e@example.com'
        >>> mask_email("ab@example.com")
        'a*@example.com'
        >>> mask_email("invalid-email")
        '***'
    """
    if "@" not in email:
        return "***"

    local, _, domain = email.partition("@")
    if not local or not domain:
        return "***"

    if len(local) <= 2:
        masked_local = local[0] + "*" * max(len(local) - 1, 1)
    else:
        masked_local = local[0] + "*" * (len(local) - 2) + local[-1]

    return f"{masked_local}@{domain}"


def compute_pagination(page: int, page_size: int, *, max_page_size: int = 100) -> tuple[int, int]:
    """Sayfa numarasından (1-indeksli) SQL ``LIMIT``/``OFFSET`` çiftini hesaplar.

    Args:
        page: 1'den başlayan sayfa numarası.
        page_size: İstenen sayfa boyutu.
        max_page_size: İzin verilen azami sayfa boyutu (aşımlarda kırpılır).

    Returns:
        ``(limit, offset)`` çifti.

    Raises:
        ValueError: ``page`` veya ``page_size`` 1'den küçükse.
    """
    if page < 1:
        raise ValueError("page 1 veya daha büyük olmalıdır.")
    if page_size < 1:
        raise ValueError("page_size 1 veya daha büyük olmalıdır.")

    limit = min(page_size, max_page_size)
    offset = (page - 1) * limit
    return limit, offset


__all__ = ["utcnow", "generate_request_id", "mask_email", "compute_pagination"]
