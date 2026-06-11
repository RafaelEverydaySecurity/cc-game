from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from data.seed import seed
from routers.game import router as game_router
from routers.game_loop import router as game_loop_router
from routers.transactions import router as transactions_router, clearing_router, debug_router
from routers.disputes import router as disputes_router
from routers.fraud_agents import router as fraud_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed()
    yield


app = FastAPI(title="cc-game", version="1.0.0", lifespan=lifespan)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict):
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    codes = {
        400: "BAD_REQUEST",
        404: "NOT_FOUND",
        422: "VALIDATION_ERROR",
        503: "SERVICE_UNAVAILABLE",
    }
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "code": codes.get(exc.status_code, f"HTTP_{exc.status_code}"),
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    if errors:
        msg = errors[0]["msg"]
        msg = msg[len("Value error, "):] if msg.startswith("Value error, ") else msg
    else:
        msg = "Validation error"
    return JSONResponse(
        status_code=422,
        content={"error": msg, "code": "VALIDATION_ERROR"},
    )


app.include_router(game_router)
app.include_router(game_loop_router)
app.include_router(transactions_router)
app.include_router(clearing_router)
app.include_router(disputes_router)
app.include_router(fraud_router)
app.include_router(debug_router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "cc-game", "version": "1.0.0"}
