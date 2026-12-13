# Contributing

## Add an alternative

Everything is in [`knowledge.json`](custom_components/cloud_exit/data/knowledge.json). No Python needed.

1. Describe the alternative under `alternatives`:

   ```json
   "meross_lan": {
     "name": "Meross LAN",
     "type": "hacs",
     "domain": "meross_lan",
     "repo": "krahabb/meross_lan",
     "url": "https://github.com/krahabb/meross_lan",
     "effort": 2,
     "needs": [],
     "setup": { "en": "What to do, in one or two sentences.", "fr": "La même chose en français." },
     "limits": { "en": "What people should know first.", "fr": "Ce qu'il faut savoir avant." }
   }
   ```

2. List its id under `integrations`, for each cloud integration it replaces.

| Field | Values |
| --- | --- |
| `type` | `core`, `hacs`, `server`, `firmware`, `radio`, `hardware` |
| `effort` | 1: a setting. 2: a few steps. 3: some tinkering, a server or a firmware. 4: hardware to replace. |
| `needs` | `bluetooth`, `esphome`, `matter`, `mqtt`, `zigbee` |
| `limits` | `null` if there is nothing to warn about |

If you do not speak French, write the English text twice and say so in the pull request.

An alternative must:

- work without the vendor's cloud once it is set up,
- be maintained, or be clearly marked as no longer so in `limits`,
- be open source, or part of Home Assistant,
- be one you have used, or that you can document with a source.

## Announce a shutdown

Add it under `shutdowns`, with the vendor's announcement as `source`, or a press article if there is none.

## Run the checks

You need Python 3.14.

```bash
pip install -r requirements_test.txt
ruff check . && ruff format --check .
pytest
python scripts/check_knowledge.py
```

The last one asks GitHub whether the projects still exist. Set `GITHUB_TOKEN` if you reach the rate limit.
