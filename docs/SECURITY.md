# Security & Reliability Notes

- **Validation**: All REST requests validated by Pydantic v2 (`backend/schemas/models.py`).
- **Untrusted Uploads**: Image uploads enforce size (`MAX_UPLOAD_MB`), format verification via Pillow `verify()`, and safe text sanitization. Instructions inside uploaded text are never executed.
- **Confirmation Gate**: Unconfirmed or invalid observations never mutate active journey revision state.
- **Revision Concurrency**: Recovery approvals enforce `expected_revision == journey.revision` and reject stale approvals with `HTTP 409`.
- **Read-Only AI**: YatraSaathi uses 17 allowlisted read-only tools. It never performs bookings, payments, cancellations, or external messaging.
- **Secrets**: Zero credentials or `.env` files committed.
- **Scope**: This is a local hackathon prototype and is not hardened as a multi-tenant production SaaS platform (no external OAuth/JWT auth layer configured by default).
