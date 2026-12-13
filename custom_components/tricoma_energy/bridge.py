"""Transport client. Only the local session ever receives the HA token."""
import asyncio
import base64
import json
import random
import re
import time
from urllib.parse import urlsplit

import aiohttp

GATEWAY = "wss://gateway.tricoma.ai/connector/v1/connect"
MAX_BYTES = 64 * 1024 * 1024
ACTIONS = {
    "switch.turn_on": None, "switch.turn_off": None,
    "climate.set_temperature": "temperature",
    "climate.set_hvac_mode": "hvac_mode",
    "climate.set_swing_mode": "swing_mode",
}


def origin(url, local=False):
    parsed = urlsplit(url)
    if (parsed.scheme not in (("https", "http") if local else ("https",))
            or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.path not in ("", "/")
            or parsed.fragment or parsed.query or "\\" in url or any(c.isspace() for c in url)):
        raise ValueError("invalid origin")
    if parsed.port == 0:
        raise ValueError("invalid port")
    return url.rstrip("/")


def validate(message, controls):
    op, path = message["operation"], message["path"]
    raw = base64.b64decode(message.get("body_b64", ""), validate=True)
    if op in ("ha.status", "ha.states", "ha.state"):
        if raw or not ({"ha.status": path == "", "ha.states": path == "states",
                       "ha.state": re.fullmatch(r"states/(?:switch|climate)\.[a-z0-9_]{1,200}", path)}[op]):
            raise ValueError("path")
        return "GET", path, None
    key = op.removeprefix("ha.")
    if (not controls or not op.startswith("ha.") or key not in ACTIONS or len(raw)>6144
            or path != "services/" + key.replace(".", "/")):
        raise ValueError("denied")
    data = json.loads(raw)
    field = ACTIONS[key]
    if not isinstance(data, dict) or set(data) != ({"entity_id",field} if field else {"entity_id"}):
        raise ValueError("fields")
    if not re.fullmatch(key.split(".")[0] + r"\.[a-z0-9_]{1,200}",data["entity_id"]):
        raise ValueError("entity")
    if field and type(data[field]) not in (float,int,str):
        raise ValueError("type")
    return "POST", path, raw


async def call_local(session, config, method, path, body):
    target = origin(config["local"], True) + "/api/" + path
    headers = {"Authorization": "Bearer " + config["token"],"Content-Type":"application/json"}
    async with session.request(method, target, headers=headers, data=body, allow_redirects=False,
                               timeout=aiohttp.ClientTimeout(total=13)) as response:
        chunks = bytearray()
        async for part in response.content.iter_chunked(32768):
            if len(chunks) + len(part) > MAX_BYTES:
                raise ValueError("size")
            chunks.extend(part)
        return response.status, response.headers.get("Content-Type","application/json"), bytes(chunks)


async def serve(socket, session, config):
    jobs, windows, seen = {}, {}, {}
    ready = False

    async def send(kind, **fields):
        await socket.send_json({"v":1,"type":kind,**fields})

    async def worker(msg, rid, grants):
        try:
            async with asyncio.timeout(16):
                args = validate(msg, config.get("controls",False))
                await send("accepted", id=rid)
                status, mime, raw = await call_local(session, config, *args)
                await send("response_start", id=rid, status=status, length=len(raw),
                           headers={"content-type":mime})
                credit = msg["window"]
                seq = 0
                offset = 0
                while offset < len(raw):
                    if credit == 0:
                        credit = await grants.get()
                    chunk = raw[offset:offset+min(32768,credit)]
                    offset += len(chunk)
                    credit -= len(chunk)
                    seq += 1
                    await send("response_chunk", id=rid, seq=seq,
                               data_b64=base64.b64encode(chunk).decode("ascii"))
                await send("response_end", id=rid, last_seq=seq)
        except (ValueError, KeyError, TypeError):
            await send("error", id=rid, code="request_denied")
        except (aiohttp.ClientError, TimeoutError, OSError):
            if not socket.closed:
                await send("error", id=rid, code="upstream_failed")
        finally:
            jobs.pop(rid,None)
            windows.pop(rid,None)

    async def heartbeat():
        while True:
            await asyncio.sleep(20)
            await send("heartbeat")

    await send("register", gateway_id=config["gateway"])
    pulse = asyncio.create_task(heartbeat())
    try:
        while True:
            msg = await socket.receive_json(timeout=55 if ready else 8)
            if not isinstance(msg,dict) or msg.get("v") != 1:
                return
            kind, rid = msg.get("type"), msg.get("id","")
            if kind == "registered":
                ready = True
                continue
            if not ready:
                return
            if kind == "heartbeat_ack":
                continue
            if not re.fullmatch(r"req_[a-f0-9]{32}", rid):
                return
            if kind == "window_update" and rid in windows:
                n = msg["bytes"]
                if not isinstance(n,int) or not 1 <= n <= 262144:
                    return
                windows[rid].put_nowait(n)
            elif kind == "cancel" and rid in jobs:
                jobs[rid].cancel()
            elif kind == "request":
                now = time.monotonic()
                seen = {k:v for k,v in seen.items() if now-v < 90}
                if rid in seen or len(jobs)>=4 or not 1<=msg["window"]<=262144:
                    await send("error", id=rid, code="request_denied")
                    continue
                seen[rid]=now
                windows[rid]=asyncio.Queue(maxsize=32)
                jobs[rid]=asyncio.create_task(worker(msg,rid,windows[rid]))
    finally:
        tasks = [pulse,*jobs.values()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)


async def run(session,config):
    delay = 1
    while True:
        started = time.monotonic()
        try:
            async with session.ws_connect(GATEWAY,headers={"Authorization":"Bearer "+config["device"]},
                                          max_msg_size=1048576,heartbeat=25) as socket:
                await serve(socket,session,config)
        except (aiohttp.ClientError, OSError, TimeoutError, ValueError, TypeError, KeyError, asyncio.QueueFull):
            pass
        if time.monotonic()-started>60:
            delay = 1
        await asyncio.sleep(delay+random.random())
        delay = min(45,delay*2)
