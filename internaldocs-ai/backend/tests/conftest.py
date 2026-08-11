import os

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, User
from app.services.embeddings import get_embedding_model

# A separate database from the app's own, so running tests never touches
# real dev data. Defaults to the same Postgres server/credentials used in
# docker-compose, just a different database name.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://raguser:ragpassword@db:5432/ragdb_test"
)


@pytest.fixture(scope="session")
def db_engine():
    base_url, test_db_name = TEST_DATABASE_URL.rsplit("/", 1)

    # CREATE DATABASE can't run inside a transaction block, hence a separate
    # autocommit connection to the default "ragdb" just to ensure the test
    # database exists.
    admin_engine = create_engine(f"{base_url}/ragdb", isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": test_db_name}
        ).first()
        if not exists:
            conn.execute(text(f"CREATE DATABASE {test_db_name}"))
    admin_engine.dispose()

    engine = create_engine(TEST_DATABASE_URL)
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.commit()

    # Tests care about the current model definitions, not migration history,
    # so create_all() against a disposable test DB is the standard pattern —
    # Alembic migrations are exercised separately (see README).
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    # Warm the embedding model once per test session, up front — same
    # reasoning as the app's startup lifespan hook (see app/main.py).
    get_embedding_model()

    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    """Wraps each test in an outer transaction plus a SAVEPOINT, so that even
    though the code under test calls session.commit() (as our real endpoints
    and background tasks do), everything is rolled back at the end and no
    test can leak data into another.
    """
    connection = db_engine.connect()
    outer_transaction = connection.begin()

    TestSession = sessionmaker(bind=connection)
    session = TestSession()
    session.begin_nested()

    @event.listens_for(session, "after_transaction_end")
    def _restart_savepoint(sess, transaction):
        if transaction.nested and not transaction._parent.nested:
            sess.begin_nested()

    yield session

    session.close()
    outer_transaction.rollback()
    connection.close()


@pytest.fixture()
def real_session(db_engine):
    """For tests that exercise code which manages its own session lifecycle
    (background tasks calling their own commit()/rollback(), like
    ingest_document_version) — unlike `db_session`, this commits for real to
    the scratch test database instead of an outer-transaction rollback.

    That's necessary here specifically because the code under test opens its
    *own* SessionLocal() on a separate connection, the same way it does in
    production; a real rollback() on that connection must not be able to
    reach back and undo `db_session`'s SAVEPOINT-based bookkeeping on a
    different connection. Rows created via this fixture are real commits, so
    they persist until the next full `db_engine` reset (session-scoped) —
    acceptable since each test here uses a uniquely-named Knowledge Base.
    """
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture()
def test_user(db_session) -> User:
    """A KnowledgeBase now requires an owner — this is the default owner for
    tests that don't care about auth itself, just need a valid FK target.
    Safe to use a fixed email since db_session rolls back after each test.
    """
    user = User(email="owner@example.com", hashed_password="not-a-real-hash")
    db_session.add(user)
    db_session.flush()
    return user
