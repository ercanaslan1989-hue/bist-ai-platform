"""bist_database — SQLAlchemy 2.0 async Base, engine/session yönetimi ve
generic repository temel sınıfı.

Bu paket, backend/collectors/ai_engine/scheduler modüllerinin tamamı
tarafından kalıcılık (persistence) katmanı olarak kullanılır. Somut domain
modelleri (``users``, ``instruments`` vb.) Faz 3'te ``bist_database.models``
altına eklenecektir; bu fazda yalnızca altyapı (Base/engine/session/
repository) yer alır.
"""

from bist_database.base import Base

__all__ = ["Base"]
