"""
Saved analyses: every completed analysis is stored (configuration + inputs)
so it can be reopened later. Results are recomputed on reopen rather than
trusted from storage, so a reopened analysis always reflects the current
statistics engine.
"""

import json
import os

from sqlalchemy import select

from core.schema import StandardDataset
from database.database import SessionLocal, engine
from database.models import Base, Experiment
from exports.json_export import _to_jsonable


_initialised = False


def _init():
    global _initialised
    if not _initialised:
        Base.metadata.create_all(bind=engine)
        _initialised = True


def history_enabled() -> bool:
    """History is on by default only when the app is opened on this machine
    (localhost). On a shared deployment one database would show every
    visitor everyone else's experiments, so there it's opt-in via the
    ABLYTICS_SAVE_HISTORY environment variable or `save_history = true`
    under [database] in Streamlit secrets."""

    flag = os.environ.get("ABLYTICS_SAVE_HISTORY")
    if flag is not None:
        return flag.strip().lower() in ("1", "true", "yes")

    try:
        import streamlit as st

        try:
            secret = st.secrets.get("database", {}).get("save_history")
        except Exception:
            secret = None
        if secret is not None:
            return bool(secret)

        host = (st.context.headers.get("Host") or "").split(":")[0]
        return host in ("localhost", "127.0.0.1", "::1", "[::1]")
    except Exception:
        return False


def save_analysis(dataset: StandardDataset, results: dict) -> int:
    _init()
    stats = results.get("statistics") or {}
    record = Experiment(
        project_name=dataset.project_name or "Untitled",
        mode=dataset.source,
        selected_metrics=json.dumps(dataset.selected_metrics),
        dataset=json.dumps(_to_jsonable(dataset), default=str),
        results=json.dumps({"overall_verdict": stats.get("overall_verdict")}),
    )
    with SessionLocal() as session:
        session.add(record)
        session.commit()
        return record.id


def list_recent(limit: int = 10) -> list[dict]:
    _init()
    with SessionLocal() as session:
        rows = session.scalars(
            select(Experiment).order_by(Experiment.id.desc()).limit(limit)
        ).all()
        return [
            {
                "id": r.id,
                "project_name": r.project_name,
                "mode": r.mode,
                "metrics": json.loads(r.selected_metrics),
                "verdict": (json.loads(r.results) if r.results else {}).get("overall_verdict"),
                "created_at": r.created_at,
            }
            for r in rows
        ]


def load_dataset(experiment_id: int) -> StandardDataset | None:
    _init()
    with SessionLocal() as session:
        record = session.get(Experiment, experiment_id)
        if record is None:
            return None
        return StandardDataset.from_dict(json.loads(record.dataset))


def delete_analysis(experiment_id: int) -> None:
    _init()
    with SessionLocal() as session:
        record = session.get(Experiment, experiment_id)
        if record is not None:
            session.delete(record)
            session.commit()
