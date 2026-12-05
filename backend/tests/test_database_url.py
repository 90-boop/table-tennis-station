import unittest

from sqlalchemy import create_engine

from app.database import _normalize_database_url


class DatabaseUrlTests(unittest.TestCase):
    def test_standard_postgres_urls_use_psycopg_three(self) -> None:
        for url in (
            "postgres://user:pass@localhost:5432/station",
            "postgresql://user:pass@localhost:5432/station",
        ):
            with self.subTest(url=url):
                engine = create_engine(_normalize_database_url(url))
                try:
                    self.assertEqual(engine.dialect.driver, "psycopg")
                finally:
                    engine.dispose()
