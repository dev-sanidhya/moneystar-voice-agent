"""Web server: the demo page, a health check and the call socket.   python -m agent.server"""
import asyncio, logging, re, sys
import aiohttp
from aiohttp import web
from . import config as C
from . import store
from .call import Call
from .nlu import Brain
from .speech import Voice

log = logging.getLogger("moneystar")
S = web.AppKey("state", dict)


async def start(app):
    http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, connect=4, sock_read=20),
                                 connector=aiohttp.TCPConnector(limit=0, keepalive_timeout=300, ttl_dns_cache=600))   # no cap: every call holds a hearing connection, and a cap makes replies queue
    st = app[S]
    st.update(http=http, voice=Voice(http), brain=Brain(http), calls=0, ready=False, note="Preparing the voice")

    def prog(d, n): st["note"] = f"Preparing the voice, {d} of {n} lines"

    async def warm():
        if not (C.PLIVO_ID and C.PLIVO_TOKEN if C.SPEECH == "plivo" else C.GEMINI_KEY):
            st["note"] = "Plivo keys are missing. Run scripts/setup_keys.py, then restart."; return
        if C.CLONED and not ((key := C.INWORLD_KEY if C.TTS == "inworld" else C.SARVAM_KEY) and st["voice"].clone):
            st["note"] = "There is no cloned voice yet. Make one with scripts/clone.py, then restart." if key else "The key for the voice is missing. Run scripts/bakeoff.py keys, then restart."; return
        try:
            if C.SPEECH == "plivo" and not C.RECORD_LINES:
                st["ready"], st["note"] = True, "Ready"
                log.info("ready: http://localhost:%s  (not recording anything new)", C.PORT)
                return
            await st["voice"].prewarm(("sir",), prog)
            st["ready"], st["note"] = True, "Ready"
            log.info("ready: http://localhost:%s  speech=%s  llm=%s", C.PORT, C.SPEECH, [m["name"] for m in st["brain"].llms] or "none (rules only)")
            if C.EARLY_THINK: await st["brain"].warm()    # skipped on free keys: every request counts
            for kw in (dict(sirs=("ma'am",)), dict(lang="hi"), dict(lang="en")):
                await st["voice"].prewarm(**kw)
            log.info("every line is recorded")
        except Exception as e:
            log.error("voice setup failed: %s", e)
            if not st["ready"]: st["note"] = ("The cloned voice failed: " + str(e)[:120] if C.CLONED else "The voice service refused the request. Check the Plivo keys and balance.") if C.SPEECH == "plivo" else "The test voice failed to start."
    st["warm"] = asyncio.create_task(warm())
    st["live"] = set()
    store.purge_logs()


async def shutdown(app):
    """Restart or deploy during calls: end them properly so every log is saved and no paid stream stays open."""
    live = list(app[S]["live"])
    for c in live: c.finish("server_restart")
    if live: await asyncio.wait([asyncio.ensure_future(c.saved.wait()) for c in live], timeout=3)


async def stop(app):
    app[S]["warm"].cancel()
    await app[S]["http"].close()


async def health(req):
    st = req.app[S]
    return web.json_response({"ready": st["ready"], "note": st["note"], "calls": st["calls"], "voice": (st["voice"].clone or {}).get("name", "none") if C.CLONED else C.VOICE if C.SPEECH == "plivo" else "test"})


async def call(req):
    st = req.app[S]
    origin = req.headers.get("Origin")
    if origin and re.sub(r"^https?://", "", origin) != req.host:
        raise web.HTTPForbidden(text="Open the page from this server.")
    ws = web.WebSocketResponse(heartbeat=20, max_msg_size=1 << 20)
    await ws.prepare(req)
    if not st["ready"] or st["calls"] >= C.MAX_CALLS:
        await ws.send_json({"t": "error", "message": st["note"] if not st["ready"] else "All lines are busy. Try again in a minute."})
        await ws.close(); return ws
    phone = re.sub(r"\D", "", req.query.get("phone", ""))[-10:]
    if store.is_dnc(phone):
        await ws.send_json({"t": "error", "message": "This number asked not to be called again, so the call was blocked."})
        await ws.close(); return ws
    st["calls"] += 1
    c = None
    try:
        c = Call(ws, st["http"], st["voice"], st["brain"], req.query.get("title", "sir")[:8], phone)
        st["live"].add(c)
        await c.run()
    finally:
        st["calls"] -= 1
        st["live"].discard(c)
        if not ws.closed: await ws.close()
    return ws


async def index(_):
    return web.FileResponse(C.ROOT / "web" / "index.html", headers={"Cache-Control": "no-store"})


def make_app():
    app = web.Application()
    app[S] = {}
    app.on_startup.append(start); app.on_shutdown.append(shutdown); app.on_cleanup.append(stop)
    app.router.add_get("/", index); app.router.add_get("/health", health); app.router.add_get("/call", call)
    app.router.add_static("/web", C.ROOT / "web")
    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", stream=sys.stdout)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)
    web.run_app(make_app(), host=C.env("HOST", "127.0.0.1"), port=C.PORT, print=None)
