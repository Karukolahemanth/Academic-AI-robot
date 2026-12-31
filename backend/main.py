import os
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from fastapi.middleware.cors import CORSMiddleware
from database import engine
from models import models
import operations

# Import all routers
from routers import auth, hod, hod_students, visit_logs, todo, proctor, bot

# Create all tables (equivalent to sequelize.sync)
models.Base.metadata.create_all(bind=engine)

production = os.getenv("APP_ENV") == "production"
app = FastAPI(
    title="AcademicFlow-AI API",
    description="FastAPI backend for the AI-Powered Academic Dashboard",
    version="2.0.0",
    openapi_url=None if production else "/openapi.json",
)

# Production staff requests use the same HTTPS origin as the dashboard.
if not production:
    origins = os.getenv("CLIENT_ORIGIN", "http://localhost:3000").split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in origins if o.strip() and o.strip() != "*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Pydantic errors may include the entire submitted body, including secrets.
    return JSONResponse(status_code=422, content={"detail": "Check the required fields and formats."})


@app.exception_handler(IntegrityError)
async def record_conflict(request: Request, exc: IntegrityError):
    return JSONResponse(status_code=409, content={"detail": "The record could not be saved."})


app.middleware("http")(operations.monitor_request)


# Register routers
app.include_router(operations.router)
app.include_router(auth.router)
app.include_router(hod.router)
app.include_router(hod_students.router)
app.include_router(visit_logs.router)
app.include_router(todo.router)
app.include_router(proctor.router)
app.include_router(bot.router)

@app.get("/")
def root():
    return {"message": "Welcome to the Academic Dashboard API!"}
