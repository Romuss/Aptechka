"""
Repository for Medicine CRUD operations.

Key design notes
----------------
* All queries filter ``is_archived == False`` unless explicitly opting in.
* "After-open" expiry is computed **server-side** via SQLite's
  ``date(opened_date, '+N days')`` (see :func:`opened_expiration_date_expr`)
  so we don't load every opened medicine just to filter them in Python.
* ``get_stats()`` uses a single query with CASE WHEN so the counts are
  mutually consistent (the old version subtracted overlapping sets and
  could go negative).
* ``get_category_counts()`` is a single GROUP BY query replacing the old
  N+1 "loop over every Category" pattern in the handlers.
* ``search()`` matches name OR purpose only — semantic category search was
  surprising UX (typing "боль" returned every pain medicine regardless of
  name) and is removed. If we want it back later, expose a separate toggle.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Sequence

from sqlalchemy import and_, case, func, or_, select

from bot.models.base import get_session
from bot.models.enums import Category
from bot.models.medicine import Medicine, MedicineForm, DropType


def opened_expiration_date_expr():
    """SQL expression for ``date(opened_date, '+N days')`` on SQLite.

    Returns the effective post-opening expiration date for a medicine that
    has been opened. Used by :meth:`MedicineRepository.get_expiring_after_open`
    and :meth:`get_expired_after_open` to filter server-side.

    SQLite's ``date(date, '+N days')`` modifier is built here via
    :func:`sqlalchemy.func.concat` so SQLAlchemy emits a single expression
    that works with the aiosqlite dialect.
    """
    return func.date(
        Medicine.opened_date,
        func.concat("+", Medicine.shelf_life_after_open_days, " days"),
    )


class MedicineRepository:
    """Data access layer for Medicine model."""

    @staticmethod
    async def create(
        name: str,
        category: Category,
        expiration_date: date,
        form: MedicineForm = MedicineForm.TABLETS,
        drop_type: DropType | None = None,
        is_child: bool = False,
        purpose: str | None = None,
        opened_date: date | None = None,
        shelf_life_after_open_days: int | None = None,
        quantity: int | None = None,
        notes: str | None = None,
        photo_file_id: str | None = None,
    ) -> Medicine:
        """Create a new medicine record."""
        medicine = Medicine(
            name=name,
            category=category,
            form=form or MedicineForm.TABLETS,
            drop_type=drop_type,
            is_child=is_child,
            purpose=purpose,
            expiration_date=expiration_date,
            opened_date=opened_date,
            shelf_life_after_open_days=shelf_life_after_open_days,
            quantity=quantity,
            notes=notes,
            photo_file_id=photo_file_id,
        )
        async with get_session() as session:
            session.add(medicine)
            await session.flush()
            await session.refresh(medicine)
            return medicine

    @staticmethod
    async def get_by_id(medicine_id: int) -> Medicine | None:
        """Get medicine by ID."""
        async with get_session() as session:
            result = await session.execute(
                select(Medicine).where(
                    Medicine.id == medicine_id,
                    Medicine.is_archived == False,  # noqa: E712
                )
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def get_all(
        include_archived: bool = False,
        offset: int | None = None,
        limit: int | None = None,
    ) -> Sequence[Medicine]:
        """Get all non-archived medicines with optional pagination."""
        async with get_session() as session:
            query = select(Medicine)
            if not include_archived:
                query = query.where(Medicine.is_archived == False)  # noqa: E712
            query = query.order_by(Medicine.expiration_date)
            if offset is not None:
                query = query.offset(offset)
            if limit is not None:
                query = query.limit(limit)
            result = await session.execute(query)
            return result.scalars().all()

    @staticmethod
    async def count(include_archived: bool = False) -> int:
        """Count total non-archived medicines."""
        async with get_session() as session:
            query = select(func.count(Medicine.id))
            if not include_archived:
                query = query.where(Medicine.is_archived == False)  # noqa: E712
            result = await session.execute(query)
            return result.scalar() or 0

    @staticmethod
    async def get_by_category(
        category: Category, include_archived: bool = False
    ) -> Sequence[Medicine]:
        """Get medicines by category."""
        async with get_session() as session:
            query = select(Medicine).where(Medicine.category == category)
            if not include_archived:
                query = query.where(Medicine.is_archived == False)  # noqa: E712
            query = query.order_by(Medicine.expiration_date)
            result = await session.execute(query)
            return result.scalars().all()

    @staticmethod
    async def get_category_counts() -> list[tuple[Category, int]]:
        """Return ``(category, count)`` pairs for non-archived medicines.

        A single GROUP BY query replacing the old N+1 "loop over every
        Category" pattern in the handlers. Categories with zero medicines
        are NOT included, matching the previous behavior.
        """
        async with get_session() as session:
            stmt = (
                select(Medicine.category, func.count(Medicine.id))
                .where(Medicine.is_archived == False)  # noqa: E712
                .group_by(Medicine.category)
            )
            result = await session.execute(stmt)
            out: list[tuple[Category, int]] = []
            for category_value, count in result.all():
                if isinstance(category_value, Category):
                    cat = category_value
                else:
                    try:
                        cat = Category(category_value)
                    except ValueError:
                        continue
                out.append((cat, int(count)))
            return out

    @staticmethod
    async def get_child_medicines(
        include_archived: bool = False,
    ) -> Sequence[Medicine]:
        """Get all children's medicines."""
        async with get_session() as session:
            query = select(Medicine).where(Medicine.is_child == True)  # noqa: E712
            if not include_archived:
                query = query.where(Medicine.is_archived == False)  # noqa: E712
            query = query.order_by(Medicine.expiration_date)
            result = await session.execute(query)
            return result.scalars().all()

    @staticmethod
    async def get_expiring(days: int = 7) -> Sequence[Medicine]:
        """Medicines whose shelf-life expiration falls within ``days``.

        Only medicines that are NOT already expired (``expiration_date >= today``)
        are returned, so this set is disjoint from :meth:`get_expired`.
        """
        today = date.today()
        target = today + timedelta(days=days)
        async with get_session() as session:
            query = (
                select(Medicine)
                .where(
                    Medicine.is_archived == False,  # noqa: E712
                    Medicine.expiration_date >= today,
                    Medicine.expiration_date <= target,
                )
                .order_by(Medicine.expiration_date)
            )
            result = await session.execute(query)
            return result.scalars().all()

    @staticmethod
    async def get_expired() -> Sequence[Medicine]:
        """Medicines whose shelf-life expiration date is in the past."""
        today = date.today()
        async with get_session() as session:
            query = (
                select(Medicine)
                .where(
                    Medicine.is_archived == False,  # noqa: E712
                    Medicine.expiration_date < today,
                )
                .order_by(Medicine.expiration_date)
            )
            result = await session.execute(query)
            return result.scalars().all()

    @staticmethod
    async def get_expiring_after_open(days: int = 7) -> Sequence[Medicine]:
        """Medicines whose *post-opening* expiration falls within ``days``.

        Computed server-side via SQLite ``date(opened_date, '+N days')``.
        """
        today = date.today()
        target = today + timedelta(days=days)
        opened_exp = opened_expiration_date_expr()
        async with get_session() as session:
            query = (
                select(Medicine)
                .where(
                    Medicine.is_archived == False,  # noqa: E712
                    Medicine.opened_date.isnot(None),
                    Medicine.shelf_life_after_open_days.isnot(None),
                    opened_exp >= today,
                    opened_exp <= target,
                )
                .order_by(Medicine.expiration_date)
            )
            result = await session.execute(query)
            return result.scalars().all()

    @staticmethod
    async def get_expired_after_open() -> Sequence[Medicine]:
        """Medicines whose *post-opening* expiration date is in the past.

        Computed server-side via SQLite ``date(opened_date, '+N days')``.
        """
        today = date.today()
        opened_exp = opened_expiration_date_expr()
        async with get_session() as session:
            query = (
                select(Medicine)
                .where(
                    Medicine.is_archived == False,  # noqa: E712
                    Medicine.opened_date.isnot(None),
                    Medicine.shelf_life_after_open_days.isnot(None),
                    opened_exp < today,
                )
                .order_by(Medicine.expiration_date)
            )
            result = await session.execute(query)
            return result.scalars().all()

    @staticmethod
    async def update(
        medicine_id: int,
        **kwargs,
    ) -> Medicine | None:
        """Update a medicine's fields. Only provided fields are updated."""
        async with get_session() as session:
            result = await session.execute(
                select(Medicine).where(
                    Medicine.id == medicine_id,
                    Medicine.is_archived == False,  # noqa: E712
                )
            )
            medicine = result.scalar_one_or_none()
            if medicine is None:
                return None

            for key, value in kwargs.items():
                if hasattr(medicine, key):
                    setattr(medicine, key, value)

            await session.flush()
            await session.refresh(medicine)
            return medicine

    @staticmethod
    async def archive(medicine_id: int) -> bool:
        """Soft-delete a medicine by setting is_archived = True."""
        async with get_session() as session:
            result = await session.execute(
                select(Medicine).where(
                    Medicine.id == medicine_id,
                    Medicine.is_archived == False,  # noqa: E712
                )
            )
            medicine = result.scalar_one_or_none()
            if medicine is None:
                return False
            medicine.is_archived = True
            return True

    @staticmethod
    async def restore(medicine_id: int) -> Medicine | None:
        """Un-archive a medicine. Returns the restored medicine or None."""
        async with get_session() as session:
            result = await session.execute(
                select(Medicine).where(
                    Medicine.id == medicine_id,
                    Medicine.is_archived == True,  # noqa: E712
                )
            )
            medicine = result.scalar_one_or_none()
            if medicine is None:
                return None
            medicine.is_archived = False
            await session.flush()
            await session.refresh(medicine)
            return medicine

    @staticmethod
    async def get_archived(
        offset: int | None = None,
        limit: int | None = None,
    ) -> Sequence[Medicine]:
        """Get archived medicines (for restore flow)."""
        async with get_session() as session:
            query = (
                select(Medicine)
                .where(Medicine.is_archived == True)  # noqa: E712
                .order_by(Medicine.updated_at.desc())
            )
            if offset is not None:
                query = query.offset(offset)
            if limit is not None:
                query = query.limit(limit)
            result = await session.execute(query)
            return result.scalars().all()

    @staticmethod
    async def count_archived() -> int:
        """Count archived medicines."""
        async with get_session() as session:
            result = await session.execute(
                select(func.count(Medicine.id)).where(
                    Medicine.is_archived == True  # noqa: E712
                )
            )
            return result.scalar() or 0

    @staticmethod
    async def search(query: str) -> Sequence[Medicine]:
        """Search medicines by name, purpose, AND enum-value matches (form,
        drop sub-type, category).

        Why enum matching?
        -----------------
        The DB stores enum fields as the enum NAME (e.g. ``form='DROPS'``,
        ``drop_type='EYE'``, ``category='NOSE'``), not the Russian ``.value``
        (e.g. ``капли`` / ``глазные`` / ``нос``). A user typing «капли» or
        «глаз» would otherwise find nothing: the medicine may not have the
        word in its name/purpose. We resolve ``q`` against each enum's
        ``.value`` and let a row match if its enum-name matches.

        Why Python-side text matching?
        ------------------------------
        SQLite's ``lower()`` is a NO-OP for Cyrillic (it only folds ASCII
        case) and ``ilike`` doesn't fix that, so a SQL ``LIKE`` on a stored
        capitalized Cyrillic name with a lowercase query returns nothing.
        The medicine set is tiny (a few dozen rows), so we load all active
        medicines once and filter in Python where ``str.lower()`` correctly
        Unicode-casefolds.

        Final matching rule (any of):
        * ``q`` is a substring of ``name`` (case-insensitive, Unicode-aware);
        * ``q`` is a substring of ``purpose``;
        * ``q`` matches the ``.value`` of a ``MedicineForm`` / ``DropType`` /
          ``Category`` member — every row tagged with that enum matches,
          regardless of name text.
        """
        q = (query or "").strip().lower()
        if not q:
            return []

        def _resolve_enum_names(enum_cls: type) -> set[str]:
            """Member .names whose .value (Russian label) is matched by the
            query via substring (either direction) or exact equality."""
            names: set[str] = set()
            for member in enum_cls:
                value = member.value.lower()
                if q == value or q in value or value in q:
                    names.add(member.name)
            return names

        form_names = _resolve_enum_names(MedicineForm)
        drop_names = _resolve_enum_names(DropType)
        cat_names = _resolve_enum_names(Category)

        async with get_session() as session:
            stmt = (
                select(Medicine)
                .where(Medicine.is_archived == False)  # noqa: E712
                .order_by(Medicine.expiration_date)
            )
            rows = (await session.execute(stmt)).scalars().all()

        out: list[Medicine] = []
        for m in rows:
            is_enum = (
                (m.form is not None and m.form.name in form_names)
                or (m.drop_type is not None and m.drop_type.name in drop_names)
                or (m.category is not None and m.category.name in cat_names)
            )
            is_text = (
                q in (m.name or "").lower()
                or q in (m.purpose or "").lower()
            )
            if is_enum or is_text:
                out.append(m)
        return out

    @staticmethod
    async def clear_all() -> int:
        """Archive all active medicines. Returns count of archived items."""
        async with get_session() as session:
            result = await session.execute(
                select(Medicine).where(Medicine.is_archived == False)  # noqa: E712
            )
            medicines = result.scalars().all()
            count = 0
            for m in medicines:
                m.is_archived = True
                count += 1
            return count

    @staticmethod
    async def get_stats() -> dict:
        """Get statistics about medicines via a single counts query.

        Returns a dict with keys:
            total, expired, expiring, expired_after_open, healthy

        Counts are mutually consistent: ``expired`` + ``expiring`` + ``healthy``
        partition the active set by shelf-life expiration; ``expired_after_open``
        is computed separately because a medicine can be shelf-life-healthy
        but expired-after-opening.
        """
        today = date.today()
        target = today + timedelta(days=7)

        async with get_session() as session:
            stmt = select(
                func.count(Medicine.id).label("total"),
                func.sum(
                    case(
                        (Medicine.expiration_date < today, 1),
                        else_=0,
                    )
                ).label("expired"),
                func.sum(
                    case(
                        (
                            and_(
                                Medicine.expiration_date >= today,
                                Medicine.expiration_date <= target,
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ).label("expiring"),
            ).where(Medicine.is_archived == False)  # noqa: E712

            row = (await session.execute(stmt)).one()
            total = int(row.total or 0)
            expired = int(row.expired or 0)
            expiring = int(row.expiring or 0)

            expired_open_list = await MedicineRepository.get_expired_after_open()
            expired_after_open = len(expired_open_list)

            healthy = max(total - expired - expiring, 0)

            return {
                "total": total,
                "expired": expired,
                "expiring": expiring,
                "expired_after_open": expired_after_open,
                "healthy": healthy,
            }
