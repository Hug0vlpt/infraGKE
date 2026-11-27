from fastapi import FastAPI
import os

app = FastAPI()

APP_ENV = os.getenv("APP_ENV", "dev")
DEFAULT_NAME = os.getenv("DEFAULT_NAME", ":)")
API_KEY = os.getenv("API_KEY")

@app.get("/config")
async def config():
    return {
        "env": APP_ENV,
        "default_name": DEFAULT_NAME,
        "api_key_set": API_KEY is not None,
    }

@app.get("/")
async def hello():
    return {"message": "Hello World"}

@app.get("/{name}")
async def hello_name(name: str | None = DEFAULT_NAME):
    return {"message": f"Hello {name}"}

@app.get("/fr/")
async def hello_fr():
    return {"message": "Bonjour le monde"}

@app.get("/fr/{name}")
async def hello_name_fr(name: str | None = DEFAULT_NAME):
    return {"message": f"Bonjour {name}"}

@app.get("/es/")
async def hello_es():
    return {"message": "Hola mundo"}

@app.get("/es/{name}")
async def hello_name_es(name: str | None = DEFAULT_NAME):
    return {"message": f"Hola {name}"}

