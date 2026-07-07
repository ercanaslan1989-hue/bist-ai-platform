"""bist_shared — BIST AI Platformu modülleri arasında paylaşılan ortak katman.

Bu paket; özel hata sınıfları (``exceptions``), yapılandırılmış loglama
(``logging``), ortam tabanlı ayarlar (``config``), sabitler/enum'lar
(``constants``) ve genel yardımcı fonksiyonları (``utilities``) içerir.

Kural (Belge 01, madde 5.4): ``bist_shared`` hiçbir zaman ``backend``,
``database``, ``ai_engine``, ``collectors`` veya ``scheduler`` paketlerini
import etmez; döngüsel bağımlılığı önlemek için bağımlılık yönü her zaman
bu paketin dışına doğrudur.
"""

from bist_shared.constants import APP_VERSION

__version__ = APP_VERSION

__all__ = ["__version__"]
