"""The web layer: every endpoint, plus how errors are turned into replies."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Query, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app import services
from app.database import Base, engine, get_db
from app.errors import InvalidInputError, NotFoundError
from app.schemas import (
    EdgeRequest,
    EdgeResponse,
    HistoryResponse,
    NodeRequest,
    NodeResponse,
    RouteRequest,
    RouteResponse,
)


@asynccontextmanager
async def lifespan(app):
    # Create the tables when the server starts.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Network Route Optimization API", lifespan=lifespan)


# ---------------------------------------------------------------- errors
# Every error reply has the same shape: {"error": "message"}


@app.exception_handler(InvalidInputError)
def handle_invalid_input(request, error):
    return JSONResponse(status_code=400, content={"error": str(error)})


@app.exception_handler(NotFoundError)
def handle_not_found(request, error):
    return JSONResponse(status_code=404, content={"error": str(error)})


@app.exception_handler(RequestValidationError)
def handle_bad_request_body(request, error):
    # FastAPI replies 422 by default; the specification asks for 400.
    first = error.errors()[0]
    field = first["loc"][-1]
    return JSONResponse(status_code=400, content={"error": f"{field}: {first['msg']}"})


@app.exception_handler(HTTPException)
def handle_http_error(request, error):
    # For example an unknown URL.
    return JSONResponse(status_code=error.status_code, content={"error": str(error.detail)})


# ---------------------------------------------------------------- nodes


@app.post("/nodes", response_model=NodeResponse, status_code=201)
def add_node(body: NodeRequest, db: Session = Depends(get_db)):
    return services.create_node(db, body.name)


@app.get("/nodes", response_model=list[NodeResponse])
def list_nodes(db: Session = Depends(get_db)):
    return services.list_nodes(db)


@app.delete("/nodes/{node_id}", status_code=204)
def delete_node(node_id: int, db: Session = Depends(get_db)):
    services.delete_node(db, node_id)
    return Response(status_code=204)


# ---------------------------------------------------------------- edges


def to_edge_response(edge):
    # The database stores node ids; the API replies with node names.
    return EdgeResponse(
        id=edge.id,
        source=edge.source.name,
        destination=edge.destination.name,
        latency=edge.latency,
    )


@app.post("/edges", response_model=EdgeResponse, status_code=201)
def add_edge(body: EdgeRequest, db: Session = Depends(get_db)):
    edge = services.create_edge(db, body.source, body.destination, body.latency)
    return to_edge_response(edge)


@app.get("/edges", response_model=list[EdgeResponse])
def list_edges(db: Session = Depends(get_db)):
    return [to_edge_response(edge) for edge in services.list_edges(db)]


@app.delete("/edges/{edge_id}", status_code=204)
def delete_edge(edge_id: int, db: Session = Depends(get_db)):
    services.delete_edge(db, edge_id)
    return Response(status_code=204)


# ---------------------------------------------------------------- routes


@app.post("/routes/shortest", response_model=RouteResponse)
def get_shortest_route(body: RouteRequest, db: Session = Depends(get_db)):
    total_latency, path = services.find_shortest_route(db, body.source, body.destination)
    return RouteResponse(total_latency=total_latency, path=path)


@app.get("/routes/history", response_model=list[HistoryResponse])
def get_route_history(
    source: str | None = None,
    destination: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
    date_from: str | None = None,
    date_to: str | None = None,
    db: Session = Depends(get_db),
):
    records = services.list_history(db, source, destination, limit, date_from, date_to)
    return [
        HistoryResponse(
            id=record.id,
            source=record.source,
            destination=record.destination,
            total_latency=record.total_latency,
            path=record.path,
            created_at=record.created_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
        for record in records
    ]


@app.get("/health")
def health():
    return {"status": "ok"}
