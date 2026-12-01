"""Opt-in local measurements. Never connects to a supplied/live database."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from datetime import datetime, timezone
import json
from importlib.metadata import version
import os
from pathlib import Path
import platform
import random
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.measurement_utils import summary, timed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=50)
    parser.add_argument("--users", type=int, default=4)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--output", type=Path, default=ROOT / "measurement-results/latest.json")
    args = parser.parse_args()
    if not 2 <= args.samples <= 10000 or not 2 <= args.users <= 32:
        parser.error("samples must be 2..10000; users must be 2..32")
    random.seed(args.seed)
    report = {
        "schema_version": 1, "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {"python": sys.version, "platform": platform.platform(),
                        "cpu_count": os.cpu_count(), "database": "temporary SQLite",
                        "samples": args.samples, "users": args.users, "seed": args.seed,
                        "scope": "local loopback HTTP; single process; synthetic fixtures"},
        "limitations": [
            "Not production/Render latency or PostgreSQL parity; no real-user counts.",
            "Percentiles from small samples are exploratory, especially p99.",
            "Timing runs exclude tracemalloc; memory snapshots are a separate workload.",
            "Counters count SQL executions, not DB round trips within executemany.",
            "Some concurrency scenarios may expose existing game races; inspect observations.",
        ],
    }
    def git(*parts):
        return subprocess.check_output(["git", *parts], cwd=ROOT, text=True).strip()
    report["environment"]["packages"] = {name: version(name) for name in ("fastapi", "sqlalchemy", "uvicorn")}
    report["environment"]["commit"] = git("rev-parse", "HEAD")
    report["environment"]["dirty"] = bool(git("status", "--porcelain"))
    with tempfile.TemporaryDirectory(prefix="cgp-measure-") as temp:
        # MUST precede importing main/database: main creates tables on import.
        os.environ["DATABASE_URL"] = "sqlite:///" + (Path(temp) / "measure.db").as_posix()
        # Isolate signing as well as storage; CI has no local .env.
        os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
        from sqlalchemy import event
        from main import app
        from database.database import engine, SessionLocal
        from routers.card_router import get_card_service
        from routers.deck_router import get_deck_service
        from routers.game_router import get_game_service
        from services.auth_service import AuthService
        from services.user_service import UserService
        from services.game_service import GameService
        from engines.game_engine import GameEngine
        from templates.ai_deck import create_ai_deck
        from templates.effect_templates import EFFECT_TEMPLATES, _generate_search_templates
        from enums.effect_type import EffectType

        counter = ContextVar("measurement_sql", default=None)
        @event.listens_for(engine, "before_cursor_execute")
        def count_sql(conn, cursor, statement, parameters, context, executemany):
            current = counter.get()
            if current is not None:
                current["count"] += 1

        @app.middleware("http")
        async def request_sql_count(request, call_next):
            current = {"count": 0}
            token = counter.set(current)
            try:
                response = await call_next(request)
                response.headers["X-CGP-Measurement-SQL"] = str(current["count"])
                return response
            finally:
                counter.reset(token)

        # Fixture setup is outside measured sections. Every user owns a 40-card
        # default deck plus 12 extra cards for collection scaling (52 total).
        users = []
        for index in range(args.users):
            with SessionLocal() as db:
                user = UserService(db).create_user(f"measure-{index}", "fixture-not-a-login-password")
                uid = user.user_id
                cards = get_card_service(db)
                cards.create_starter_collection(uid)
                ids = [row["card_id"] for row in cards.get_card_collection(uid)]
                deck = get_deck_service(db).create_deck(uid, "measure-40", ids[:40])
                auth = AuthService(UserService(db)).create_access_token(uid)
                users.append({"id": uid, "deck": deck.deck_id, "token": auth})

        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        listener.listen(128)
        import uvicorn
        server = uvicorn.Server(uvicorn.Config(app, log_level="critical", access_log=False))
        thread = threading.Thread(target=lambda: server.run(sockets=[listener]), daemon=True)
        thread.start()
        deadline = time.monotonic() + 15
        while not server.started:
            if not thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("Isolated API did not start")
            time.sleep(.05)
        base = f"http://127.0.0.1:{port}"
        samples = []
        lock = threading.Lock()
        def call(user, method, path, payload=None, label=None, record=True):
            data = None if payload is None else json.dumps(payload).encode()
            req = Request(base + path, data=data, method=method, headers={
                "Authorization": "Bearer " + user["token"], "Content-Type": "application/json"})
            start = time.perf_counter()
            try:
                with urlopen(req, timeout=15) as response:
                    body = response.read()
                    status = response.status
                    sql = int(response.headers.get("X-CGP-Measurement-SQL", 0))
            except HTTPError as response:
                status, body = response.code, response.read()
                sql = int(response.headers.get("X-CGP-Measurement-SQL", 0))
            duration = (time.perf_counter() - start) * 1000
            try:
                parsed = json.loads(body)
            except ValueError:
                parsed = None
            if record:
                with lock:
                    samples.append({"operation": label or path, "ms": duration,
                                    "status": status, "sql_commands": sql})
            return status, parsed

        try:
            # Untimed HTTP warmup. Every measured play gets a freshly started
            # match; /start setup calls are excluded from play timing samples.
            for user in users:
                status, _ = call(user, "GET", "/users/me", record=False)
                if status != 200:
                    raise RuntimeError("Fixture authentication failed")
            for size in (40, 52):
                with SessionLocal() as db:
                    ids = [r["card_id"] for r in get_card_service(db).get_card_collection(users[0]["id"])]
                    deck = get_deck_service(db).create_deck(users[0]["id"], f"measure-{size}", ids[:size])
                    deck_id = deck.deck_id
                for _ in range(args.samples):
                    call(users[0], "POST", "/game/start", {"deck_id": deck_id},
                         label=f"battle_start_{size}")
            for _ in range(args.samples):
                call(users[0], "GET", "/cards/", label="collection_52")
                call(users[0], "GET", f"/decks/{users[0]['deck']}", label="deck_details_40")
                call(users[0], "GET", "/shop/", label="shop_inventory")
                status, _ = call(users[0], "POST", "/game/start",
                                 {"deck_id": users[0]["deck"]}, record=False)
                if status != 200:
                    raise RuntimeError("Play fixture initialization failed")
                call(users[0], "POST", "/game/play", {"hand_index": 0}, label="fresh_turn_play")

            # Component timing: fresh DB reconstruction and fresh engine each
            # sample, both outside HTTP. No shared evolving battle state.
            reconstruction, initialization, component_queries = [], [], []
            for _ in range(args.samples):
                with SessionLocal() as db:
                    current = {"count": 0}
                    token = counter.set(current)
                    try:
                        deck, elapsed = timed(lambda: get_deck_service(db).get_deck(users[0]["deck"]))
                    finally:
                        counter.reset(token)
                    reconstruction.append(elapsed)
                    component_queries.append(current["count"])
                opponent = create_ai_deck()
                game = GameEngine()
                _, elapsed = timed(lambda: game.initialize_game(deck, opponent))
                initialization.append(elapsed)
            report["components"] = {
                "reconstruction_40": summary(reconstruction),
                "reconstruction_sql_samples": component_queries,
                "engine_initialization_40": summary(initialization),
            }

            for user in users:
                call(user, "POST", "/game/start", {"deck_id": user["deck"]}, record=False)
            with ThreadPoolExecutor(max_workers=args.users) as pool:
                distinct = list(pool.map(
                    lambda user: call(user, "POST", "/game/play", {"hand_index": 0},
                                      label="distinct_user_parallel_play"), users))
            report["concurrency"] = {
                "distinct_users": {"requests": len(distinct),
                    "successful_turn_2": sum(status == 200 and body.get("turn_number") == 2
                                             for status, body in distinct),
                    "separate_runtime_instances": len({id(GameService._active_games[u["id"]]) for u in users}) == len(users)},
            }
            call(users[0], "POST", "/game/start", {"deck_id": users[0]["deck"]}, record=False)
            with ThreadPoolExecutor(max_workers=args.users) as pool:
                repeated = list(pool.map(
                    lambda _: call(users[0], "POST", "/game/play", {"hand_index": 0},
                                   label="same_user_parallel_play"), range(args.users)))
            report["concurrency"]["same_user"] = {
                "statuses": [status for status, _ in repeated],
                "returned_turns": [body.get("turn_number") if isinstance(body, dict) else None
                                   for _, body in repeated],
                "interpretation": "Observation only: no request idempotency/locking contract is implemented.",
            }

            # Catalogue timing independent from importing the whole module.
            report["catalogue"] = {"generation": summary([
                timed(_generate_search_templates)[1] for _ in range(args.samples)])}
            tracemalloc.start()
            before = tracemalloc.get_traced_memory()[0]
            catalogue = _generate_search_templates()
            retained, peak = tracemalloc.get_traced_memory()
            report["catalogue"].update({"entries": len(catalogue),
                "retained_python_bytes_delta": retained - before,
                "peak_traced_python_bytes": peak})
            del catalogue
            tracemalloc.stop()

            # Explicit service-end lifecycle (not full-match victory simulation).
            # Keep one abandoned match per user, then end them without rewards.
            for user in users:
                call(user, "POST", "/game/start", {"deck_id": user["deck"]}, record=False)
            memory = {"abandoned_active_matches": len(GameService._active_games)}
            GameService._active_games.clear()
            GameService._completed_game_states.clear()
            tracemalloc.start()
            before = tracemalloc.get_traced_memory()[0]
            for _ in range(args.samples):
                with SessionLocal() as db:
                    service = get_game_service(db)
                    service.start_game(users[0]["id"], users[0]["deck"])
                    service.end_game(users[0]["id"])
            retained, peak = tracemalloc.get_traced_memory()
            memory.update({"workload": "explicit service start/end without winning/rewards",
                           "cycles": args.samples, "retained_python_bytes_delta": retained - before,
                           "peak_traced_python_bytes": peak,
                           "active_after_end": len(GameService._active_games),
                           "completed_cache_after_end": len(GameService._completed_game_states),
                           "restart": "not measured; fresh-process dictionaries are not durable storage"})
            tracemalloc.stop()
            report["session_memory"] = memory
            report["scope_inventory"] = {
                "shop_template_definitions": sum(len(g) for g in EFFECT_TEMPLATES.values()),
                "search_template_definitions": len(EFFECT_TEMPLATES[EffectType.SEARCH_DECK]),
                "engine_effect_types_declared": [e.name for e in EffectType],
                "qualification": "Definition counts, not proof every ability works. See regression results.",
            }
            report["requests"] = samples
            report["operations"] = {}
            for operation in sorted({s["operation"] for s in samples}):
                rows = [s for s in samples if s["operation"] == operation]
                good = [s for s in rows if 200 <= s["status"] < 300]
                report["operations"][operation] = {
                    "requests": len(rows), "failures": len(rows) - len(good),
                    "success_latency": summary([s["ms"] for s in good]),
                    "all_latency": summary([s["ms"] for s in rows]),
                    "sql_commands_samples": [s["sql_commands"] for s in rows],
                }
            regression = subprocess.run([sys.executable, "scripts/run_tests.py"],
                                        cwd=ROOT, capture_output=True, text=True)
            report["regression"] = {"command": "python scripts/run_tests.py",
                                    "exit_code": regression.returncode,
                                    "output": regression.stdout + regression.stderr}
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            listener.close()
            engine.dispose()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2))
    print(f"Report saved: {args.output}")
    failed = sum(v["failures"] for k, v in report["operations"].items()
                 if not k.startswith("same_user_"))
    isolation = report["concurrency"]["distinct_users"]
    invariant_failures = (
        isolation["successful_turn_2"] != args.users
        or not isolation["separate_runtime_instances"]
        or report["session_memory"]["active_after_end"] != 0
        or report["session_memory"]["completed_cache_after_end"] != 0
    )
    print(f"Non-race workload failures: {failed}; regression exit: {report['regression']['exit_code']}; invariant failure: {invariant_failures}")
    return 1 if failed or report["regression"]["exit_code"] or invariant_failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
