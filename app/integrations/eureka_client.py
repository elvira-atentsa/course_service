import asyncio
import logging
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)


def _build_payload() -> dict:
    app_name = settings.eureka_app_name.upper()
    host = settings.eureka_instance_host
    port = settings.eureka_instance_port
    instance_id = f"{host}:{settings.eureka_app_name.lower()}:{port}"
    scheme = "https" if settings.eureka_secure_port else "http"
    base_url = f"{scheme}://{host}" if port in (80, 443) else f"{scheme}://{host}:{port}"

    return {
        "instance": {
            "instanceId": instance_id,
            "hostName": host,
            "app": app_name,
            "ipAddr": "127.0.0.1",
            "status": "UP",
            "overriddenStatus": "UNKNOWN",
            "port": {"$": 80, "@enabled": str(not settings.eureka_secure_port).lower()},
            "securePort": {"$": port, "@enabled": str(settings.eureka_secure_port).lower()},
            "countryId": 1,
            "dataCenterInfo": {
                "@class": "com.netflix.appinfo.InstanceInfo$DefaultDataCenterInfo",
                "name": "MyOwn",
            },
            "homePageUrl": f"{base_url}/",
            "statusPageUrl": f"{base_url}/health",
            "healthCheckUrl": f"{base_url}/health",
            "vipAddress": settings.eureka_app_name.lower(),
            "secureVipAddress": settings.eureka_app_name.lower(),
            "isCoordinatingDiscoveryServer": "false",
            "metadata": {"management.port": str(port)},
        }
    }


async def start_eureka_client() -> tuple[asyncio.Event, asyncio.Task]:
    stop_event = asyncio.Event()
    app_name = settings.eureka_app_name.upper()
    host = settings.eureka_instance_host
    port = settings.eureka_instance_port
    instance_id = f"{host}:{settings.eureka_app_name.lower()}:{port}"
    eureka_base = settings.eureka_server_url.rstrip("/")

    async def _loop():
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Enregistrement initial
            try:
                resp = await client.post(
                    f"{eureka_base}/apps/{app_name}",
                    json=_build_payload(),
                    headers=headers,
                )
                logger.info("Eureka register status: %s", resp.status_code)
            except Exception as exc:
                logger.warning("Eureka register failed: %s", exc)

            # Heartbeat toutes les 25s
            while not stop_event.is_set():
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=25.0)
                    break
                except asyncio.TimeoutError:
                    pass

                try:
                    resp = await client.put(
                        f"{eureka_base}/apps/{app_name}/{instance_id}",
                        headers=headers,
                    )
                    if resp.status_code == 404:
                        await client.post(
                            f"{eureka_base}/apps/{app_name}",
                            json=_build_payload(),
                            headers=headers,
                        )
                except Exception as exc:
                    logger.warning("Eureka heartbeat failed: %s", exc)

            # Désenregistrement à l'arrêt
            try:
                await client.delete(f"{eureka_base}/apps/{app_name}/{instance_id}")
            except Exception:
                pass

    task = asyncio.create_task(_loop())
    return stop_event, task
