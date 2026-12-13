/*
 * Cloud Exit panel.
 *
 * One file, no build step, no dependency and no network request: the report
 * comes from Home Assistant's own connection. Every value is written as text,
 * never as HTML, because device names are free text.
 */

const REPO = "https://github.com/Anotuas/cloud-exit";
const NEW_ISSUE = "https://github.com/Anotuas/cloud-exit/issues/new";

const TEXT = {
  en: {
    beta: "Beta",
    loading: "Reading your devices…",
    failed: "The report could not be built. Check the Home Assistant log, then try again.",
    retry: "Try again",
    empty: "No device found yet. Add your devices to Home Assistant, then come back.",
    online: (n) => `The internet is on and your ${n} ${n === 1 ? "device answers" : "devices answer"}.`,
    offline: (n, t) => `Without the internet, ${n} of ${t} devices still answer.`,
    allLocal: "Without the internet, every device still answers.",
    switch: "Cut the internet",
    switchHint: "A simulation. Nothing changes in your home.",
    automations: (n, t) => `${n} of ${t} automations rely on the cloud.`,
    unknown: (n) => `For ${n} ${n === 1 ? "device" : "devices"}, nothing tells whether the internet is needed, so the score leaves ${n === 1 ? "it" : "them"} out.`,
    score: (n) => `Independence score: ${n}%`,
    hover: "Point at a window, or tap it, to see the device.",
    reach: { local: "works without the internet", cloud: "relies on the cloud", unknown: "not known whether it needs the internet" },
    via: (d, v, r) => `${d}, through ${v}: ${r}.`,
    noArea: "No room",
    list: "See the list of devices",
    facade: (l, c) => `Façade with one window per device: ${l} stay lit without the internet, ${c} go dark.`,
    start: "Where to start",
    startHint: "Sorted by what you gain for the effort. Nothing is installed without your confirmation.",
    nothing: "Nothing in your home relies on a vendor's cloud.",
    devices: (n) => `${n} ${n === 1 ? "device" : "devices"}`,
    autos: (n) => `${n} ${n === 1 ? "automation" : "automations"}`,
    gain: (n) => `up to +${n} ${n === 1 ? "point" : "points"}`,
    best: (n) => `Easiest route: ${n}`,
    effort: { 1: "A setting", 2: "A few steps", 3: "Some tinkering", 4: "Hardware to replace" },
    type: { core: "Built into Home Assistant", hacs: "Community integration", server: "Local server", firmware: "Firmware or electronics", radio: "Direct pairing", hardware: "Hardware" },
    installed: "Already installed here",
    ready: (n) => `You already have ${n}`,
    missing: (n) => `You will need ${n}`,
    needs: { bluetooth: "Bluetooth", esphome: "ESPHome", matter: "Matter", mqtt: "an MQTT broker", zigbee: "Zigbee", zwave: "Z-Wave" },
    good: "Good to know:",
    open: (n) => `Guide: ${n}`,
    setup: (n) => `Set up ${n}`,
    install: (n) => `Install ${n}`,
    none: "No local alternative is listed yet.",
    suggest: "Suggest one on GitHub",
    issueTitle: (d) => `Alternative for ${d}`,
    shutdowns: "Announced shutdowns",
    source: "Read the source",
    affected: (n) => `${n} ${n === 1 ? "device" : "devices"} concerned`,
    autoTitle: "Automations",
    autoHint: "Templates, notifications and other actions called by name are not analysed.",
    status: {
      cloud: "Rely on the cloud",
      maybe: "Target a room with cloud devices",
      online: "Use an online service",
      local: "No cloud dependency found",
    },
    onlineTitle: "Online by nature",
    onlineHint: "Weather, streaming, cars: these need the internet whatever you do, so they do not count in the score.",
    share: "Share your score",
    shareHint: "Figures only: no name, no brand, no address.",
    shareText: (s, l, t) => `My Home Assistant is ${s}% cloud-independent: ${l} of ${t} devices still work without the internet. Measured with Cloud Exit: ${REPO}`,
    copy: "Copy the text",
    copied: "Text copied",
    copyManual: "Press Ctrl+C or ⌘C to copy",
    footer: (d) => `Alternatives checked on ${d}. This page sends nothing outside your Home Assistant.`,
  },
  fr: {
    beta: "Bêta",
    loading: "Lecture de vos appareils…",
    failed: "Le rapport n'a pas pu être établi. Consultez le journal de Home Assistant, puis réessayez.",
    retry: "Réessayer",
    empty: "Aucun appareil pour l'instant. Ajoutez vos appareils à Home Assistant, puis revenez ici.",
    online: (n) => (n <= 1 ? "Internet fonctionne et votre appareil répond." : `Internet fonctionne et vos ${n} appareils répondent.`),
    offline: (n, t) => `Sans internet, ${n} ${n <= 1 ? "appareil" : "appareils"} sur ${t} ${n <= 1 ? "répond" : "répondent"} encore.`,
    allLocal: "Sans internet, tous vos appareils répondent encore.",
    switch: "Couper internet",
    switchHint: "C'est une simulation, rien ne change chez vous.",
    automations: (n, t) => `${n} ${n <= 1 ? "automatisation" : "automatisations"} sur ${t} ${n <= 1 ? "dépend" : "dépendent"} du cloud.`,
    unknown: (n) => `Pour ${n} ${n <= 1 ? "appareil" : "appareils"}, rien n'indique si internet est nécessaire\u00a0: le score n'en tient pas compte.`,
    score: (n) => `Score d'indépendance\u00a0: ${n}\u00a0%`,
    hover: "Survolez ou touchez une fenêtre pour voir l'appareil.",
    reach: { local: "fonctionne sans internet", cloud: "dépend du cloud", unknown: "on ne sait pas si internet est nécessaire" },
    via: (d, v, r) => `${d}, par ${v}\u00a0: ${r}.`,
    noArea: "Sans pièce",
    list: "Voir la liste des appareils",
    facade: (l, c) => `Façade avec une fenêtre par appareil\u00a0: sans internet, ${l} restent allumées et ${c} s'éteignent.`,
    start: "Par où commencer",
    startHint: "Classé selon le gain obtenu pour l'effort demandé. Rien n'est installé sans votre confirmation.",
    nothing: "Rien chez vous ne dépend du cloud d'une marque.",
    devices: (n) => `${n} ${n <= 1 ? "appareil" : "appareils"}`,
    autos: (n) => `${n} ${n <= 1 ? "automatisation" : "automatisations"}`,
    gain: (n) => `jusqu'à +${n} ${n <= 1 ? "point" : "points"}`,
    best: (n) => `Piste la plus simple\u00a0: ${n}`,
    effort: { 1: "Un réglage", 2: "Quelques étapes", 3: "Du bricolage", 4: "Du matériel à remplacer" },
    type: { core: "Inclus dans Home Assistant", hacs: "Intégration communautaire", server: "Serveur local", firmware: "Firmware ou électronique", radio: "Association directe", hardware: "Matériel" },
    installed: "Déjà installé chez vous",
    ready: (n) => `Vous avez déjà ${n}`,
    missing: (n) => `Il vous faudra ${n}`,
    needs: { bluetooth: "le Bluetooth", esphome: "ESPHome", matter: "Matter", mqtt: "un serveur MQTT", zigbee: "le Zigbee", zwave: "le Z-Wave" },
    good: "À savoir\u00a0:",
    open: (n) => `Guide\u00a0: ${n}`,
    setup: (n) => `Configurer ${n}`,
    install: (n) => `Installer ${n}`,
    none: "Aucune alternative locale n'est encore répertoriée.",
    suggest: "En proposer une sur GitHub",
    issueTitle: (d) => `Alternative for ${d}`,
    shutdowns: "Arrêts de service annoncés",
    source: "Lire la source",
    affected: (n) => (n <= 1 ? "1 appareil concerné" : `${n} appareils concernés`),
    autoTitle: "Automatisations",
    autoHint: "Les modèles (templates), les notifications et les autres actions appelées par leur nom ne sont pas analysés.",
    status: {
      cloud: "Dépendent du cloud",
      maybe: "Ciblent une pièce qui contient des appareils cloud",
      online: "Utilisent un service en ligne",
      local: "Aucune dépendance au cloud repérée",
    },
    onlineTitle: "En ligne par nature",
    onlineHint: "Météo, streaming, voitures\u00a0: ces services ont besoin d'internet quoi que vous fassiez. Ils ne comptent pas dans le score.",
    share: "Partager votre score",
    shareHint: "Des chiffres uniquement\u00a0: aucun nom, aucune marque, aucune adresse.",
    shareText: (s, l, t) => `Mon Home Assistant est indépendant du cloud à ${s}\u00a0%\u00a0: ${l} appareils sur ${t} fonctionnent encore sans internet. Mesuré avec Cloud Exit\u00a0: ${REPO}`,
    copy: "Copier le texte",
    copied: "Texte copié",
    copyManual: "Appuyez sur Ctrl+C ou ⌘C pour copier",
    footer: (d) => `Alternatives vérifiées le ${d}. Cette page n'envoie rien hors de votre Home Assistant.`,
  },
};

const STYLE = `
:host {
  --night: #16233f;
  --wall: #24365c;
  --shutter: #33486f;
  --slat: #2a3d62;
  --lamp: #ffc55c;
  --paper: #eef2fa;
  display: block;
  min-height: 100%;
  background: var(--primary-background-color);
  color: var(--primary-text-color);
  font-family: var(--ha-font-family-body, Roboto, "Noto Sans", sans-serif);
  line-height: 1.5;
}
* { box-sizing: border-box; }
header {
  position: sticky; top: 0; z-index: 1;
  display: flex; align-items: center; gap: 4px;
  height: var(--header-height, 56px); padding: 0 12px;
  background: var(--app-header-background-color, var(--primary-color));
  color: var(--app-header-text-color, #fff);
}
header h1 { margin: 0; font-size: 20px; font-weight: 400; }
header span { margin-left: 8px; padding: 0 8px; border: 1px solid; border-radius: 4px; font-size: 14px; }
main { max-width: 1040px; margin: 0 auto; padding: 24px 16px 48px; }
h2 { margin: 40px 0 4px; font-size: 22px; font-weight: 500; line-height: 1.25; }
p { margin: 0; max-width: 70ch; }
.hint { color: var(--secondary-text-color); }
button, summary { font: inherit; }
a { color: var(--primary-color); }
:focus-visible { outline: 3px solid var(--primary-color); outline-offset: 2px; }

.home {
  display: grid; grid-template-columns: minmax(250px, 5fr) 7fr; gap: 32px;
  padding: 32px; border-radius: 20px;
  background: var(--night); color: var(--paper);
}
.home h2 { margin: 0 0 20px; font-size: clamp(24px, 3.4vw, 34px); line-height: 1.18; text-wrap: balance; min-height: 3.54em; }
.home p { margin-top: 10px; }
.home .hint { color: #b4c1dc; }
.home :focus-visible { outline-color: var(--lamp); }
.cut {
  display: inline-flex; align-items: center; gap: 14px;
  padding: 10px 20px 10px 12px; border: 0; border-radius: 999px;
  background: var(--paper); color: var(--night); font-weight: 500; cursor: pointer;
}
.cut i { position: relative; width: 46px; height: 26px; border-radius: 13px; background: #8b99b8; transition: background .2s; }
.cut i::after { content: ""; position: absolute; inset: 3px auto 3px 3px; width: 20px; border-radius: 50%; background: #fff; transition: transform .2s; }
.cut[aria-checked="true"] i { background: #b3402f; }
.cut[aria-checked="true"] i::after { transform: translateX(20px); }

.building { align-self: end; background: var(--wall); border-radius: 6px 6px 0 0; padding: 18px 20px 14px; border-bottom: 6px solid #0e182d; }
.floor { display: grid; grid-template-columns: minmax(64px, 112px) 1fr; gap: 14px; align-items: center; padding: 7px 0; }
.floor span { font-size: 14px; color: #c3cfe6; overflow-wrap: anywhere; line-height: 1.25; }
.windows { display: flex; flex-wrap: wrap; gap: 7px; }
.window {
  position: relative; width: 24px; height: 33px; border-radius: 2px; overflow: hidden;
  background:
    linear-gradient(var(--wall), var(--wall)) 50% 0 / 2px 100% no-repeat,
    linear-gradient(var(--wall), var(--wall)) 0 42% / 100% 2px no-repeat,
    var(--lamp);
}
.dense .window { width: 14px; height: 19px; }
.dense .windows { gap: 5px; }
.window::after {
  content: ""; position: absolute; inset: 0;
  background: repeating-linear-gradient(var(--shutter) 0 3px, var(--slat) 3px 4px);
  transform: scaleY(0); transform-origin: top;
  transition: transform .45s ease-in-out; transition-delay: var(--delay, 0s);
}
.off .window[data-reach="cloud"]::after { transform: scaleY(1); }
.window[data-reach="unknown"] { opacity: .45; }
.window.picked { box-shadow: 0 0 0 2px var(--paper); }
.caption { min-height: 3em; margin-top: 12px; font-size: 14px; }
.home details { margin-top: 18px; }
.home summary { cursor: pointer; color: var(--paper); }
.home ul { margin: 10px 0 0; padding-left: 18px; max-height: 240px; overflow: auto; font-size: 14px; }

.notices { display: grid; gap: 12px; margin-top: 16px; }
.notice { padding: 16px 20px; border-left: 5px solid var(--warning-color, #ffa600); background: var(--card-background-color); border-radius: 4px 12px 12px 4px; }
.notice.past { border-left-color: var(--divider-color); }
.notice h3 { margin: 0 0 4px; font-size: 17px; font-weight: 500; }
.notice time { font-weight: 500; }

.items { margin-top: 16px; background: var(--card-background-color); border-radius: 12px; overflow: hidden; }
.item + .item { border-top: 1px solid var(--divider-color); }
.item > summary { display: grid; grid-template-columns: 1fr auto; gap: 2px 20px; padding: 16px 20px; cursor: pointer; list-style: none; }
.item > summary::-webkit-details-marker { display: none; }
.item > summary:focus-visible { outline-offset: -3px; }
.item b { font-size: 17px; font-weight: 500; }
.item .gain { font-size: 17px; font-weight: 500; text-align: right; font-variant-numeric: tabular-nums; }
.item .best { color: var(--secondary-text-color); }
.item .size { color: var(--secondary-text-color); text-align: right; }
.item[open] > summary { background: var(--secondary-background-color); }
.routes { padding: 4px 20px 20px; }
.routes > p { margin-top: 12px; }
.route { display: grid; grid-template-columns: minmax(130px, 190px) 1fr; gap: 4px 24px; padding: 18px 0; }
.route + .route { border-top: 1px solid var(--divider-color); }
.route h4 { margin: 0; font-size: 16px; font-weight: 500; }
.route p + p { margin-top: 6px; }
.route .have { color: var(--success-color, #2e7d32); font-weight: 500; }
.links { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 20px; }
.route .links { margin-top: 12px; }
.links .plain { text-decoration: none; }

.group { margin-top: 14px; }
.group summary { cursor: pointer; padding: 6px 0; font-weight: 500; }
.group ul { margin: 4px 0 8px; padding-left: 22px; }
.group li { overflow-wrap: anywhere; }
textarea {
  display: block; width: 100%; max-width: 70ch; margin: 14px 0 10px; padding: 12px; min-height: 96px; resize: vertical;
  font: inherit; color: inherit; background: var(--card-background-color);
  border: 1px solid var(--divider-color); border-radius: 8px;
}
.plain { padding: 9px 18px; border: 0; border-radius: 999px; background: var(--primary-color); color: var(--text-primary-color, #fff); font-weight: 500; cursor: pointer; }
footer { margin-top: 44px; color: var(--secondary-text-color); font-size: 14px; }

@media (max-width: 760px) {
  main { padding-top: 12px; }
  .home { grid-template-columns: 1fr; gap: 24px; padding: 22px 18px 18px; }
  .home h2 { min-height: 0; }
  .route { grid-template-columns: 1fr; }
  .item .best, .item .size { grid-column: 1 / -1; text-align: left; }
}
@media (prefers-reduced-motion: reduce) {
  .window::after, .cut i, .cut i::after { transition: none; }
}
`;

/** Create an element. Strings become text nodes, so they cannot inject HTML. */
function h(tag, props, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : String(value));
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

/** Link to another site. Anything that is not https is shown as plain text. */
function link(url, label) {
  if (typeof url !== "string" || !url.startsWith("https://")) return h("span", {}, label);
  return h("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, label);
}

class CloudExitPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._offline = false;
  }

  set hass(hass) {
    const first = !this._hass;
    const language = this._language;
    this._hass = hass;
    this._language = String(hass.locale?.language || hass.language || "en");
    if (this._menu) this._menu.hass = hass;
    if (first) this._load();
    else if (language !== this._language && this._report) this._render();
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menu) this._menu.narrow = narrow;
  }

  get _t() {
    return this._language.toLowerCase().startsWith("fr") ? TEXT.fr : TEXT.en;
  }

  _local(text) {
    if (!text || typeof text === "string") return text || "";
    if (this._t !== TEXT.fr) return text.en;
    return text.fr.replace(/ ([:;?!%»])/g, "\u00a0$1");
  }

  _date(iso) {
    const [year, month, day] = iso.split("-").map(Number);
    const format = new Intl.DateTimeFormat(this._t === TEXT.fr ? "fr" : this._language, {
      dateStyle: "long",
      timeZone: "UTC",
    });
    return format.format(new Date(Date.UTC(year, month - 1, day)));
  }

  async _load() {
    this._show(h("p", { role: "status" }, this._t.loading));
    try {
      this._report = await this._hass.callWS({ type: "cloud_exit/report" });
    } catch {
      this._show(
        h("p", { role: "alert" }, this._t.failed),
        h("p", {}, h("button", { class: "plain", onclick: () => this._load() }, this._t.retry)),
      );
      return;
    }
    this._render();
  }

  _show(...content) {
    const style = document.createElement("style");
    style.textContent = STYLE;
    this._menu = document.createElement("ha-menu-button");
    this._menu.hass = this._hass;
    this._menu.narrow = this._narrow;
    const beta = this.panel?.config?.beta && h("span", {}, this._t.beta);
    this.shadowRoot.replaceChildren(
      style,
      h("header", {}, this._menu, h("h1", {}, "Cloud Exit"), beta),
      h("main", {}, ...content),
    );
  }

  _render() {
    const report = this._report;
    if (!report.devices.length) {
      this._show(h("p", {}, this._t.empty));
      return;
    }
    this._show(
      this._home(report),
      ...this._shutdowns(report),
      ...this._integrations(report),
      ...this._automations(report),
      ...this._online(report),
      ...this._share(report),
      h("footer", {}, this._t.footer(this._date(report.knowledge_updated))),
    );
  }

  /* The building: a floor per room, a window per device. */
  _home({ counts, devices, score }) {
    const t = this._t;
    const total = counts.local + counts.cloud;
    const floors = new Map();
    for (const device of devices) {
      const key = device.area || "";
      if (!floors.has(key)) floors.set(key, []);
      floors.get(key).push(device);
    }
    const names = [...floors.keys()].sort((a, b) => (!a) - (!b) || a.localeCompare(b));

    const caption = h("p", { class: "caption hint" }, t.hover);
    let picked = null;
    const pick = (event) => {
      const node = event.target.closest(".window");
      if (!node) return;
      picked?.classList.remove("picked");
      picked = node;
      node.classList.add("picked");
      const device = node.device;
      caption.textContent = t.via(device.name, device.via.join(", "), t.reach[device.reach]);
    };

    let index = 0;
    const building = h(
      "div",
      { class: devices.length > 90 ? "building dense" : "building", role: "img", "aria-label": t.facade(counts.local, counts.cloud), onpointerover: pick, onclick: pick },
      names.map((name) =>
        h(
          "div",
          { class: "floor" },
          h("span", {}, name || t.noArea),
          h(
            "div",
            { class: "windows" },
            floors.get(name).map((device) => {
              const node = h("div", { class: "window", "data-reach": device.reach });
              node.style.setProperty("--delay", `${Math.min(index++ * 12, 600)}ms`);
              node.device = device;
              return node;
            }),
          ),
        ),
      ),
    );

    const title = h("h2", { "aria-live": "polite" });
    const details = h("div", {});
    const button = h("button", { class: "cut", role: "switch" }, h("i", {}), t.switch);
    const update = () => {
      const off = this._offline;
      button.setAttribute("aria-checked", String(off));
      building.classList.toggle("off", off);
      title.textContent = !off ? t.online(devices.length) : counts.cloud || !total ? t.offline(counts.local, total) : t.allLocal;
      details.replaceChildren(
        ...(off
          ? [
              score === null ? null : h("p", {}, t.score(score)),
              counts.automations ? h("p", {}, t.automations(counts.automations_cloud, counts.automations)) : null,
              counts.unknown ? h("p", { class: "hint" }, t.unknown(counts.unknown)) : null,
            ].filter(Boolean)
          : [h("p", { class: "hint" }, t.switchHint)]),
      );
    };
    button.addEventListener("click", () => {
      this._offline = !this._offline;
      update();
    });
    update();

    return h(
      "section",
      { class: "home" },
      h(
        "div",
        {},
        title,
        button,
        details,
        h(
          "details",
          {},
          h("summary", {}, t.list),
          h("ul", {}, devices.map((d) => h("li", {}, t.via(d.name, d.via.join(", "), t.reach[d.reach])))),
        ),
      ),
      h("div", {}, building, caption),
    );
  }

  _shutdowns({ shutdowns }) {
    const t = this._t;
    if (!shutdowns.length) return [];
    return [
      h("h2", {}, t.shutdowns),
      h(
        "div",
        { class: "notices" },
        shutdowns.map((item) =>
          h(
            "article",
            { class: item.past ? "notice past" : "notice" },
            h("h3", {}, this._local(item.title)),
            h("p", {}, h("time", { datetime: item.date }, this._date(item.date)), `, ${t.affected(item.devices)}.`),
            h("p", {}, this._local(item.text)),
            link(item.source, t.source),
          ),
        ),
      ),
    ];
  }

  _integrations({ integrations }) {
    const t = this._t;
    if (!integrations.length) return [h("h2", {}, t.start), h("p", { class: "hint" }, t.nothing)];
    return [
      h("h2", {}, t.start),
      h("p", { class: "hint" }, t.startHint),
      h("div", { class: "items" }, integrations.map((item) => this._integration(item))),
    ];
  }

  _integration(item) {
    const t = this._t;
    const [best] = item.alternatives;
    const size = [item.devices && t.devices(item.devices), item.automations && t.autos(item.automations)];
    return h(
      "details",
      { class: "item" },
      h(
        "summary",
        {},
        h("b", {}, item.name),
        h("span", { class: "gain" }, item.gain ? t.gain(item.gain) : ""),
        h("span", { class: "best" }, best ? t.best(this._local(best.name)) : t.none),
        h("span", { class: "size" }, size.filter(Boolean).join(", ")),
      ),
      h(
        "div",
        { class: "routes" },
        item.note && h("p", {}, this._local(item.note)),
        item.alternatives.map((alternative) => this._route(alternative)),
        (!item.known || !best) &&
          h("p", {}, link(`${NEW_ISSUE}?${new URLSearchParams({ template: "alternative.yml", title: t.issueTitle(item.domain), integration: item.domain })}`, t.suggest)),
      ),
    );
  }

  _route(route) {
    const t = this._t;
    const name = this._local(route.name);
    const names = (list) => list.map((n) => t.needs[n] || n).join(", ");
    return h(
      "article",
      { class: "route" },
      h("div", {}, h("h4", {}, name), h("p", { class: "hint" }, t.effort[route.effort]), h("p", { class: "hint" }, t.type[route.type])),
      h(
        "div",
        {},
        route.installed && h("p", { class: "have" }, t.installed),
        route.ready.length > 0 && h("p", { class: "have" }, t.ready(names(route.ready))),
        h("p", {}, this._local(route.setup)),
        route.limits && h("p", { class: "hint" }, `${t.good} ${this._local(route.limits)}`),
        route.missing.length > 0 && h("p", { class: "hint" }, t.missing(names(route.missing))),
        h("p", { class: "links" }, this._action(route, name), link(route.url, t.open(name))),
      ),
    );
  }

  /* Open Home Assistant's own page for the next step. It asks for confirmation. */
  _action({ action }, name) {
    if (!action || !this._hass.panels?._my_redirect) return null;
    const open = (redirect, values) => `/_my_redirect/${redirect}?${new URLSearchParams(values)}`;
    if (action.type === "setup") {
      const href = open("config_flow_start", { domain: action.domain });
      return h("a", { class: "plain", href }, this._t.setup(name));
    }
    const [owner, repository] = action.repository.split("/");
    const href = open("hacs_repository", { owner, repository, category: "integration" });
    return h("a", { class: "plain", href }, this._t.install(name));
  }

  _automations({ automations }) {
    const t = this._t;
    if (!automations.length) return [];
    const groups = ["cloud", "maybe", "online", "local"].map((status) => {
      const items = automations.filter((a) => a.status === status);
      return (
        items.length > 0 &&
        h(
          "details",
          { class: "group", open: status === "cloud" && items.length <= 12 },
          h("summary", {}, `${t.status[status]} (${items.length})`),
          h("ul", {}, items.map((a) => h("li", {}, a.name))),
        )
      );
    });
    return [h("h2", {}, t.autoTitle), h("p", { class: "hint" }, t.autoHint), ...groups.filter(Boolean)];
  }

  _online({ online }) {
    const t = this._t;
    if (!online.length) return [];
    return [h("h2", {}, t.onlineTitle), h("p", { class: "hint" }, t.onlineHint), h("p", {}, `${online.join(", ")}.`)];
  }

  _share({ score, counts }) {
    const t = this._t;
    if (score === null) return [];
    const text = h("textarea", { readonly: true, "aria-label": t.share });
    text.value = t.shareText(score, counts.local, counts.local + counts.cloud);
    const button = h("button", { class: "plain" }, t.copy);
    button.addEventListener("click", async () => {
      text.select();
      try {
        // Not available when Home Assistant is opened over plain http.
        await navigator.clipboard.writeText(text.value);
        button.textContent = t.copied;
      } catch {
        button.textContent = t.copyManual;
      }
    });
    return [h("h2", {}, t.share), h("p", { class: "hint" }, t.shareHint), text, button];
  }
}

if (!customElements.get("cloud-exit-panel")) customElements.define("cloud-exit-panel", CloudExitPanel);
