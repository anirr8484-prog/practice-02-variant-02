from time import time

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from src.processing import MAX_ARGUMENT, execute, run_converter
from src.storage import MemoryStore, report

HEADERS = {"accept": "application/json", "accept-language": "en"}
BODY_METHODS = {"POST", "PUT", "PATCH"}


def check_headers(request):
    headers = request.headers
    if request.method in BODY_METHODS:
        content_type = headers.get("content-type", "").split(";")[0].strip()
        if content_type.lower() != "application/json":
            return 415, "Content-Type must be application/json"
    for name, value in HEADERS.items():
        if headers.get(name, "").strip().lower() != value:
            return 406, f"{name} must be {value}"
    return None


def get(store, table, identifier):
    try:
        return store.get(table, identifier)
    except KeyError:
        raise HTTPException(404, f"{table} {identifier} not found") from None


def existing(store, table, identifier):
    return store.find(table, id=identifier)


def create_app(store=None, converter=run_converter):
    app = FastAPI()
    store = store if store is not None else MemoryStore()
    app.state.store = store

    @app.middleware("http")
    async def enforce_headers(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            failure = check_headers(request)
            if failure:
                status, detail = failure
                return JSONResponse({"detail": detail}, status_code=status)
        return await call_next(request)

    bind_entity_routes(app, store)
    bind_instruction_routes(app, store, converter)
    bind_result_routes(app, store)
    return app


def bind_entity_routes(app, store):
    @app.put("/api/store-entity/{id}")
    def store_entity(id: int, ip: str, locale: str, platform: str):
        old = existing(store, "entity", id)
        if old:
            return old[0]
        row, _ = store.insert("entity", dict(
            id=id, ip=ip, locale=locale, platform=platform, created=int(time()),
        ))
        return row

    @app.get("/api/show-entity")
    def show_entity(locale: str | None = None):
        return store.find("entity", **optional_filter("locale", locale))

    @app.get("/api/retrieve-entity")
    def retrieve_entity(id: int):
        return get(store, "entity", id)


def bind_instruction_routes(app, store, converter):
    @app.put("/api/store-instruction/{id}")
    def store_instruction(
        id: int, entity: int, argument: str | None = None,
        body: str | None = Body(default=None),
        description: str = "", tags: str = "",
    ):
        old = existing(store, "instruction", id)
        if old:
            return old[0]
        get(store, "entity", entity)
        payload = argument if argument is not None else body
        if not payload or len(payload) > MAX_ARGUMENT:
            raise HTTPException(422, "Provide AVI data in base64")
        row = dict(
            id=id, entity=entity, argument=payload, tags=tags,
            description=description, created=int(time()), launched=0,
            stage="idle",
        )
        saved, created = store.insert("instruction", row)
        if not created:
            return saved
        execute(store, row, converter)
        return store.get("instruction", id)

    @app.get("/api/show-instruction/{entity}")
    def show_instruction(entity: int, stage: str | None = None):
        return store.find(
            "instruction", entity=entity, **optional_filter("stage", stage),
        )

    @app.get("/api/retrieve-instruction")
    def retrieve_instruction(id: int):
        return get(store, "instruction", id)


def bind_result_routes(app, store):
    @app.get("/api/show-reply/{instruction}")
    def show_reply(instruction: int, stage: str | None = None):
        return store.find(
            "reply", instruction=instruction, **optional_filter("stage", stage),
        )

    @app.get("/api/retrieve-reply")
    def retrieve_reply(id: int):
        return get(store, "reply", id)

    @app.get("/api/show-report")
    def show_report():
        return report(store.find("entity"), store.find("instruction"))


def optional_filter(key, value):
    return {} if value is None else {key: value}
