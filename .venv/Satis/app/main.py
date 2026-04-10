from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.database import init_db
from app.routers import auth, themes, attribution, users

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Démarrage : créer les tables
    await init_db()
    yield
    # Fermeture : rien de spécial ici

app = FastAPI(title="Attribution Thèmes Exposés", lifespan=lifespan)

# Routers
app.include_router(auth.router, prefix="/satis/auth", tags=["Auth"])
app.include_router(themes.router, prefix="/satis/themes", tags=["Themes"])
app.include_router(attribution.router, prefix="/satis/attribution", tags=["Attribution"])
app.include_router(users.router, prefix="/satis/users", tags=["Users"])

@app.get("/")
async def root():
    return {"message": "API Attribution Thèmes - OK"}