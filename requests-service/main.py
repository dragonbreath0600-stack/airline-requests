import logging
import os
import time
from typing import Optional

import httpx
import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("requests")
DB = os.environ["DB_CONNECTION"]
FLIGHTS = os.environ["FLIGHTS_URL"]
NOTIFICATIONS = os.environ["NOTIFICATIONS_URL"]
app = FastAPI()

COLS = (
    'id, passenger_name AS "passengerName", email, flight_id AS "flightId", '
    'type, seats, status, created_at AS "createdAt"'
)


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
            "CREATE TABLE IF NOT EXISTS requests(id SERIAL PRIMARY KEY, passenger_name TEXT NOT NULL, "
            "email TEXT NOT NULL, flight_id INT NOT NULL, type TEXT NOT NULL, seats INT NOT NULL, "
            "status TEXT NOT NULL DEFAULT 'NEW', created_at TIMESTAMPTZ NOT NULL DEFAULT now())",
            fetch=False,
        )
        break
    except Exception as e:
        log.warning("DB not ready: %s", e)
        time.sleep(2)


def notify(email, message):
    try:
        httpx.post(f"{NOTIFICATIONS}/notifications", json={"email": email, "message": message}, timeout=5)
    except httpx.HTTPError as e:
        log.warning("Notification failed: %s", e)


class CreateRequest(BaseModel):
    passengerName: str
    email: str
    flightId: int
    type: str
    seats: int


class ChangeStatus(BaseModel):
    status: str


@app.post("/requests", status_code=201)
def create_request(q: CreateRequest):
    if q.type not in ("booking", "baggage", "assistance"):
        raise HTTPException(400, "type must be booking | baggage | assistance")
    if q.seats <= 0:
        raise HTTPException(400, "seats must be > 0")
    try:
        r = httpx.get(f"{FLIGHTS}/flights/{q.flightId}", timeout=5)
    except httpx.HTTPError:
        raise HTTPException(502, "flights-service unavailable")
    if r.status_code != 200:
        raise HTTPException(400, "flight not found")
    row = query(
        f"INSERT INTO requests(passenger_name, email, flight_id, type, seats) "
        f"VALUES(%s, %s, %s, %s, %s) RETURNING {COLS}",
        (q.passengerName, q.email, q.flightId, q.type, q.seats),
        one=True,
    )
    log.info("Request accepted: id=%s type=%s flight=%s", row["id"], q.type, q.flightId)
    notify(q.email, f"Заявка #{row['id']} принята и ожидает рассмотрения")
    return row


@app.get("/requests")
def list_requests(status: Optional[str] = None):
    if status:
        return query(f"SELECT {COLS} FROM requests WHERE status=%s ORDER BY id", (status.upper(),))
    return query(f"SELECT {COLS} FROM requests ORDER BY id")


@app.get("/requests/{request_id}")
def get_request(request_id: int):
    row = query(f"SELECT {COLS} FROM requests WHERE id=%s", (request_id,), one=True)
    if not row:
        raise HTTPException(404, "request not found")
    return row


@app.patch("/requests/{request_id}/status")
def change_status(request_id: int, body: ChangeStatus):
    new_status = body.status.upper()
    if new_status not in ("APPROVED", "REJECTED"):
        raise HTTPException(400, "status must be APPROVED | REJECTED")
    row = query(
        "SELECT email, flight_id, type, seats, status FROM requests WHERE id=%s", (request_id,), one=True
    )
    if not row:
        raise HTTPException(404, "request not found")
    if row["status"] != "NEW":
        raise HTTPException(409, "request is already processed")
    if new_status == "APPROVED" and row["type"] == "booking":
        try:
            r = httpx.post(
                f"{FLIGHTS}/flights/{row['flight_id']}/reserve", json={"seats": row["seats"]}, timeout=5
            )
        except httpx.HTTPError:
            raise HTTPException(502, "flights-service unavailable")
        if r.status_code != 200:
            raise HTTPException(409, "not enough seats on the flight")
    query("UPDATE requests SET status=%s WHERE id=%s", (new_status, request_id), fetch=False)
    log.info("Request %s -> %s", request_id, new_status)
    notify(row["email"], f"Заявка #{request_id}: {new_status}")
    return {"id": request_id, "status": new_status}
