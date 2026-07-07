from datetime import timezone

import pytest

from bist_shared.utilities import compute_pagination, generate_request_id, mask_email, utcnow


def test_utcnow_is_timezone_aware() -> None:
    now = utcnow()
    assert now.tzinfo == timezone.utc


def test_generate_request_id_is_unique_and_hex() -> None:
    ids = {generate_request_id() for _ in range(200)}
    assert len(ids) == 200
    for value in ids:
        assert len(value) == 32
        int(value, 16)  # ValueError fırlatmamalı (hex olmalı)


@pytest.mark.parametrize(
    ("email", "expected"),
    [
        ("ab@example.com", "a*@example.com"),
        ("a@example.com", "a*@example.com"),
        ("johndoe@example.com", "j*****e@example.com"),
        ("invalid-email", "***"),
        ("@example.com", "***"),
        ("user@", "***"),
    ],
)
def test_mask_email(email: str, expected: str) -> None:
    assert mask_email(email) == expected


def test_compute_pagination_first_page() -> None:
    assert compute_pagination(page=1, page_size=20) == (20, 0)


def test_compute_pagination_third_page() -> None:
    assert compute_pagination(page=3, page_size=20) == (20, 40)


def test_compute_pagination_clamps_to_max() -> None:
    limit, offset = compute_pagination(page=1, page_size=500, max_page_size=100)
    assert limit == 100
    assert offset == 0


def test_compute_pagination_invalid_page_raises() -> None:
    with pytest.raises(ValueError, match="page"):
        compute_pagination(page=0, page_size=20)


def test_compute_pagination_invalid_page_size_raises() -> None:
    with pytest.raises(ValueError, match="page_size"):
        compute_pagination(page=1, page_size=0)
