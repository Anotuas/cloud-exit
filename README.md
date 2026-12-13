# Cloud Exit (beta)

> [!NOTE]
> **Cloud Exit is in beta.** It is tested with automated tests and on a Home Assistant with made-up devices, not yet on many real homes. Expect some devices to be counted the wrong way, and changes between versions. It changes nothing without your confirmation. Please [report what looks wrong](https://github.com/Anotuas/cloud-exit/issues/new?template=bug.yml).

**What is left of your smart home when the cloud goes away, and what can you use instead?**

Cloud Exit is a Home Assistant integration. It finds the devices and automations that rely on a vendor's cloud, then gives you a plan to bring them home, one step at a time.

![A building where each window is a device. Without the internet, some windows are dark. A slider shows which ones come back on as the plan moves forward.](docs/panel.png)

- **See what goes dark.** Without the internet, which devices still answer, room by room?
- **Follow a plan.** Each step says which devices to move, to what, what to do, what to get first and the score you reach. The steps that bring the most for the least effort come first.
- **Start with what you have.** The plan takes into account your Zigbee, Z-Wave or Bluetooth adapters, the integrations you already use, and the devices that Home Assistant has already found on your network.
- **Know if it suits your model.** When a project publishes the models or the firmware it works with, Cloud Exit compares them with yours. What does not suit is left out, and the plan says why.
- **Know what to buy, if anything.** The plan lists the hardware it needs, with the words to search for and what to check before you pay. The words suit your home: a Zigbee sensor if you have a Zigbee adapter.
- **Keep your automations.** Once a light or an outlet also works locally, one button puts it in the place of its cloud version. Automations, scenes and dashboards follow as they are, and another button goes back. For other devices, each step lists the entity IDs to carry over.
- **Decide for yourself.** Some things are fine in the cloud. Set a step aside, and the plan adapts.
- **See shutdowns coming.** Cloud Exit warns you when a vendor has announced the end of a service you use.
- **Follow your progress.** Three sensors for your dashboards: independence score, devices and automations relying on the cloud.

![A step of the plan: what to do, the button to install the local integration, and the entity IDs to keep](docs/plan.png)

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
- It **changes nothing without your confirmation**. Only the hand-over does, for the lights and outlets that you choose, after a list of what will change. It deletes nothing, and can be undone.
- It **installs nothing itself**. Its buttons open Home Assistant's own pages, which ask for your confirmation.
- It has **no third-party dependency**, and no password or key to enter.
- Device names are shown to **administrators only**. Sensors and diagnostics hold figures and integration names.

Automated tests guard these promises. [SECURITY.md](SECURITY.md) has the details.

## Handing over to the local version

When a light or an outlet exists twice, once by the cloud and once locally, the panel offers to exchange them. It pairs them by serial number or address when both integrations give it, then by name. You can also choose yourself, for example after replacing the hardware.

The local entity takes the entity ID, the name, the room, the labels and the voice assistant settings of the cloud one, which is renamed with `_cloud` and hidden. If anything fails on the way, everything goes back as it was.

Cloud Exit refuses, and says why, when something would stop working: an automation that targets the device itself, a helper that would stay with the cloud version, or a local entity that is already used elsewhere.

Good to know:

- Only the light or the outlet is exchanged. The power measured by an outlet, for example, still comes from the cloud.
- An automation that waits for the device to turn on or off may run once during the exchange.
- The history stays with the version that recorded it.
- In Apple Home, the device looks new: put it back in its room.
- It cannot read your dashboards. If one already shows the local entity, update that card.
- To finish, delete the cloud version in its integration. There is no way back after that, nor after removing Cloud Exit.

Locks, alarms, covers and heating are left out for now: a mistake would cost more.

## Where the plan comes from

No rule is written for a given home. For each device that relies on a cloud, Cloud Exit looks for a local way in this order:

1. **What people know.** A [list](custom_components/cloud_exit/data/knowledge.json) of over 90 integrations and 87 local ways, each with its effort and its limits.
2. **What Home Assistant knows.** Its own catalog tells whether the brand also has a local integration, by network, Bluetooth or infrared, or uses Matter, Zigbee or Z-Wave.
3. **What the device is for.** If nothing else works, a lock can be replaced by a lock that works locally.

Tried on every cloud integration that comes with Home Assistant, this finds a way for 97% of the kinds of devices, replacing the device included. The others are listed as staying in the cloud.

Cloud Exit reads the exact model and firmware that Home Assistant knows, for the device or for the adapter that connects it. So far, 10 solutions have a list to compare with: Daikin, Govee, Somfy and other Overkiz brands, NIBE, Airthings, EcoFlow, Roborock, Ecovacs and LG. For the others, the plan shows your model, to look it up in the guide.

A plan is a starting point, not a promise. The score of each step assumes that your models are compatible when nothing says otherwise, so check the guide of the project before you buy or install anything.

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
- If you add a device a second time through a local integration, it can count twice until you hand over to the local one, or remove the cloud one.
- In automations, it follows scripts, scenes, groups, areas, floors and labels. It does not analyse templates, notifications and other actions called by name.

## Missing an alternative?

Adding one takes a few lines of JSON, no Python: see [CONTRIBUTING.md](CONTRIBUTING.md), or [suggest it in an issue](https://github.com/Anotuas/cloud-exit/issues/new?template=alternative.yml).

Links to a shop are plain searches on the Amazon store of the country set in Home Assistant. Nobody earns a commission, and no brand paid to be here.

Cloud Exit is a community project. It is not affiliated with Home Assistant or with the vendors it mentions. Check the instructions of each project before you change a firmware or open a device.

## License

[MIT](LICENSE)
