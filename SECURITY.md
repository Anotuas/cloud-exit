# Security

## What Cloud Exit can and cannot do

Like every custom integration, Cloud Exit runs inside Home Assistant. It is written to need as little trust as possible.

| Promise | How it is kept |
| --- | --- |
| No network request | The code imports no network library. The panel talks to Home Assistant's own connection only. |
| Nothing changed in your home | It reads the registries and registers no action. The panel saves one thing, the steps you set aside, in your own Home Assistant profile. |
| No install on its own | Buttons open Home Assistant's own install and setup pages, which ask for confirmation. |
| No third-party code | `requirements` is empty, and the panel is one readable file without a build step. |
| Administrators only | The panel and its WebSocket command both require an administrator. |
| No secret exposed | From the settings of other integrations, it reads only the fields named in `entry_rules`, to tell a local connection from a cloud one. They never leave the server. |
| No injection | Every value is written as text, never as HTML. Links must be `https`, which is checked when the file is loaded. |

`tests/test_security.py` fails if a change breaks one of the promises about the code.

To build the plan, it also reads the names of the devices that Home Assistant has found on your network. It looks for none itself.

What others can see:

- Every Home Assistant user can read the three sensors. They hold figures only.
- The panel's script is served without authentication, as for every panel. It holds no data, but shows that Cloud Exit is installed.
- Diagnostics hold figures and integration names, without device, area or automation names.

## Alternatives

Cloud Exit links to projects maintained by other people. They are checked for existence, activity and local operation, but their code is not audited. Review a project before you install it.

## Report a vulnerability

Please use [private vulnerability reporting](https://github.com/Anotuas/cloud-exit/security/advisories/new) rather than a public issue.
