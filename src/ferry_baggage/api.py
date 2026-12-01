from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, JsonValue

from .comparison import compare
from .documents import DocumentError, read_scenario
from .receipt import verify
from .rebooking.documents import REBOOKING_SCENARIOS, read_rebooking_scenario
from .rebooking.gate import service as gate_service
from .rebooking.receipt import verify as verify_rebooking
from .rebooking.workflow import STAGES as REBOOK_STAGES
from .rebooking.workflow import RebookingError, probe as rebook_probe
from .rebooking.workflow import run as run_rebooking
from .workflow import STAGES, WorkflowError, probe, run

app = FastAPI(title="轮渡超规行李问答证据表", version="1.0.0")


class Amendment(BaseModel):
    original: dict[str, JsonValue]
    amendment: dict[str, JsonValue]


@app.exception_handler(WorkflowError)
async def report_error(_, error):
    return JSONResponse(
        status_code=404 if error.code == "UNKNOWN_STAGE" else 422,
        content={"detail": error.payload},
    )


@app.exception_handler(RebookingError)
async def report_rebooking_error(_, error):
    return JSONResponse(
        status_code=404 if error.code == "UNKNOWN_STAGE" else 422,
        content={"detail": error.payload},
    )


@app.get("/healthz")
def health():
    return {"status": "ready", "version": app.version}


@app.get("/api/scenarios/{name}")
def scenario(name: Literal["regular", "exception"]):
    return {"case": name, "values": read_scenario(name)}


@app.exception_handler(DocumentError)
async def unavailable_sample(_, error):
    return JSONResponse({"detail": str(error)}, status_code=503)


@app.get("/api/demo/{name}")
def demo(name: Literal["regular", "exception"]):
    return run(read_scenario(name), summary=True)


app.post("/api/run")(run)


@app.post("/api/compare")
def compare_documents(document: Amendment):
    return compare(document.original, document.amendment)


@app.post("/api/verify")
def check_receipt(document: dict[str, dict[str, JsonValue]]):
    try:
        return verify(document.get("receipt", {}), document.get("source"))
    except (KeyError, ValueError, TypeError) as error:
        raise HTTPException(422, "决策单格式错误") from error


def read_stage(name):
    def inspect(document: dict[str, dict[str, JsonValue] | None]):
        return probe(name, document.get("values"))

    return inspect


for stage, service in STAGES.items():
    app.add_api_route(
        f"/api/{stage}/schema", service.schema, methods=["GET"], tags=[stage]
    )
    app.add_api_route(
        f"/api/{stage}/inspect", read_stage(stage), methods=["POST"], tags=[stage]
    )


@app.get("/api/rebooking/scenarios/{name}", tags=["rebooking"])
def rebooking_scenario(name: Literal["suspended", "gate_state"]):
    return {"case": name, "values": read_rebooking_scenario(name)}


@app.post("/api/rebooking/run", tags=["rebooking"])
def rebooking_run(values: dict[str, JsonValue], stop_at: str | None = None):
    return run_rebooking(values, stop_at=stop_at)


@app.post("/api/rebooking/gate", tags=["rebooking"])
def rebooking_gate(document: dict[str, JsonValue]):
    try:
        return gate_service.execute(document)
    except ValueError as error:
        raise HTTPException(
            422,
            getattr(error, "fields", [{"field": "business_data", "kind": "invalid_value"}]),
        ) from error


@app.post("/api/rebooking/verify", tags=["rebooking"])
def rebooking_verify(document: dict[str, dict[str, JsonValue]]):
    try:
        return verify_rebooking(
            document.get("receipt", {}), document.get("source")
        )
    except (KeyError, ValueError, TypeError) as error:
        raise HTTPException(422, "改乘回单格式错误") from error


def read_rebooking_stage(name):
    def inspect(document: dict[str, dict[str, JsonValue] | None]):
        values = document.get("values")
        return rebook_probe(name, None if not values else values)

    return inspect


for stage, service in REBOOK_STAGES.items():
    app.add_api_route(
        f"/api/rebooking/{stage}/schema",
        service.schema,
        methods=["GET"],
        tags=["rebooking"],
    )
    app.add_api_route(
        f"/api/rebooking/{stage}/inspect",
        read_rebooking_stage(stage),
        methods=["POST"],
        tags=["rebooking"],
    )

from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

web = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=web), name="static")


@app.get("/", include_in_schema=False)
def workbench():
    return FileResponse(web / "index.html")
