"""End-to-end on a simulated charger: a real GAIA (uvicorn), a charge point over a real WebSocket, an owner command
over HTTP signed with a wallet. Run inside a throwaway container (it starts GAIA on 127.0.0.1:9399).

    python e2e_simulator.py        # prints each step; exit 0 when the start and the stop are both verified
"""
import asyncio, base64, hashlib, json, os, secrets, subprocess, sys, tempfile, time, threading
from pathlib import Path

import httpx, websockets, yaml
from eth_account import Account

PORT, PW, CP = 9399, secrets.token_urlsafe(24), "SIM-WALLBOX-1"
acct = Account.create()
work = Path(tempfile.mkdtemp())
(work / "act.yaml").write_text(yaml.safe_dump({"actuators": [{
    "id": "wallbox-1", "kind": "ocpp16", "topic": CP, "password_sha256": hashlib.sha256(PW.encode()).hexdigest(),
    "max_current_a": 16, "expect_on_w": 2000, "off_max_w": 50, "min_on_s": 60, "max_on_s": 7200,
    "cooldown_s": 0, "effect_timeout_s": 30, "owner": acct.address, "local_tags": ["OWNER-CARD"]}]}))
env = {**os.environ, "GAIA_ACTUATION_ENABLED": "1", "GAIA_ACTUATORS_FILE": str(work / "act.yaml"),
       "GAIA_ACTUATION_DIR": str(work), "GAIA_PORT": str(PORT), "GAIA_CONSUMPTION_SAMPLER": "0",
       "GAIA_PUBLIC_URL": f"http://127.0.0.1:{PORT}", "ORACLE_DATA_DIR": str(work)}
server = subprocess.Popen([sys.executable, "-m", "gaia.main"], env=env, stdout=open(work / "gaia.log", "w"),
                          stderr=subprocess.STDOUT)
base = f"http://127.0.0.1:{PORT}"
for _ in range(120):
    try:
        if httpx.get(f"{base}/health", timeout=1).status_code == 200:
            break
    except httpx.HTTPError:
        time.sleep(0.5)
print("GAIA up:", httpx.get(f"{base}/health").json())

state = {"tx": None, "limit_until": None, "energy": 50_000.0, "calls": [], "at": time.time(), "p": 0.0}


async def charge_point():
    auth = "Basic " + base64.b64encode(f"{CP}:{PW}".encode()).decode()
    async with websockets.connect(f"ws://127.0.0.1:{PORT}/ocpp/{CP}", subprotocols=["ocpp1.6"],
                                  additional_headers={"Authorization": auth}) as ws:
        print("charger connected, subprotocol", ws.subprotocol)
        n = 0

        async def call(action, payload):
            nonlocal n
            n += 1
            await ws.send(json.dumps([2, f"cp{n}", action, payload]))

        def power():
            if state["tx"] is None or (state["limit_until"] and time.time() >= state["limit_until"]):
                return 0.0
            return 3680.0   # 16 A, one phase

        async def meter():
            now = time.time()  # the register integrates the power actually drawn since the last report
            state["energy"] += state["p"] * (now - state["at"]) / 3600.0
            state["at"], state["p"] = now, power()
            await call("MeterValues", {"connectorId": 1, "meterValue": [{"timestamp": "2026-12-06T12:00:00Z",
                "sampledValue": [{"value": str(power()), "measurand": "Power.Active.Import", "unit": "W"},
                                 {"value": f"{state['energy']:.1f}", "measurand": "Energy.Active.Import.Register", "unit": "Wh"}]}]})

        await call("BootNotification", {"chargePointVendor": "Sim", "chargePointModel": "Wallbox"})
        await call("StatusNotification", {"connectorId": 1, "errorCode": "NoError", "status": "Preparing"})
        async for raw in ws:
            msg = json.loads(raw)
            if msg[0] == 3:
                if isinstance(msg[2], dict) and "transactionId" in msg[2]:
                    if msg[2]["idTagInfo"]["status"] == "Accepted" and state.get("starting"):
                        state["tx"], state["starting"] = msg[2]["transactionId"], False
                        await meter()
                continue
            _, uid, action, payload = msg
            state["calls"].append(action)
            if action == "RemoteStartTransaction":
                prof = payload.get("chargingProfile", {})
                end = prof.get("chargingSchedule", {}).get("chargingSchedulePeriod", [{}, {}])[1].get("startPeriod")
                state["limit_until"] = time.time() + end if end else None
                print("RemoteStartTransaction:", payload["idTag"], "profile 0 A at", end, "s")
                await ws.send(json.dumps([3, uid, {"status": "Accepted"}]))
                state["starting"] = True
                await call("StartTransaction", {"connectorId": 1, "idTag": payload["idTag"],
                                                "meterStart": int(state["energy"]), "timestamp": "2026-12-06T12:00:00Z"})
            elif action == "RemoteStopTransaction":
                await ws.send(json.dumps([3, uid, {"status": "Accepted"}]))
                tx, state["tx"] = state["tx"], None
                await call("StopTransaction", {"transactionId": tx, "meterStop": int(state["energy"]),
                                               "timestamp": "2026-12-06T12:01:00Z"})
                await meter()
            elif action == "TriggerMessage":
                await ws.send(json.dumps([3, uid, {"status": "Accepted"}]))
                await meter()
            else:
                await ws.send(json.dumps([3, uid, {"status": "Accepted"}]))


threading.Thread(target=lambda: asyncio.run(charge_point()), daemon=True).start()
time.sleep(2)


def owner(action, duration):
    from gaia.owner_auth import typed_data
    now, nonce = int(time.time()), "0x" + secrets.token_hex(32)
    doc = typed_data(gaia=base, actuator="wallbox-1", action=action, duration_s=duration, issued_at=now, nonce=nonce)
    sig = Account.sign_typed_data(acct.key, full_message={**doc, "message": {**doc["message"],
                                                                                 "nonce": bytes.fromhex(nonce[2:])}})
    auth = {"signer": acct.address, "issued_at": now, "nonce": nonce,
            "signature": "0x" + sig.signature.hex().removeprefix("0x")}
    r = httpx.post(f"{base}/ai-market/v2/invoke", timeout=90, json={"capability_id": "gaia.owner.command@v1",
        "input": {"actuator_id": "wallbox-1", "command": action, "duration_s": duration, "auth": auth}})
    return r.json()


ok = True
out = owner("on", 1800)
eff = (out.get("output") or out.get("result") or {}).get("effect") or {}
print("owner on :", out.get("success", out.get("ok")), eff, (out.get("output") or {}).get("auto_off_at"))
if not eff.get("verified"):
    print("  refused:", out.get("error"), str(out.get("detail") or out)[:300])
    import re
    cid = re.search(r"act_[0-9a-f]+", str(out))
    if cid:
        ev = httpx.get(f"{base}/actuation/v1/evidence/{cid.group(0)}").json()
        for c in (ev.get("verdict") or {}).get("checks", []):
            if not c.get("ok", c.get("passed", True)):
                print("  failed check:", json.dumps(c)[:400])
        for side in ("before", "after"):
            r = (ev.get(side) or {}).get("reading") or {}
            print(" ", side, r.get("ts"), r.get("values"))
ok &= bool(eff.get("verified"))
out = owner("off", 0)
eff = (out.get("output") or out.get("result") or {}).get("effect") or {}
print("owner off:", out.get("success", out.get("ok")), eff)
ok &= bool(eff.get("verified"))
print("calls GAIA made to the charger:", state["calls"])
status = httpx.get(f"{base}/actuation/v1/status").json()
print("status:", [(a["actuator_id"], a["relay_on"]) for a in status.get("actuators", status if isinstance(status, list) else [])])
server.terminate()
if not ok:
    print(open(work / "gaia.log").read()[-3000:])
sys.exit(0 if ok else 1)
