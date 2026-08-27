"""Attendance-integration boundary (Stage 6).

This module is the ONLY seam where a recognized event passes to the existing
attendance/presence engine (owned by another component).

It deliberately contains NO attendance logic: no present/late calculation, no
presence verification, no early-exit detection, no percentage, no anomalies.
The other team's attendance engine consumes a validated recognition event by
calling :func:`handoff_recognized_event` (or by reading from the
``RecognitionEvent`` table itself).

If an asynchronous/publish boundary is needed later (e.g. an internal event
bus or queue), this function is the single place to attach it - callers never
reach into the attendance engine directly.
"""

from __future__ import annotations


def handoff_recognized_event(event: dict) -> dict:
    """Hand a validated recognition event to the attendance engine.

    This is intentionally a pass-through / no-op today: the attendance engine
    is not part of this backend. It exists to define the integration contract
    and the single extension point the attendance team will plug into.

    ``event`` is the ``RecognitionEventRead``-shaped result (event_id,
    student_id, student_name, confidence, status, recognized_at,
    department_id, section_id, ...). The event is returned unchanged so the
    caller (and the attendance engine) can chain transformations without this
    backend inventing attendance semantics.

    Future attendance-specific calls (mark present, resolve timetable slot)
    must live in the attendance team's component and be invoked from here,
    never duplicated elsewhere.
    """
    return event