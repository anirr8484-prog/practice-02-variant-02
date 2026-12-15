from threading import Lock
from time import time

REPORT_WINDOW = 8 * 60


def report(entities, instructions):
    cutoff = int(time()) - REPORT_WINDOW
    tags = {}
    for instruction in instructions:
        tags.setdefault(instruction["entity"], set()).add(instruction["tags"])
    pairs = dict.fromkeys(
        (row["locale"], tag)
        for row in entities if row["created"] >= cutoff
        for tag in sorted(tags.get(row["id"], ())) or (None,)
    )
    return [{"locale": locale, "tags": tag} for locale, tag in pairs]


class MemoryStore:
    def __init__(self):
        self.lock = Lock()
        self.tables = {name: {} for name in ("entity", "instruction", "reply")}

    def insert(self, table, row):
        with self.lock:
            records = self.tables[table]
            existing = records.setdefault(row["id"], row)
            return dict(existing), existing is row

    def put(self, table, row):
        self.tables[table][row["id"]] = dict(row)
        return row

    def get(self, table, identifier):
        return dict(self.tables[table][identifier])

    def find(self, table, **filters):
        return [
            dict(row) for row in self.tables[table].values()
            if all(row[name] == value for name, value in filters.items())
        ]

    def finish(self, instruction, reply):
        self.put("reply", reply)
        self.put("instruction", dict(instruction, stage=reply["stage"]))
