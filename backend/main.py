from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path


from .routes import router
from .database import seed_default_users
app = FastAPI()

FRONTEND_PUBLIC_DIR = Path(__file__).resolve().parents[1] / "frontend" / "public"

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.mount("/ui", StaticFiles(directory=str(FRONTEND_PUBLIC_DIR), html=True), name="ui")


@app.on_event("startup")
def startup_event():
    seed_default_users()

@app.get("/")
def read_root():
    return {"message": "WMS API running"}
