"""
from server import Server
from db import DB

db = DB()

db.insert("image.jpg","/path","23","jpg","23-11-2026 15:08")

print(db.select())

server = Server("0.0.0.0", 5001, 4096)
server.run()
"""

from fastapi import FastAPI

app = FastAPI()


@app.get("/")
async def root():
    return {"message": "Hello World"}
