"""baseline: Faz 2 sıfır noktası (henüz domain modeli yok)

Revision ID: b1a2c3d4e5f6
Revises:
Create Date: 2026-07-06 00:00:00

Bu migration bilinçli olarak boştur: Faz 2 kapsamında yalnızca kalıcılık
altyapısı (Base/engine/session/repository) kurulmuştur; ``users``,
``instruments``, ``price_history`` gibi somut domain tabloları Faz 3'te
eklenecektir (bkz. Belge 11, Faz 3). Bu revizyon, migration zincirinin
"epoch 0" (başlangıç) noktasını işaretler; böylece Faz 3'teki ilk gerçek
şema migration'ı ``down_revision`` olarak buraya referans verebilir ve
migration geçmişi baştan itibaren tutarlı kalır.
"""

from __future__ import annotations

from typing import Sequence, Union

# revision identifiers, used by Alembic.
revision: str = "b1a2c3d4e5f6"
down_revision: Union[str, None] = None
branch_labels: Union[Sequence[str], None] = None
depends_on: Union[Sequence[str], None] = None


def upgrade() -> None:
    """Faz 2'de oluşturulacak tablo yok; bu migration yalnızca zinciri başlatır."""


def downgrade() -> None:
    """Karşılık gelen upgrade() işlem yapmadığından burada da yapılacak bir şey yok."""
