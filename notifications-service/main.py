import logging
from datetime import datetime, timezone

from fastapi import FastAPI
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("notifications")
app = FastAPI()
sent = []


class Notification(BaseModel):
    email: str
    message: str


@app.post("/notifications", status_code=202)
def send(n: Notification):
    log.info("NOTIFICATION to %s: %s", n.email, n.message)
    sent.append({"email": n.email, "message": n.message, "sentAt": datetime.now(timezone.utc)})
    return {"status": "sent"}


@app.get("/notifications")
def list_sent():
    return sent
