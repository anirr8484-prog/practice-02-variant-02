from pathlib import Path

from pony.orm import (
    Database, ObjectNotFound, Optional, PrimaryKey, Required, Set, db_session,
)

REFERENCES = {"entity", "instruction"}


def register_tables(database):
    class ClientEntity(database.Entity):
        _table_ = "Entity"
        id = PrimaryKey(int, size=64, auto=False)
        created = Required(int, size=64)
        ip = Required(str)
        locale = Required(str)
        platform = Required(str)
        instructions = Set("Instruction")

    class Instruction(database.Entity):
        id = PrimaryKey(int, size=64, auto=False)
        created = Required(int, size=64)
        argument = Required(str)
        entity = Required(ClientEntity)
        description = Optional(str)
        tags = Optional(str)
        stage = Required(str)
        launched = Required(int, size=64)

        replies = Set("Reply")

    class Reply(database.Entity):
        id = PrimaryKey(int, size=64, auto=False)
        created = Required(int, size=64)
        response = Optional(str)
        stage = Required(str)
        error = Optional(str)
        instruction = Required(Instruction)
        cache_hit = Required(int)

    return {"entity": ClientEntity, "instruction": Instruction, "reply": Reply}


class SQLiteStore:
    def __init__(self, path):
        self.database = Database()
        self.tables = register_tables(self.database)
        self.database.bind("sqlite", str(Path(path).resolve()), create_db=True)
        self.database.generate_mapping(create_tables=True)

    def convert_references(self, fields):
        return {
            key: self.tables[key][value] if key in REFERENCES else value
            for key, value in fields.items()
        }

    def serialize(self, record):
        return record.to_dict(with_lazy=True)

    def save(self, table, row):
        model = self.tables[table]
        fields = self.convert_references(row)
        record = model.get(id=row["id"])
        if record is None:
            model(**fields)
        else:
            fields.pop("id")
            record.set(**fields)

    @db_session(immediate=True)
    def insert(self, table, row):
        model = self.tables[table]
        record = model.get(id=row["id"])
        if record is not None:
            return self.serialize(record), False
        model(**self.convert_references(row))
        return row, True

    @db_session(immediate=True)
    def put(self, table, row):
        self.save(table, row)
        return row

    @db_session
    def get(self, table, identifier):
        record = self.tables[table].get(id=identifier)
        if record is None:
            raise KeyError(identifier)
        return self.serialize(record)

    @db_session
    def find(self, table, **filters):
        try:
            values = self.convert_references(filters)
        except ObjectNotFound:
            return []
        query = self.tables[table].select().filter(**values)
        return [self.serialize(row) for row in query.order_by(lambda r: r.id)]

    @db_session(immediate=True)
    def finish(self, instruction, reply):
        self.save("reply", reply)
        self.save("instruction", dict(instruction, stage=reply["stage"]))
