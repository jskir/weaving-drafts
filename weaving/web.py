"""HTTP layer over DraftSession. Draft rules live in draft.py, not here."""

from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles

from weaving.draft import DraftError
from weaving.session import DraftSession

STATIC = Path(__file__).parent / "static"


def create_app(session=None):
    session = session or DraftSession()
    app = FastAPI(title="Weaving drafts")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.get("/api/draft")
    def get_draft():
        return session.state()

    @app.post("/api/operations/{name}")
    def run_operation(name: str, params: dict = Body(default={})):
        try:
            session.apply(name, params)
        except DraftError as error:
            raise HTTPException(status_code=400, detail=str(error)) from None
        return session.state()

    @app.get("/api/wif", response_class=PlainTextResponse)
    def save_wif():
        return session.save_wif()

    @app.post("/api/wif")
    def open_wif(text: str = Body(embed=True)):
        try:
            notes = session.open_wif(text)
        except DraftError as error:
            raise HTTPException(status_code=400, detail=str(error)) from None
        return {**session.state(), "notes": notes}

    @app.post("/api/plan")
    def make_plan(params: dict = Body(default={})):
        try:
            return session.plan(params)
        except DraftError as error:
            raise HTTPException(status_code=400, detail=str(error)) from None

    @app.post("/api/undo")
    def undo():
        session.undo()
        return session.state()

    @app.post("/api/redo")
    def redo():
        session.redo()
        return session.state()

    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
    return app
