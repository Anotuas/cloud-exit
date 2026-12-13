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
| `type` | `setting`, `core`, `hacs`, `server`, `firmware`, `radio`, `hardware` |
| `effort` | 1: a setting. 2: a few steps. 3: some tinkering, a server or a firmware. 4: hardware to replace. |
| `needs` | `bluetooth`, `esphome`, `infrared`, `matter`, `mqtt`, `zigbee`, `zwave` |
| `limits` | `null` if there is nothing to warn about |
| `roles` | Optional. The kinds of devices it suits, such as `camera` or `lock`. All of them if left out. |
| `not_for` | Optional. The kinds of devices it does not suit |
| `search` | Optional. The words that find what has to be bought, without a tag or a shop name |
| `radios` | Optional, instead of `search`. The radios that work, such as `zigbee`. The words then come from the kind of device and from what the home has. |
| `check` | Optional. What to check in the description before buying |
| `warning` | Optional. What could go wrong. Required for alarms, sirens and smoke detectors. |
| `after` | Optional. The ids that must come first in a plan |
| `shared` | Optional. `true` when many brands use it, such as HomeKit |

If it only works with some models, and a page says which, add `fits`. The plan then compares them with the model and firmware that Home Assistant knows:

```json
"fits": {
  "source": "https://example.com/supported-models",
  "yes": ["Model A", "Series B*"],
  "no": ["Model C"],
  "firmware": { "Model D": "2.8.0" },
  "about": { "en": "Which models work, in one sentence.", "fr": "Quels modèles conviennent, en une phrase." }
}
```

- Write each model as Home Assistant shows it on the page of the device. Case, spaces and dashes do not matter. `*` is for "and everything that starts like this".
- `no` hides the solution from the people who have this model. Only use it when the source says that it does not work. A model that is not listed is shown as "to check".
- `firmware` is the first version that works.

If it only suits some of the devices of one brand, use `only` in that integration: `"only": { "matter": ["heating"] }`. In the same way, `note_roles` limits a `note` to some kinds of devices. When the entities mislead about what a device is, `models` corrects it: a heat pump that cools looks like an air conditioner, but its adapter tells them apart.

The kinds of devices are under `roles`. Each one lists the entities it is recognised by, and what can replace any device of that kind.

You do not need to add a brand whose local integration comes with Home Assistant: its catalog is enough.

If you do not speak French, write the English text twice and say so in the pull request.

An alternative must:

- work without the vendor's cloud once it is set up,
- be maintained, or be clearly marked as no longer so in `limits`,
- be open source, or part of Home Assistant,
- be one you have used, or that you can document with a source.

## Correct how a device is classified

Please do not fix your own home only. Find the rule that also works for the next person, in this order:

| In `knowledge.json` | Use it when |
| --- | --- |
| `corrections` | an integration declares the wrong `iot_class`, or none. Fix it at the source too if you can. |
| `entry_rules` | an integration offers both a local and a cloud mode, and its settings say which one is used |
| `bridges` | devices come through MQTT, HomeKit or an app. Rules are tried in order, and the first match wins. |
| `watchers` | an integration sees devices on the network without controlling them, such as a router |

Add a test to `tests/test_paths.py`, if possible with another brand than the one you own.

To look for gaps by popularity, run this where Home Assistant is installed:

```bash
python scripts/coverage.py
```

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
