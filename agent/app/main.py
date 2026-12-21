import os

import docker
from docker.errors import DockerException
from fastapi import FastAPI
from fastapi.responses import JSONResponse

DOCKER_HOST = os.getenv("DOCKER_HOST", "tcp://socket-proxy:2375")

app = FastAPI(
    title="CODEFAS Manager Agent",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


def docker_proxy_reachable() -> bool:
    client = docker.DockerClient(base_url=DOCKER_HOST, version="auto", timeout=3)
    try:
        return bool(client.ping())
    except DockerException:
        return False
    finally:
        client.close()


@app.get("/health/live")
def live() -> dict[str, str]:
    return {"status": "live"}


@app.get("/health/ready")
def ready():
    if not docker_proxy_reachable():
        return JSONResponse(
            status_code=503,
            content={"status": "unready", "dependency": "docker_socket_proxy"},
        )
    return {"status": "ready", "docker_proxy": "reachable"}
