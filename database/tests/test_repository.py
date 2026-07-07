"""``BaseRepository`` taban sınıfının somut bir örnekle uçtan uca testi.

Faz 2 kapsamında henüz gerçek bir domain modeli (``User``, ``Instrument``
vb.) bulunmadığından, bu test dosyası kendi izole örnek modelini/domain
entity'sini tanımlar. Bu, ``BaseRepository``'nin genel CRUD davranışını
(Domain ↔ ORM ayrımı dahil) doğrulamak için yeterli ve doğru bir yöntemdir;
gerçek domain modelleri Faz 3'te eklendiğinde kendi repository'leri aynı
taban sınıfı miras alacaktır.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

import pytest
from sqlalchemy import String
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from bist_database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from bist_database.repository import BaseRepository
from bist_shared.exceptions import NotFoundError


# --- Test'e özgü ORM modeli (kalıcılık detayı) ---
class SampleWidgetOrm(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "sample_widgets"

    name: Mapped[str] = mapped_column(String(100), nullable=False)


# --- Test'e özgü Domain entity'si (saf Python, ORM'den habersiz) ---
@dataclass
class SampleWidget:
    name: str
    id: uuid.UUID = field(default_factory=uuid.uuid4)


class SampleWidgetRepository(BaseRepository[SampleWidgetOrm, SampleWidget]):
    model = SampleWidgetOrm

    def _to_domain(self, orm_obj: SampleWidgetOrm) -> SampleWidget:
        return SampleWidget(id=orm_obj.id, name=orm_obj.name)

    def _to_orm(self, domain_obj: SampleWidget) -> SampleWidgetOrm:
        return SampleWidgetOrm(id=domain_obj.id, name=domain_obj.name)


@pytest.fixture
def repository(db_session: AsyncSession) -> SampleWidgetRepository:
    return SampleWidgetRepository(db_session)


@pytest.mark.asyncio
async def test_add_and_get_by_id(repository: SampleWidgetRepository) -> None:
    created = await repository.add(SampleWidget(name="THYAO"))

    fetched = await repository.get_by_id(created.id)

    assert fetched.id == created.id
    assert fetched.name == "THYAO"
    assert isinstance(fetched, SampleWidget)


@pytest.mark.asyncio
async def test_get_by_id_raises_not_found(repository: SampleWidgetRepository) -> None:
    missing_id = uuid.uuid4()

    with pytest.raises(NotFoundError) as exc_info:
        await repository.get_by_id(missing_id)

    assert exc_info.value.error_code == "NOT_FOUND"
    assert str(missing_id) in exc_info.value.message


@pytest.mark.asyncio
async def test_find_by_id_returns_none_when_missing(repository: SampleWidgetRepository) -> None:
    result = await repository.find_by_id(uuid.uuid4())
    assert result is None


@pytest.mark.asyncio
async def test_list_all_returns_all_records(repository: SampleWidgetRepository) -> None:
    await repository.add(SampleWidget(name="THYAO"))
    await repository.add(SampleWidget(name="AFA"))

    results = await repository.list_all(limit=10, offset=0)

    names = {item.name for item in results}
    assert names == {"THYAO", "AFA"}


@pytest.mark.asyncio
async def test_list_all_respects_limit(repository: SampleWidgetRepository) -> None:
    for i in range(5):
        await repository.add(SampleWidget(name=f"WIDGET-{i}"))

    results = await repository.list_all(limit=2, offset=0)

    assert len(results) == 2


@pytest.mark.asyncio
async def test_exists_true_and_false(repository: SampleWidgetRepository) -> None:
    created = await repository.add(SampleWidget(name="THYAO"))

    assert await repository.exists(created.id) is True
    assert await repository.exists(uuid.uuid4()) is False


@pytest.mark.asyncio
async def test_count(repository: SampleWidgetRepository) -> None:
    assert await repository.count() == 0

    await repository.add(SampleWidget(name="THYAO"))
    await repository.add(SampleWidget(name="AFA"))

    assert await repository.count() == 2


@pytest.mark.asyncio
async def test_delete_removes_record(repository: SampleWidgetRepository) -> None:
    created = await repository.add(SampleWidget(name="THYAO"))

    await repository.delete(created.id)

    assert await repository.exists(created.id) is False


@pytest.mark.asyncio
async def test_delete_raises_not_found_when_missing(repository: SampleWidgetRepository) -> None:
    with pytest.raises(NotFoundError):
        await repository.delete(uuid.uuid4())
