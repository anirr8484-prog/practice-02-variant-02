from fastapi.testclient import TestClient
import httpx
import pytest
from hypothesis import settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

from src.api import create_app
from src.client import APIClient, HEADERS
from src.processing import test_converter as dummy_converter

IDS = st.integers(1, 4)
LABELS = st.sampled_from(["ru", "en"])


class HttpModel(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.client = APIClient(transport=TestClient(self.app()))
        self.entities = {}
        self.instructions = {}
        self.replies = {}

    def app(self):
        return create_app(converter=dummy_converter)

    def teardown(self):
        self.client.close()

    @rule(identifier=IDS, locale=LABELS)
    def create_entity(self, identifier, locale):
        row = self.client.api_store_entity(
            identifier, ip="::1", locale=locale, platform="macOS",
        )
        expected = self.entities.setdefault(identifier, row)
        assert row == expected
        assert row["id"] == identifier
        if expected is row:
            assert row["locale"] == locale
        assert self.client.api_retrieve_entity(identifier) == expected

    @rule(identifier=IDS, entity=IDS, tags=LABELS, argument=LABELS)
    def create_instruction(self, identifier, entity, tags, argument):
        if identifier not in self.instructions and entity not in self.entities:
            with pytest.raises(httpx.HTTPStatusError) as error:
                self.client.api_store_instruction(
                    identifier, argument, entity=entity, tags=tags
                )
            assert error.value.response.status_code == 404
            return
        row = self.client.api_store_instruction(
            identifier, argument, entity=entity, tags=tags,
        )
        expected = self.instructions.setdefault(identifier, row)
        assert row == expected
        assert row["stage"] == "done"
        if row is expected:
            assert (row["entity"], row["tags"], row["argument"]) == (
                entity, tags, argument,
            )
        assert self.client.api_retrieve_instruction(identifier) == expected
        reply = self.client.api_retrieve_reply(identifier)
        assert reply["instruction"] == identifier
        assert reply["response"] == expected["argument"]
        assert reply["stage"] == "done"
        assert self.replies.setdefault(identifier, reply) == reply
        assert self.client.api_show_reply(identifier, stage="done") == [reply]

    @rule(identifier=IDS, locale=LABELS)
    def compare_filters(self, identifier, locale):
        rows = self.client.api_show_entity(locale=locale)
        assert sorted(row["id"] for row in rows) == sorted(
            row["id"] for row in self.entities.values()
            if row["locale"] == locale
        )
        rows = self.client.api_show_instruction(identifier, stage="done")
        assert sorted(rows, key=lambda row: row["id"]) == sorted(
            (row for row in self.instructions.values()
             if row["entity"] == identifier), key=lambda row: row["id"],
        )
        expected = self.replies.get(identifier)
        assert self.client.api_show_reply(identifier) == (
            [expected] if expected else []
        )

    @rule(omitted=st.sampled_from(list(HEADERS)))
    def mandatory_headers(self, omitted):
        headers = dict(HEADERS)
        headers[omitted] = ""
        response = self.client.http.put(
            "/api/store-entity/1", headers=headers,
        )
        assert response.status_code == (
            415 if omitted == "content-type" else 406
        )

    @invariant()
    def compare_report(self):
        expected = set()
        for identifier, row in self.entities.items():
            items = [
                task["tags"] for task in self.instructions.values()
                if task["entity"] == identifier
            ]
            expected.update((row["locale"], tag) for tag in items or [None])
        report = self.client.api_show_report()
        assert len(report) == len(expected)
        assert {(row["locale"], row["tags"]) for row in report} == expected


TestHTTP = HttpModel.TestCase
TestHTTP.settings = settings(
    max_examples=30, stateful_step_count=20, deadline=None,
)


class SQLiteHttpModel(HttpModel):
    def app(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from src.database import SQLiteStore

        self.directory = TemporaryDirectory()
        self.store = SQLiteStore(Path(self.directory.name) / "test.sqlite")
        return create_app(store=self.store, converter=dummy_converter)

    def teardown(self):
        super().teardown()
        self.store.database.disconnect()
        self.directory.cleanup()


TestSQLiteHTTP = SQLiteHttpModel.TestCase
TestSQLiteHTTP.settings = TestHTTP.settings
