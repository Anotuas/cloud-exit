# Security

## What Cloud Exit can and cannot do

Like every custom integration, Cloud Exit runs inside Home Assistant. It is written to need as little trust as possible.

| Promise | How it is kept |
| --- | --- |
| No network request | The code imports no network library. The panel talks to Home Assistant's own connection only. |
| Nothing changed without your confirmation | One module can write, [`swap.py`](custom_components/cloud_exit/swap.py), and only when an administrator confirms a hand-over. See below. Otherwise, the panel saves one thing, the steps you set aside, in your own Home Assistant profile. |
| Nothing deleted | The code never removes a device, an entity or an automation. It registers no action either, so no automation can start a hand-over. |
| No install on its own | Buttons open Home Assistant's own install and setup pages, which ask for confirmation. |
| No third-party code | `requirements` is empty, and the panel is one readable file without a build step. |
| Administrators only | The panel and each of its WebSocket commands require an administrator. |
| No secret exposed | From the settings of other integrations, it reads only the fields named in `entry_rules`, to tell a local connection from a cloud one. They never leave the server. |
| No injection | Every value is written as text, never as HTML. Links must be `https`, which is checked when the file is loaded. |

`tests/test_security.py` fails if a change breaks one of the promises about the code.

### What a hand-over writes

- In the entity registry: the IDs of the two entities, and for the local one its name, icon, room, labels, aliases and voice assistants. The cloud one is hidden from rooms and voice assistants.
- In the device registry: the name and the room of the local device.
- In `.storage/cloud_exit.swaps`: what was there before, to be able to undo. This file is written first, and deleted with Cloud Exit.

It only accepts lights and outlets. The server checks everything again when you confirm, whatever the panel says, and one problem is enough to refuse. It edits no automation, script, scene or dashboard: they keep the same entity ID.

### What it reads, and what others can see

To build the plan, it also reads the names of the devices that Home Assistant has found on your network. It looks for none itself.

Links to a shop only open when you click them. They hold general words such as "Zigbee motion sensor", never the name of a device, and do not tell the shop which page you came from.

What others can see:

- Every Home Assistant user can read the three sensors. They hold figures only.
- The panel's script is served without authentication, as for every panel. It holds no data, but shows that Cloud Exit is installed.
- Diagnostics hold figures and integration names, without device, area or automation names, and without models.

## Alternatives

Cloud Exit links to projects maintained by other people. They are checked for existence, activity and local operation, but their code is not audited. Review a project before you install it.

## Report a vulnerability

Please use [private vulnerability reporting](https://github.com/Anotuas/cloud-exit/security/advisories/new) rather than a public issue.
