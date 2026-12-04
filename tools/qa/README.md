# QA scripts (no Django needed)

Static checks (run from anywhere; paths assume the project is at /home/claude/ku-connect, edit ROOT at the top):
- `py_static.py`: unresolved project imports, undefined names, unused imports.
- `django_static.py`: model/serializer/admin field names, index name length, URL includes, installed apps, test fixtures.
- `frontend_static.py`: every frontend API call has a backend route; every page, script and redirect target exists.
- `minipytest.py`: runs the Django-free tests without pytest, for example
  `python3 tools/qa/minipytest.py apps/chatbot/tests/test_grounding.py`.

Browser tests (Playwright with mocked API responses; edit ROOT and ports at the top): `qa_auth.py`, `qa_chat.py`,
`qa_support.py`, `qa_dash.py`. They do not need the backend. `qa_dash.py` currently FAILS its layout check (see README, Phase 9).
