"""Pick the protobuf backend before streamlit (imported by test_app.py) imports protobuf with a stale C++ one."""

from __future__ import annotations

import os

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")
