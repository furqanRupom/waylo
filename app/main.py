from fastapi import FastAPI

app = FastAPI()


@app.get("/")
async def root():
    return {"status_code": 200, "message": "Waylo is running successfully"}
