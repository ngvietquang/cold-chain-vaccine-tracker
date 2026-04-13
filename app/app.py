from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, url_for

from blockchain_client import BlockchainClient
from database import JsonDatabase
from hash_service import generate_hash, verify_hash
from mock_data import get_initial_batches, get_initial_logs


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
BATCHES_FILE = DATA_DIR / "mock_batches.json"
LOGS_FILE = DATA_DIR / "logs.json"

STATUS_LABELS = {
    "CREATED": "Created",
    "IN_TRANSIT": "In Transit",
    "VIOLATED": "Violated",
    "DELIVERED": "Delivered",
    "REJECTED": "Rejected",
}

EVENT_LABELS = {
    "BATCH_CREATED": "Batch Created",
    "CHECKPOINT": "Checkpoint",
    "VIOLATION": "Violation",
    "DELIVERED": "Delivered",
    "REJECTED": "Rejected",
}

TERMINAL_STATUSES = {"DELIVERED", "REJECTED"}

app = Flask(__name__)
app.config["SECRET_KEY"] = "cold-chain-prototype-secret"

db = JsonDatabase(BATCHES_FILE, LOGS_FILE)
blockchain = BlockchainClient()


def utc_now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalize_hash_value(value):
    if not value:
        return ""
    normalized = str(value).strip().lower()
    if normalized.startswith("0x"):
        normalized = normalized[2:]
    return normalized


def batch_hash_payload(batch):
    return {
        "batchId": batch["batchId"],
        "productName": batch["productName"],
        "manufacturer": batch["manufacturer"],
        "minTemp": int(batch["minTemp"]),
        "maxTemp": int(batch["maxTemp"]),
        "creator": batch["creator"],
        "createdAt": batch["createdAt"],
    }


def event_hash_payload(batch_id, event_type, actor, timestamp, evidence_uri, temperature=None, notes=""):
    return {
        "batchId": batch_id,
        "eventType": event_type,
        "actor": actor,
        "timestamp": timestamp,
        "evidenceUri": evidence_uri,
        "temperature": temperature,
        "notes": notes or "",
    }


def ensure_seed_data():
    if not db.get_batches():
        db.replace_batches(get_initial_batches())
    if not db.get_logs():
        db.replace_logs(get_initial_logs())


def normalize_local_store():
    batches = db.get_batches()
    changed = False

    for batch in batches:
        batch.setdefault("creator", "system-seed")
        batch.setdefault("createdAt", utc_now_iso())
        batch.setdefault("status", "CREATED")
        batch.setdefault("events", [])
        batch.setdefault("blockchainTxHashes", [])

        if not batch.get("batchHash"):
            batch["batchHash"] = generate_hash(batch_hash_payload(batch))
            changed = True

        for event in batch["events"]:
            event.setdefault("notes", "")
            event.setdefault("evidenceUri", "")
            event.setdefault("temperature", None)
            event.setdefault("txHash", "")

            if not event.get("eventHash"):
                event["eventHash"] = generate_hash(
                    event_hash_payload(
                        batch["batchId"],
                        event["eventType"],
                        event["actor"],
                        event["timestamp"],
                        event["evidenceUri"],
                        event.get("temperature"),
                        event.get("notes", ""),
                    )
                )
                changed = True

    if changed:
        db.replace_batches(batches)


def send_event_to_blockchain(batch_id, event):
    event_type = event["eventType"]
    actor = event["actor"]
    evidence_uri = event["evidenceUri"]
    event_hash = event["eventHash"]
    notes = event.get("notes", "")
    temperature = event.get("temperature")

    if event_type == "CHECKPOINT":
        return blockchain.record_checkpoint(
            batch_id=batch_id,
            actor=actor,
            temperature=int(temperature),
            evidence_uri=evidence_uri,
            event_hash=event_hash,
            notes=notes,
        )
    if event_type == "VIOLATION":
        return blockchain.record_violation(
            batch_id=batch_id,
            actor=actor,
            temperature=int(temperature),
            evidence_uri=evidence_uri,
            event_hash=event_hash,
            notes=notes,
        )
    if event_type == "DELIVERED":
        return blockchain.confirm_delivery(
            batch_id=batch_id,
            actor=actor,
            evidence_uri=evidence_uri,
            event_hash=event_hash,
            notes=notes,
        )
    if event_type == "REJECTED":
        return blockchain.reject_batch(
            batch_id=batch_id,
            actor=actor,
            evidence_uri=evidence_uri,
            event_hash=event_hash,
            notes=notes,
        )

    raise ValueError(f"Unsupported event type: {event_type}")


def bootstrap_blockchain():
    if not blockchain.is_ready():
        return

    batches = db.get_batches()
    changed = False

    for batch in batches:
        try:
            exists = blockchain.batch_exists(batch["batchId"])
        except Exception:
            continue

        if not exists:
            if not batch["events"]:
                continue

            creation_event = batch["events"][0]
            tx_hash = blockchain.create_batch(
                batch=batch,
                batch_hash=batch["batchHash"],
                actor=creation_event["actor"],
                evidence_uri=creation_event["evidenceUri"],
                event_hash=creation_event["eventHash"],
            )
            creation_event["txHash"] = tx_hash
            batch["blockchainTxHashes"].append(tx_hash)
            changed = True
            replay_events = batch["events"][1:]
        else:
            replay_events = []
            on_chain_count = blockchain.get_batch_event_count(batch["batchId"])
            if on_chain_count < len(batch["events"]):
                replay_events = batch["events"][on_chain_count:]

        for event in replay_events:
            tx_hash = send_event_to_blockchain(batch["batchId"], event)
            event["txHash"] = tx_hash
            batch["blockchainTxHashes"].append(tx_hash)
            changed = True

    if changed:
        db.replace_batches(batches)


def ensure_runtime_ready():
    ensure_seed_data()
    normalize_local_store()
    bootstrap_blockchain()


def update_batch_record(batch):
    db.upsert_batch(batch)


def build_event(batch_id, event_type, actor, evidence_uri, temperature=None, notes=""):
    timestamp = utc_now_iso()
    event = {
        "eventType": event_type,
        "actor": actor,
        "timestamp": timestamp,
        "evidenceUri": evidence_uri,
        "temperature": temperature,
        "notes": notes,
        "txHash": "",
    }
    event["eventHash"] = generate_hash(
        event_hash_payload(batch_id, event_type, actor, timestamp, evidence_uri, temperature, notes)
    )
    return event


def require_batch(batch_id):
    batch = db.get_batch(batch_id)
    if batch is None:
        flash(f"Batch {batch_id} not found.", "error")
        return None
    return batch


def sort_batches_for_dashboard(batches):
    return sorted(batches, key=lambda item: item.get("createdAt", ""), reverse=True)


@app.route("/")
@app.route("/batches")
def dashboard():
    ensure_runtime_ready()
    if request.args.get("view") == "create":
        return render_template("create_batch.html")

    batches = sort_batches_for_dashboard(db.get_batches())
    risk_batches = sum(1 for batch in batches if batch["status"] in {"VIOLATED", "REJECTED"})
    return render_template(
        "dashboard.html",
        batches=batches,
        risk_batches=risk_batches,
        status_labels=STATUS_LABELS,
        blockchain_connected=blockchain.is_ready(),
    )


@app.route("/batch/<batch_id>")
def batch_detail(batch_id):
    ensure_runtime_ready()
    batch = require_batch(batch_id)
    if batch is None:
        return redirect(url_for("dashboard"))

    logs = db.get_logs_for_batch(batch_id)
    on_chain_batch = None
    on_chain_events = []

    if blockchain.is_ready() and blockchain.batch_exists(batch_id):
        on_chain_batch = blockchain.get_batch(batch_id)
        event_count = blockchain.get_batch_event_count(batch_id)
        on_chain_events = [blockchain.get_batch_event(batch_id, index) for index in range(event_count)]

    return render_template(
        "batch_detail.html",
        batch=batch,
        logs=logs,
        on_chain_batch=on_chain_batch,
        on_chain_events=on_chain_events,
        status_labels=STATUS_LABELS,
        event_labels=EVENT_LABELS,
    )


@app.post("/batch/create")
def create_batch():
    ensure_runtime_ready()

    batch_id = request.form.get("batchId", "").strip()
    if not batch_id:
        flash("Batch ID is required.", "error")
        return redirect(url_for("dashboard", view="create"))

    if db.get_batch(batch_id):
        flash(f"Batch {batch_id} already exists.", "error")
        return redirect(url_for("dashboard", view="create"))

    batch = {
        "batchId": batch_id,
        "productName": request.form.get("productName", "").strip(),
        "manufacturer": request.form.get("manufacturer", "").strip(),
        "minTemp": int(request.form.get("minTemp", "2")),
        "maxTemp": int(request.form.get("maxTemp", "8")),
        "status": "CREATED",
        "creator": request.form.get("creator", "Raspberry Pi Operator").strip() or "Raspberry Pi Operator",
        "createdAt": utc_now_iso(),
        "batchHash": "",
        "blockchainTxHashes": [],
        "events": [],
    }

    batch["batchHash"] = generate_hash(batch_hash_payload(batch))
    creation_event = build_event(
        batch_id=batch["batchId"],
        event_type="BATCH_CREATED",
        actor=batch["creator"],
        evidence_uri=request.form.get("evidenceUri", "").strip() or f"ipfs://{batch_id.lower()}/created",
        temperature=None,
        notes="Batch created from Flask dashboard",
    )

    if not blockchain.is_ready():
        flash("Blockchain node is not ready. Start Hardhat node and deploy contract first.", "error")
        return redirect(url_for("dashboard", view="create"))

    tx_hash = blockchain.create_batch(
        batch=batch,
        batch_hash=batch["batchHash"],
        actor=creation_event["actor"],
        evidence_uri=creation_event["evidenceUri"],
        event_hash=creation_event["eventHash"],
    )

    creation_event["txHash"] = tx_hash
    batch["events"].append(creation_event)
    batch["blockchainTxHashes"].append(tx_hash)
    update_batch_record(batch)

    flash(f"Created batch {batch_id} on blockchain. TX: {tx_hash}", "success")
    return redirect(url_for("batch_detail", batch_id=batch_id))


@app.post("/batch/<batch_id>/checkpoint")
def add_checkpoint(batch_id):
    ensure_runtime_ready()
    batch = require_batch(batch_id)
    if batch is None:
        return redirect(url_for("dashboard"))

    if batch["status"] in TERMINAL_STATUSES:
        flash("Cannot add checkpoint to closed batch.", "error")
        return redirect(url_for("batch_detail", batch_id=batch_id))

    event = build_event(
        batch_id=batch_id,
        event_type="CHECKPOINT",
        actor=request.form.get("actor", "Cold Storage Hub").strip() or "Cold Storage Hub",
        evidence_uri=request.form.get("evidenceUri", "").strip() or f"ipfs://{batch_id.lower()}/checkpoint",
        temperature=int(request.form.get("temperature", "5")),
        notes=request.form.get("notes", "").strip() or "Temperature checkpoint recorded",
    )

    tx_hash = send_event_to_blockchain(batch_id, event)
    event["txHash"] = tx_hash

    batch["events"].append(event)
    batch["blockchainTxHashes"].append(tx_hash)
    if batch["status"] == "CREATED":
        batch["status"] = "IN_TRANSIT"

    db.add_log(
        {
            "batchId": batch_id,
            "timestamp": event["timestamp"],
            "temperature": event["temperature"],
            "location": event["actor"],
            "status": "normal",
            "evidenceUri": event["evidenceUri"],
        }
    )
    update_batch_record(batch)

    flash(f"Checkpoint recorded. TX: {tx_hash}", "success")
    return redirect(url_for("batch_detail", batch_id=batch_id))


@app.post("/batch/<batch_id>/violation")
def add_violation(batch_id):
    ensure_runtime_ready()
    batch = require_batch(batch_id)
    if batch is None:
        return redirect(url_for("dashboard"))

    if batch["status"] in TERMINAL_STATUSES:
        flash("Cannot record violation on closed batch.", "error")
        return redirect(url_for("batch_detail", batch_id=batch_id))

    event = build_event(
        batch_id=batch_id,
        event_type="VIOLATION",
        actor=request.form.get("actor", "Quality Inspector").strip() or "Quality Inspector",
        evidence_uri=request.form.get("evidenceUri", "").strip() or f"ipfs://{batch_id.lower()}/violation",
        temperature=int(request.form.get("temperature", "12")),
        notes=request.form.get("notes", "").strip() or "Temperature out of safe range",
    )

    tx_hash = send_event_to_blockchain(batch_id, event)
    event["txHash"] = tx_hash

    batch["events"].append(event)
    batch["blockchainTxHashes"].append(tx_hash)
    batch["status"] = "VIOLATED"

    db.add_log(
        {
            "batchId": batch_id,
            "timestamp": event["timestamp"],
            "temperature": event["temperature"],
            "location": event["actor"],
            "status": "violation",
            "evidenceUri": event["evidenceUri"],
        }
    )
    update_batch_record(batch)

    flash(f"Violation recorded. TX: {tx_hash}", "success")
    return redirect(url_for("batch_detail", batch_id=batch_id))


@app.post("/batch/<batch_id>/deliver")
def deliver_batch(batch_id):
    ensure_runtime_ready()
    batch = require_batch(batch_id)
    if batch is None:
        return redirect(url_for("dashboard"))

    if batch["status"] in TERMINAL_STATUSES:
        flash("Batch is already closed.", "error")
        return redirect(url_for("batch_detail", batch_id=batch_id))

    event = build_event(
        batch_id=batch_id,
        event_type="DELIVERED",
        actor=request.form.get("actor", "Clinic Receiver").strip() or "Clinic Receiver",
        evidence_uri=request.form.get("evidenceUri", "").strip() or f"ipfs://{batch_id.lower()}/delivered",
        temperature=None,
        notes=request.form.get("notes", "").strip() or "Delivery confirmed",
    )

    tx_hash = send_event_to_blockchain(batch_id, event)
    event["txHash"] = tx_hash

    batch["events"].append(event)
    batch["blockchainTxHashes"].append(tx_hash)
    batch["status"] = "DELIVERED"
    update_batch_record(batch)

    flash(f"Delivery confirmed. TX: {tx_hash}", "success")
    return redirect(url_for("batch_detail", batch_id=batch_id))


@app.post("/batch/<batch_id>/reject")
def reject_batch(batch_id):
    ensure_runtime_ready()
    batch = require_batch(batch_id)
    if batch is None:
        return redirect(url_for("dashboard"))

    if batch["status"] in TERMINAL_STATUSES:
        flash("Batch is already closed.", "error")
        return redirect(url_for("batch_detail", batch_id=batch_id))

    event = build_event(
        batch_id=batch_id,
        event_type="REJECTED",
        actor=request.form.get("actor", "Regulatory Inspector").strip() or "Regulatory Inspector",
        evidence_uri=request.form.get("evidenceUri", "").strip() or f"ipfs://{batch_id.lower()}/rejected",
        temperature=None,
        notes=request.form.get("notes", "").strip() or "Batch rejected",
    )

    tx_hash = send_event_to_blockchain(batch_id, event)
    event["txHash"] = tx_hash

    batch["events"].append(event)
    batch["blockchainTxHashes"].append(tx_hash)
    batch["status"] = "REJECTED"
    update_batch_record(batch)

    flash(f"Batch rejected. TX: {tx_hash}", "success")
    return redirect(url_for("batch_detail", batch_id=batch_id))


@app.route("/batch/<batch_id>/verify")
def verify_batch(batch_id):
    ensure_runtime_ready()
    batch = require_batch(batch_id)
    if batch is None:
        return redirect(url_for("dashboard"))

    local_batch_hash = batch.get("batchHash", "")
    generated_batch_hash = generate_hash(batch_hash_payload(batch))
    batch_local_valid = verify_hash(batch_hash_payload(batch), local_batch_hash)

    chain_batch_hash = ""
    batch_chain_valid = False
    on_chain_available = blockchain.is_ready() and blockchain.batch_exists(batch_id)
    chain_event_count = 0

    if on_chain_available:
        on_chain_batch = blockchain.get_batch(batch_id)
        chain_batch_hash = on_chain_batch["batchHash"]
        batch_chain_valid = normalize_hash_value(local_batch_hash) == normalize_hash_value(chain_batch_hash)
        chain_event_count = blockchain.get_batch_event_count(batch_id)

    event_results = []
    for index, event in enumerate(batch["events"]):
        payload = event_hash_payload(
            batch_id=batch_id,
            event_type=event["eventType"],
            actor=event["actor"],
            timestamp=event["timestamp"],
            evidence_uri=event["evidenceUri"],
            temperature=event.get("temperature"),
            notes=event.get("notes", ""),
        )
        calculated_hash = generate_hash(payload)
        local_valid = verify_hash(payload, event["eventHash"])
        chain_hash = ""
        chain_valid = False

        if on_chain_available and index < chain_event_count:
            on_chain_event = blockchain.get_batch_event(batch_id, index)
            chain_hash = on_chain_event["eventHash"]
            chain_valid = normalize_hash_value(event["eventHash"]) == normalize_hash_value(chain_hash)

        event_results.append(
            {
                "index": index,
                "eventType": event["eventType"],
                "actor": event["actor"],
                "storedHash": event["eventHash"],
                "calculatedHash": calculated_hash,
                "chainHash": chain_hash,
                "localValid": local_valid,
                "chainValid": chain_valid if on_chain_available else False,
            }
        )

    overall_valid = batch_local_valid and batch_chain_valid and all(
        item["localValid"] and item["chainValid"] for item in event_results
    )

    return render_template(
        "verify.html",
        batch=batch,
        overall_valid=overall_valid,
        local_batch_hash=local_batch_hash,
        generated_batch_hash=generated_batch_hash,
        chain_batch_hash=chain_batch_hash,
        batch_local_valid=batch_local_valid,
        batch_chain_valid=batch_chain_valid,
        on_chain_available=on_chain_available,
        event_results=event_results,
        event_labels=EVENT_LABELS,
    )


ensure_runtime_ready()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
