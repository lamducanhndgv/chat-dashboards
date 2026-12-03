from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from backend import store

router = APIRouter(prefix="/api")


class CreateDashboard(BaseModel):
    title: str | None = None


class RenameDashboard(BaseModel):
    title: str


def _db(request: Request):
    return request.app.state.settings.app_db


def _require(request: Request, id: str) -> dict:
    dashboard = store.get_dashboard(_db(request), id)
    if dashboard is None:
        raise HTTPException(404, "dashboard not found")
    return dashboard


@router.get("/dashboards")
def list_dashboards(request: Request):
    return store.list_dashboards(_db(request))


@router.post("/dashboards", status_code=201)
def create_dashboard(request: Request, body: CreateDashboard | None = None):
    if body and body.title:
        return store.create_dashboard(_db(request), body.title)
    return store.create_dashboard(_db(request))


@router.get("/dashboards/{id}")
def get_dashboard(request: Request, id: str):
    return _require(request, id)


@router.patch("/dashboards/{id}")
def rename_dashboard(request: Request, id: str, body: RenameDashboard):
    _require(request, id)
    return store.rename_dashboard(_db(request), id, body.title)


@router.delete("/dashboards/{id}", status_code=204)
def delete_dashboard(request: Request, id: str):
    if not store.delete_dashboard(_db(request), id):
        raise HTTPException(404, "dashboard not found")
    return Response(status_code=204)


@router.get("/dashboards/{id}/widgets")
def list_widgets(request: Request, id: str):
    _require(request, id)
    return store.list_widgets(_db(request), id)
