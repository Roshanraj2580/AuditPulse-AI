"""One-command launcher for AuditPulse AI."""

import os
import uvicorn
from backend.data.db import ensure_database


if __name__ == "__main__":
    ensure_database()
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("backend.main:app", host=host, port=port, reload=False)
