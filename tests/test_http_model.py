"""Nine API operations checked against an independent dictionary model."""
from time import time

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
STAGES = st.sampled_from([None, "done", "idle", "error"])


class HttpModel(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.client = APIClient(transport=TestClient(self.app()))
        self.entities, self.instructions, self.replies = {}, {}, {}

    def app(self):
        return create_app(converter=dummy_converter)

    def teardown(self):
        self.client.close()

    @staticmethod
    def check_row(actual, expected):
        assert set(actual) == set(expected)
        for name, value in expected.items():
            if name in ("created", "launched"):
                assert value[0] <= actual[name] <= value[1]
            else:
                assert actual[name] == value

    def check_rows(self, actual, expected):
        assert len(actual) == len(expected)
        assert {row["id"] for row in actual} == set(expected)
        for row in actual:
            self.check_row(row, expected[row["id"]])

    def retrieve(self, method, identifier, expected):
        if identifier in expected:
            self.check_row(method(identifier), expected[identifier])
        else:
            with pytest.raises(httpx.HTTPStatusError) as error:
                method(identifier)
            assert error.value.response.status_code == 404

    @rule(identifier=IDS, locale=LABELS)
    def store_entity(self, identifier, locale):
        before = int(time())
        actual = self.client.api_store_entity(
            identifier, ip="::1", locale=locale, platform="macOS")
        if identifier not in self.entities:
            self.entities[identifier] = dict(
                id=identifier, ip="::1", locale=locale, platform="macOS",
                created=(before, int(time())))
        self.check_row(actual, self.entities[identifier])

    @rule(locale=st.one_of(st.none(), LABELS))
    def show_entity(self, locale):
        expected = {key: row for key, row in self.entities.items()
                    if locale is None or row["locale"] == locale}
        filters = {} if locale is None else {"locale": locale}
        self.check_rows(self.client.api_show_entity(**filters), expected)

    @rule(identifier=IDS)
    def retrieve_entity(self, identifier):
        self.retrieve(self.client.api_retrieve_entity, identifier, self.entities)

    @rule(identifier=IDS, entity=IDS, tags=LABELS, argument=LABELS)
    def store_instruction(self, identifier, entity, tags, argument):
        if identifier not in self.instructions and entity not in self.entities:
            with pytest.raises(httpx.HTTPStatusError) as error:
                self.client.api_store_instruction(
                    identifier, argument, entity=entity, tags=tags)
            assert error.value.response.status_code == 404
            return
        before = int(time())
        actual = self.client.api_store_instruction(
            identifier, argument, entity=entity, tags=tags)
        if identifier not in self.instructions:
            bounds = (before, int(time()))
            self.instructions[identifier] = dict(
                id=identifier, entity=entity, argument=argument, tags=tags,
                description="", created=bounds, launched=bounds, stage="done")
            self.replies[identifier] = dict(
                id=identifier, instruction=identifier, created=bounds,
                stage="done", response=argument, error="", cache_hit=0)
        self.check_row(actual, self.instructions[identifier])

    @rule(entity=IDS, stage=STAGES)
    def show_instruction(self, entity, stage):
        expected = {key: row for key, row in self.instructions.items()
                    if row["entity"] == entity and
                    (stage is None or row["stage"] == stage)}
        filters = {} if stage is None else {"stage": stage}
        self.check_rows(
            self.client.api_show_instruction(entity, **filters), expected)

    @rule(identifier=IDS)
    def retrieve_instruction(self, identifier):
        self.retrieve(self.client.api_retrieve_instruction,
                      identifier, self.instructions)

    @rule(instruction=IDS, stage=STAGES)
    def show_reply(self, instruction, stage):
        expected = {key: row for key, row in self.replies.items()
                    if row["instruction"] == instruction and
                    (stage is None or row["stage"] == stage)}
        filters = {} if stage is None else {"stage": stage}
        self.check_rows(self.client.api_show_reply(instruction, **filters), expected)

    @rule(identifier=IDS)
    def retrieve_reply(self, identifier):
        self.retrieve(self.client.api_retrieve_reply, identifier, self.replies)

    @rule()
    def show_report(self):
        self.compare_report()

    @rule(omitted=st.sampled_from(list(HEADERS)))
    def mandatory_headers(self, omitted):
        headers = dict(HEADERS, **{omitted: ""})
        response = self.client.http.put("/api/store-entity/1", headers=headers)
        assert response.status_code == (415 if omitted == "content-type" else 406)

    @rule(entity=IDS)
    def reject_empty_argument(self, entity):
        with pytest.raises(httpx.HTTPStatusError) as error:
            self.client.api_store_instruction(99, "", entity=entity)
        assert error.value.response.status_code == (
            422 if entity in self.entities else 404)

    @invariant()
    def compare_report(self):
        expected = set()
        for identifier, row in self.entities.items():
            tags = [task["tags"] for task in self.instructions.values()
                    if task["entity"] == identifier]
            expected.update((row["locale"], tag) for tag in tags or [None])
        actual = self.client.api_show_report()
        assert len(actual) == len(expected)
        assert {(row["locale"], row["tags"]) for row in actual} == expected

    @invariant()
    def compare_complete_state(self):
        self.check_rows(self.client.api_show_entity(), self.entities)
        for identifier in self.entities:
            expected = {key: row for key, row in self.instructions.items()
                        if row["entity"] == identifier}
            self.check_rows(self.client.api_show_instruction(identifier), expected)
        for identifier in self.instructions:
            self.retrieve_instruction(identifier)
            self.retrieve_reply(identifier)
            self.check_rows(self.client.api_show_reply(identifier),
                            {identifier: self.replies[identifier]})


TestHTTP = HttpModel.TestCase
TestHTTP.settings = settings(
    max_examples=50, stateful_step_count=30, deadline=None,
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
