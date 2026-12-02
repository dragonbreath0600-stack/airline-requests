import logging
import os
import time
from datetime import datetime

import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("flights")
DB = os.environ["DB_CONNECTION"]
app = FastAPI()

COLS = 'id, number, origin, destination, departure, seats_available AS "seatsAvailable"'


def query(sql, params=(), one=False, fetch=True):
    c = psycopg2.connect(DB)
    try:
        with c, c.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            if not fetch:
                return None
            return cur.fetchone() if one else cur.fetchall()
    finally:
        c.close()


for _ in range(30):
    try:
        query(
            "CREATE TABLE IF NOT EXISTS flights(id SERIAL PRIMARY KEY, number TEXT NOT NULL, "
            "origin TEXT NOT NULL, destination TEXT NOT NULL, departure TIMESTAMPTZ NOT NULL, "
            "seats_available INT NOT NULL)",
            fetch=False,
        )
        break
    except Exception as e:
        log.warning("DB not ready: %s", e)
        time.sleep(2)


class CreateFlight(BaseModel):
    number: str
    origin: str
    destination: str
    departure: datetime
    seats: int


class Reserve(BaseModel):
    seats: int


@app.post("/flights", status_code=201)
def create_flight(f: CreateFlight):
    if f.seats <= 0:
        raise HTTPException(400, "seats must be > 0")
    row = query(
        f"INSERT INTO flights(number, origin, destination, departure, seats_available) "
        f"VALUES(%s, %s, %s, %s, %s) RETURNING {COLS}",
        (f.number, f.origin, f.destination, f.departure, f.seats),
        one=True,
    )
    log.info("Flight created: id=%s number=%s", row["id"], f.number)
    return row


@app.get("/flights")
def list_flights():
    return query(f"SELECT {COLS} FROM flights ORDER BY id")


@app.get("/flights/{flight_id}")
def get_flight(flight_id: int):
    row = query(f"SELECT {COLS} FROM flights WHERE id=%s", (flight_id,), one=True)
    if not row:
        raise HTTPException(404, "flight not found")
    return row


@app.post("/flights/{flight_id}/reserve")
def reserve(flight_id: int, r: Reserve):
    row = query(
        'UPDATE flights SET seats_available = seats_available - %s '
        'WHERE id=%s AND seats_available >= %s RETURNING seats_available AS "seatsAvailable"',
        (r.seats, flight_id, r.seats),
        one=True,
    )
    if not row:
        raise HTTPException(409, "not enough seats or flight not found")
    log.info("Reserved %s seats on flight %s, left %s", r.seats, flight_id, row["seatsAvailable"])
    return {"flightId": flight_id, **row}
