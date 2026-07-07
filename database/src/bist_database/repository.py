"""Generic repository temel sınıfı.

Bkz. Belge 02, madde 7.1 (Domain Entity ↔ ORM Model Ayrımı — Denetim Belgesi
12 revizyonu): Application/Domain katmanları asla SQLAlchemy ORM modelini
doğrudan görmez; yalnızca saf Domain entity'leriyle çalışır. Bu taban sınıf,
somut repository'lerin ``_to_domain``/``_to_orm`` dönüştürücülerini
uygulamasını zorunlu kılar.

Bu modül, henüz hiçbir somut domain modeli tanımlanmadığı için (bunlar Faz
3'te ``stocks``/``auth`` gibi feature modülleriyle birlikte gelecektir)
kasıtlı olarak generic ve soyuttur; somut kullanımı ``database/tests/
test_repository.py`` içinde örnek bir model ile gösterilmiştir.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Generic, TypeVar
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bist_shared.exceptions import NotFoundError

ModelType = TypeVar("ModelType")
DomainType = TypeVar("DomainType")


class BaseRepository(ABC, Generic[ModelType, DomainType]):
    """CRUD işlemlerini Domain entity'leri üzerinden sunan taban repository.

    Alt sınıflar şunları tanımlamalıdır:
        - ``model``: ilişkili SQLAlchemy ORM sınıfı.
        - ``_to_domain``: ORM nesnesini Domain entity'sine çevirir.
        - ``_to_orm``: Domain entity'sini ORM nesnesine çevirir.
    """

    model: type[ModelType]

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @abstractmethod
    def _to_domain(self, orm_obj: ModelType) -> DomainType:
        """ORM modelini saf Domain entity'sine dönüştürür."""

    @abstractmethod
    def _to_orm(self, domain_obj: DomainType) -> ModelType:
        """Domain entity'sini kalıcılaştırılacak ORM modeline dönüştürür."""

    async def get_by_id(self, entity_id: UUID) -> DomainType:
        """Kayıt bulunamazsa ``NotFoundError`` fırlatır."""
        orm_obj = await self._session.get(self.model, entity_id)
        if orm_obj is None:
            raise NotFoundError(resource=self.model.__name__, identifier=str(entity_id))
        return self._to_domain(orm_obj)

    async def find_by_id(self, entity_id: UUID) -> DomainType | None:
        """Kayıt bulunamazsa (hata fırlatmadan) ``None`` döner."""
        orm_obj = await self._session.get(self.model, entity_id)
        return self._to_domain(orm_obj) if orm_obj is not None else None

    async def list_all(self, *, limit: int = 100, offset: int = 0) -> Sequence[DomainType]:
        """Sayfalanmış kayıt listesi döner."""
        stmt = select(self.model).limit(limit).offset(offset)
        result = await self._session.execute(stmt)
        return [self._to_domain(row) for row in result.scalars().all()]

    async def add(self, domain_obj: DomainType) -> DomainType:
        """Yeni bir Domain entity'sini kalıcılaştırır ve geri döner."""
        orm_obj = self._to_orm(domain_obj)
        self._session.add(orm_obj)
        await self._session.flush()
        await self._session.refresh(orm_obj)
        return self._to_domain(orm_obj)

    async def delete(self, entity_id: UUID) -> None:
        """Kayıt bulunamazsa ``NotFoundError`` fırlatır."""
        orm_obj = await self._session.get(self.model, entity_id)
        if orm_obj is None:
            raise NotFoundError(resource=self.model.__name__, identifier=str(entity_id))
        await self._session.delete(orm_obj)
        await self._session.flush()

    async def exists(self, entity_id: UUID) -> bool:
        """Verilen ID'ye sahip bir kaydın var olup olmadığını kontrol eder."""
        orm_obj = await self._session.get(self.model, entity_id)
        return orm_obj is not None

    async def count(self) -> int:
        """Tablo genelindeki toplam kayıt sayısını döner (SQL ``COUNT`` ile)."""
        stmt = select(func.count()).select_from(self.model)
        result = await self._session.execute(stmt)
        return int(result.scalar_one())


__all__ = ["BaseRepository", "ModelType", "DomainType"]
