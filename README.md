# Cloud Exit (beta)

> [!NOTE]
> **Cloud Exit is in beta.** It is tested with automated tests and on a Home Assistant with made-up devices, not yet on many real homes. Expect some devices to be counted the wrong way, and changes between versions. It only reads, so it changes nothing in your home. Please [report what looks wrong](https://github.com/Anotuas/cloud-exit/issues/new?template=bug.yml).

**What is left of your smart home when the cloud goes away, and what can you use instead?**

Cloud Exit is a Home Assistant integration. It finds the devices and automations that rely on a vendor's cloud, then shows the local alternatives that exist for them, the easiest first.

![A building where each window is a device. With the internet cut, 19 of 29 windows stay lit.](docs/panel.png)

- **Cut the internet, for pretend.** Flip the switch and see which devices go dark, room by room.
- **Find a way out.** For each cloud integration: local alternatives, the effort they take, their limits, and a button that opens the right install or setup page in Home Assistant.
- **Start where it matters.** Integrations are sorted by what you gain for the effort, and take into account what you already have, such as a Zigbee adapter.
- **See shutdowns coming.** Cloud Exit warns you when a vendor has announced the end of a service you use.
- **Follow your progress.** Three sensors for your dashboards: independence score, devices and automations relying on the cloud.

![Alternatives to the Tuya cloud, with the effort each one takes](docs/alternatives.png)

<!-- ha-marketplace:exclude-start -->
## Install

You need Home Assistant 2026.3 or later. Since 2026.11 the Marketplace is built in. Before that, you need [HACS](https://hacs.xyz).

1. Open Cloud Exit in the Marketplace, then install it:

   [![Open your Home Assistant instance and open Cloud Exit in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Anotuas&repository=cloud-exit&category=integration)

   Cloud Exit is not in the Marketplace catalog yet, so Home Assistant first asks you to connect a GitHub account. You can also install it by hand, see below.

2. Restart Home Assistant if it asks you to.
3. Set it up. There is nothing to fill in:

   [![Open your Home Assistant instance and start setting up Cloud Exit.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=cloud_exit)

To install it by hand, copy `custom_components/cloud_exit` into the `custom_components` folder of your configuration, then restart.
<!-- ha-marketplace:exclude-end -->

**Cloud Exit** then appears in the sidebar, for administrators only. The panel is in English and French.

## Safe by design

- It makes **no network request**. The alternatives come with each release, in a [file you can read](custom_components/cloud_exit/data/knowledge.json).
- It **only reads**. It changes no device, entity or setting, and offers no action.
- It **installs nothing itself**. Its buttons open Home Assistant's own pages, which ask for your confirmation.
- It has **no third-party dependency**, and no password or key to enter.
- Device names are shown to **administrators only**. Sensors and diagnostics hold figures and integration names.

Automated tests guard these promises. [SECURITY.md](SECURITY.md) has the details.

## How the score works

The score is the share of your devices that still answer Home Assistant without the internet.

| | Counted as |
| --- | --- |
| Reached on your network, by radio or by infrared | Local |
| Reached through a vendor's servers | Cloud |
| Reached both ways | Local, since one local path is enough. A router that merely sees the device is not one. |
| Reached through MQTT or HomeKit | Depends on what feeds them: Zigbee2MQTT is local, ring-mqtt is not |
| Weather, streaming, cars and other online services | Not counted |
| Helpers, trackers, updates and software | Not counted |

Cloud Exit relies on what each integration declares, so it works with any integration, custom ones included. Keep these limits in mind:

- It does not test your connection. "Local" means that Home Assistant talks to the device directly. Some of these devices still need the internet for setup, or for features such as maps.
- A bridge does not always say how it reaches a device. When Home Assistant itself only knows a cloud access for that brand, the device is shown as "not known" and left out of the score.
- Apps that only write statistics have no device to show. Cloud Exit knows ha-linky; others may be missing.
- If you add a device a second time through a local integration, it can count twice until you remove the cloud one, because nothing links the two.
- In automations, it follows scripts, scenes, groups, areas, floors and labels. It does not analyse templates, notifications and other actions called by name.

## Missing an alternative?

The list covers 93 integrations. Adding one takes a few lines of JSON, no Python: see [CONTRIBUTING.md](CONTRIBUTING.md), or [suggest it in an issue](https://github.com/Anotuas/cloud-exit/issues/new?template=alternative.yml).

Cloud Exit is a community project. It is not affiliated with Home Assistant or with the vendors it mentions. Check the instructions of each project before you change a firmware or open a device.

## License

[MIT](LICENSE)
