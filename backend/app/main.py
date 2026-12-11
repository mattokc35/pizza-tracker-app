from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.observability import add_request_id_middleware, init_observability
from app.routers import (
    concierge,
    me,
    moderation,
    photos,
    pizzerias,
    ratings,
    recommendations,
    slices,
    users,
)

init_observability()

app = FastAPI(title="Pizza Tracker API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: restrict to the real frontend origin in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

add_request_id_middleware(app)

app.include_router(me.router)
app.include_router(users.router)
app.include_router(pizzerias.router)
app.include_router(slices.router)
app.include_router(ratings.router)
app.include_router(ratings.rating_router)
app.include_router(moderation.router)
app.include_router(photos.router)
app.include_router(photos.photo_router)
app.include_router(photos.moderation_router)
app.include_router(photos.dev_storage_router)
app.include_router(recommendations.router)
app.include_router(concierge.router)


@app.get("/health", tags=["health"])
def health_check():
    return {"status": "ok"}
