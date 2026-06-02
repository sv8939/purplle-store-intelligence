import asyncio
import os
import tempfile

import pytest

_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_db.close()
os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{_db.name}")


@pytest.fixture(scope="session", autouse=True)
def initialize_database():
    from app.database import get_session, init_db
    from app.main import load_pos_transactions

    async def setup() -> None:
        await init_db()
        async with get_session() as session:
            await load_pos_transactions(session)

    asyncio.run(setup())
    yield
    try:
        os.unlink(_db.name)
    except OSError:
        pass


@pytest.fixture(autouse=True)
async def clean_events():
    from sqlalchemy import delete

    from app.database import EventRecord, get_session

    async with get_session() as session:
        await session.execute(delete(EventRecord))
        await session.commit()
    yield
