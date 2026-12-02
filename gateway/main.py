import logging
import os

import httpx
from fastapi import FastAPI, Request, Response

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("gateway")
app = FastAPI()

ROUTES = {
    "flights": os.environ["FLIGHTS_URL"],
    "requests": os.environ["REQUESTS_URL"],
    "notifications": os.environ["NOTIFICATIONS_URL"],
}


@app.api_route("/{path:path}", methods=["GET", "POST", "PATCH", "PUT", "DELETE"])
@app.get("/")
def root():
    return {"project": "airline-requests", "version": "1.0"}
async def proxy(path: str, request: Request):
    base = ROUTES.get(path.split("/")[0])
    if not base:
        return Response(status_code=404)
    url = f"{base}/{path}"
    log.info("%s /%s -> %s", request.method, path, url)
    try:
        async with httpx.AsyncClient() as client:
            r = await client.request(
                request.method,
                url,
                params=request.query_params,
                content=await request.body(),
                headers={"content-type": request.headers.get("content-type", "application/json")},
                timeout=10,
            )
    except httpx.HTTPError as e:
        log.error("Upstream error: %s", e)
        return Response(status_code=502)
    return Response(content=r.content, status_code=r.status_code, media_type=r.headers.get("content-type"))
