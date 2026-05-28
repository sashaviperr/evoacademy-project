import json
import os
import re
import time

from functools import lru_cache
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, validator

app = FastAPI()

DB_FILE = "applications.json"

cache_data = None
cache_time = 0
CACHE_TTL = 30


class Application(BaseModel):
    fullName: str
    phone: str
    email: str = ""
    education: str
    type: str
    course: str

    @validator("phone")
    def validate_phone(cls, value):

        if not re.match(
            r"^\+7 \(\d{3}\) \d{3}-\d{2}-\d{2}$",
            value
        ):
            raise ValueError(
                "Некорректный формат телефона"
            )

        return value


def read_db():

    if not os.path.exists(DB_FILE):
        return []

    try:
        with open(
            DB_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            return json.load(file)

    except:
        return []


def write_db(data):

    global cache_data
    global cache_time

    with open(
        DB_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=4
        )

    cache_data = None
    cache_time = 0

    get_statistics.cache_clear()


@lru_cache(maxsize=1)
def get_statistics():

    data = read_db()

    return {
        "totalUsers": len(data),

        "practiceCount": len(
            [
                x for x in data
                if x["type"] == "практика"
            ]
        )
    }


@app.get(
    "/",
    response_class=HTMLResponse
)
async def index():

    with open(
        "index.html",
        encoding="utf-8"
    ) as file:

        return HTMLResponse(
            file.read()
        )


@app.post("/api")
async def create_application(
    app_data: Application
):

    data = read_db()

    if any(
        x["phone"] == app_data.phone
        for x in data
    ):

        raise HTTPException(
            400,
            "Пользователь уже существует"
        )

    user = app_data.dict()

    user["id"] = int(
        time.time() * 1000
    )

    user["created_at"] = time.strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    data.append(user)

    write_db(data)

    return {
        "status": "success",
        "id": user["id"]
    }


@app.get("/applications")
async def get_applications():

    global cache_data
    global cache_time

    current_time = time.time()

    if (
        cache_data is not None
        and
        current_time - cache_time < CACHE_TTL
    ):

        return {
            "source": "cache",
            "data": cache_data
        }

    data = read_db()

    cache_data = data
    cache_time = current_time

    return {
        "source": "database",
        "data": data
    }


@app.put("/api/{app_id}")
async def update_application(
    app_id: int,
    app_data: Application
):

    data = read_db()

    for user in data:

        if user["id"] == app_id:

            user.update(
                app_data.dict()
            )

            write_db(data)

            return {
                "status": "updated",
                "id": app_id
            }

    raise HTTPException(
        404,
        "Пользователь не найден"
    )


@app.delete("/api/{app_id}")
async def delete_application(
    app_id: int
):

    data = read_db()

    new_data = [

        user

        for user in data

        if user["id"] != app_id

    ]

    if len(data) == len(new_data):

        raise HTTPException(
            404,
            "Пользователь не найден"
        )

    write_db(new_data)

    return {
        "status": "deleted",
        "id": app_id
    }


@app.get("/statistics")
async def statistics():

    return get_statistics()