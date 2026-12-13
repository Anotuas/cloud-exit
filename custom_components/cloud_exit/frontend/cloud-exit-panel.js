/*
 * Cloud Exit panel.
 *
 * One file, no build step, no dependency and no network request: the report
 * comes from Home Assistant's own connection. Every value is written as text,
 * never as HTML, because device names are free text.
 */

const REPO = "https://github.com/Anotuas/cloud-exit";
const NEW_ISSUE = "https://github.com/Anotuas/cloud-exit/issues/new";

const USER_DATA = "cloud_exit";
const FREE = ["setting", "core", "hacs", "server", "radio"];

const TEXT = {
  en: {
    beta: "Beta",
    loading: "Reading your devices…",
    today: (n, t) => `Without the internet, ${n} of ${t} devices still answer.`,
    after: (k, n, t) => `After step ${k}, ${n} of ${t} would answer without the internet.`,
    finished: (n, t) => (n === t ? `Plan complete: all ${t} devices answer without the internet.` : `Plan complete: ${n} of ${t} devices answer without the internet.`),
    allLocal: "Without the internet, every device still answers.",
    slider: "Move through the plan to see what comes back on",
    stopNow: "Today",
    stopEnd: "Plan complete",
    unknown: (n) => `For ${n} ${n === 1 ? "device" : "devices"}, nothing tells whether the internet is needed, so the score leaves ${n === 1 ? "it" : "them"} out.`,
    silent: (names) => `Not answering right now, internet or not: ${names}.`,
    isSilent: "It does not answer right now.",
    inStep: (n) => `See step ${n} of the plan.`,
    more: (n) => `and ${n} more`,
    plan: "Your plan",
    planSummary: (n, a, b) => `${n} ${n === 1 ? "step" : "steps"} to go from ${a}% to ${b}%, if your models are compatible.`,
    planFree: (n) => (n === 1 ? "One of them needs nothing new." : `${n} of them need nothing new.`),
    planOrder: "Sorted so that each step brings the most for the least effort. Nothing is installed without your confirmation.",
    planEmpty: "No step left in the plan.",
    equipment: "What to get first",
    forSteps: (n) => (n.length === 1 ? `for step ${n[0]}` : `for steps ${n.join(", ")}`),
    twins: "Quick win",
    twinsText: "These devices already work locally, but some automations still use their cloud version. Point them to the local one:",
    route: (n) => `Switch to: ${n}`,
    points: (n) => `+${n} ${n === 1 ? "point" : "points"}`,
    buy: (n) => `needs: ${n}`,
    foundTag: "Already found on your network",
    installedTag: "Already installed here",
    how: "How to do it",
    concerned: "Devices:",
    foundStep: (n) => `Home Assistant has already found ${n} on your network. Open the discovered devices and add it.`,
    foundAction: "See discovered devices",
    entryAction: "Open its settings",
    catalog: {
      network: "Home Assistant also has a local integration for this brand. Check that your model is listed, then add it.",
      bluetooth: "Home Assistant can also reach this brand over Bluetooth. Check that your model is listed, then add it.",
      infrared: "Home Assistant can send this brand the same infrared orders as its remote control. It does not see what is done with the remote.",
      other: "Home Assistant also has a local integration for this brand, with a wired or radio connection. Check that your model is listed and what it takes to connect it.",
    },
    check: "Test it without the internet: unplug the line from your router for a few minutes, but leave the Wi-Fi on, then use each device from Home Assistant.",
    remove: (n) => `Remove these devices from ${n}. Only remove the whole integration once nothing else uses it.`,
    rename: (n) => `Give each new entity the ID of the one it replaces. ${n === 1 ? "The automation that uses it keeps" : `The ${n} automations that use them keep`} working, without any change.`,
    renameSame: (n) => `Check the ${n === 1 ? "automation that uses it" : `${n} automations that use them`}: entities normally stay the same.`,
    byDevice: (n) => `${n} ${n === 1 ? "automation targets" : "automations target"} the device itself instead of an entity. Choose the new device in ${n === 1 ? "it" : "each of them"}.`,
    usedBy: (id, n) => `${id}, used by ${n} ${n === 1 ? "automation" : "automations"}`,
    left: (n) => (n === 0 ? "After this step, no automation relies on the cloud." : `After this step, ${n} ${n === 1 ? "automation still relies" : "automations still rely"} on the cloud.`),
    options: (n) => `Other ways (${n})`,
    keep: "I prefer to keep it in the cloud",
    restore: "Put it back in the plan",
    stays: "What stays in the cloud",
    staysHint: "Your choices, and the devices without any known local way.",
    noRoute: "No local way is known yet.",
    roles: {
      alarm: ["alarm", "alarms"], camera: ["camera or doorbell", "cameras or doorbells"], lock: ["lock", "locks"], vacuum: ["robot vacuum", "robot vacuums"], mower: ["robot mower", "robot mowers"],
      air_conditioner: ["air conditioner", "air conditioners"], heating: ["thermostat", "thermostats"], water_heater: ["water heater", "water heaters"], air_treatment: ["fan or air treatment", "fans or air treatment"],
      garage: ["garage door or gate", "garage doors or gates"], cover: ["cover", "covers"], valve: ["valve", "valves"], media: ["media player", "media players"], light: ["light", "lights"], siren: ["siren", "sirens"],
      smoke: ["smoke or gas detector", "smoke or gas detectors"], leak: ["leak sensor", "leak sensors"], contact: ["door or window sensor", "door or window sensors"], motion: ["motion sensor", "motion sensors"],
      plug: ["plug or switch", "plugs or switches"], energy: ["energy meter", "energy meters"], air_quality: ["air quality monitor", "air quality monitors"], climate_sensor: ["temperature sensor", "temperature sensors"],
      appliance: ["appliance", "appliances"], other: ["device", "devices"],
    },
    failed: "The report could not be built. Check the Home Assistant log, then try again.",
    retry: "Try again",
    empty: "No device found yet. Add your devices to Home Assistant, then come back.",
    automations: (n, t) => `${n} of ${t} automations ${n === 1 ? "relies" : "rely"} on the cloud.`,
    score: (n) => `Independence score: ${n}%`,
    hover: "Point at a window, or tap it, to see the device.",
    reach: { local: "works without the internet", cloud: "relies on the cloud", unknown: "not known whether it needs the internet" },
    via: (d, v, r) => `${d}, through ${v}: ${r}.`,
    noArea: "No room",
    list: "See the list of devices",
    facade: (l, c) => `Façade with one window per device: ${l} stay lit without the internet, ${c} go dark.`,
    nothing: "Nothing in your home relies on a vendor's cloud.",
    devices: (n) => `${n} ${n === 1 ? "device" : "devices"}`,
    effort: { 1: "A setting", 2: "A few steps", 3: "Some tinkering", 4: "Hardware to replace" },
    type: { setting: "Already in Home Assistant", core: "Built into Home Assistant", hacs: "Community integration", server: "Local server", firmware: "Firmware or electronics", radio: "Direct pairing", hardware: "Hardware" },
    good: "Good to know:",
    open: (n) => `Guide: ${n}`,
    setup: (n) => `Set up ${n}`,
    install: (n) => `Install ${n}`,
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
    today: (n, t) => `Sans internet, ${n} ${n <= 1 ? "appareil" : "appareils"} sur ${t} ${n <= 1 ? "répond" : "répondent"} encore.`,
    after: (k, n, t) => `Après l'étape ${k}, ${n} ${n <= 1 ? "appareil" : "appareils"} sur ${t} ${n <= 1 ? "répondrait" : "répondraient"} sans internet.`,
    finished: (n, t) => (n === t ? `Plan terminé\u00a0: les ${t} appareils répondent sans internet.` : `Plan terminé\u00a0: ${n} appareils sur ${t} répondent sans internet.`),
    allLocal: "Sans internet, tous vos appareils répondent encore.",
    slider: "Avancez dans le plan pour voir ce qui se rallume",
    stopNow: "Aujourd'hui",
    stopEnd: "Plan terminé",
    unknown: (n) => `Pour ${n} ${n <= 1 ? "appareil" : "appareils"}, rien n'indique si internet est nécessaire\u00a0: le score n'en tient pas compte.`,
    silent: (names) => `Ne répondent pas en ce moment, avec ou sans internet\u00a0: ${names}.`,
    isSilent: "Il ne répond pas en ce moment.",
    inStep: (n) => `Voir l'étape ${n} du plan.`,
    more: (n) => `et ${n} ${n <= 1 ? "autre" : "autres"}`,
    plan: "Votre plan",
    planSummary: (n, a, b) => `${n} ${n <= 1 ? "étape" : "étapes"} pour passer de ${a} à ${b}\u00a0%, si vos modèles sont compatibles.`,
    planFree: (n) => (n <= 1 ? "L'une d'elles ne demande rien de nouveau." : `${n} d'entre elles ne demandent rien de nouveau.`),
    planOrder: "L'ordre est choisi pour que chaque étape rapporte le plus avec le moins d'effort. Rien n'est installé sans votre confirmation.",
    planEmpty: "Il ne reste aucune étape dans le plan.",
    equipment: "À prévoir d'abord",
    forSteps: (n) => (n.length === 1 ? `pour l'étape ${n[0]}` : `pour les étapes ${n.join(", ")}`),
    twins: "Gain immédiat",
    twinsText: "Ces appareils fonctionnent déjà en local, mais des automatisations utilisent encore leur version cloud. Faites-les pointer vers la version locale\u00a0:",
    route: (n) => `Passer à\u00a0: ${n}`,
    points: (n) => `+${n} ${n <= 1 ? "point" : "points"}`,
    buy: (n) => `à prévoir\u00a0: ${n}`,
    foundTag: "Déjà repéré sur votre réseau",
    installedTag: "Déjà installé chez vous",
    how: "Comment faire",
    concerned: "Appareils\u00a0:",
    foundStep: (n) => `Home Assistant a déjà trouvé ${n} sur votre réseau. Ouvrez les appareils découverts et ajoutez-le.`,
    foundAction: "Voir les appareils découverts",
    entryAction: "Ouvrir ses réglages",
    catalog: {
      network: "Home Assistant a aussi une intégration locale pour cette marque. Vérifiez que votre modèle y figure, puis ajoutez-la.",
      bluetooth: "Home Assistant sait aussi joindre cette marque en Bluetooth. Vérifiez que votre modèle y figure, puis ajoutez l'intégration.",
      infrared: "Home Assistant peut envoyer à cette marque les mêmes ordres infrarouges que sa télécommande. Il ne voit pas ce qui est fait avec la télécommande.",
      other: "Home Assistant a aussi une intégration locale pour cette marque, par câble ou par radio. Vérifiez que votre modèle y figure et ce qu'il faut pour le relier.",
    },
    check: "Testez sans internet\u00a0: débranchez la ligne de votre box quelques minutes, en laissant le Wi-Fi allumé, puis utilisez chaque appareil depuis Home Assistant.",
    remove: (n) => `Retirez ces appareils de ${n}. Ne supprimez l'intégration entière que lorsque plus rien ne l'utilise.`,
    rename: (n) => `Donnez à chaque nouvelle entité l'identifiant de celle qu'elle remplace. ${n <= 1 ? "L'automatisation qui l'utilise continue" : `Les ${n} automatisations qui les utilisent continuent`} de fonctionner, sans rien y changer.`,
    renameSame: (n) => `Vérifiez ${n <= 1 ? "l'automatisation qui l'utilise" : `les ${n} automatisations qui les utilisent`}\u00a0: les entités restent normalement les mêmes.`,
    byDevice: (n) => `${n} ${n <= 1 ? "automatisation vise" : "automatisations visent"} l'appareil lui-même au lieu d'une entité. Choisissez-y le nouvel appareil.`,
    usedBy: (id, n) => `${id}, dans ${n} ${n <= 1 ? "automatisation" : "automatisations"}`,
    left: (n) => (n === 0 ? "Après cette étape, plus aucune automatisation ne dépend du cloud." : `Après cette étape, ${n} ${n <= 1 ? "automatisation dépend" : "automatisations dépendent"} encore du cloud.`),
    options: (n) => `Autres solutions (${n})`,
    keep: "Je préfère le garder dans le cloud",
    restore: "Remettre dans le plan",
    stays: "Ce qui restera dans le cloud",
    staysHint: "Vos choix, et les appareils sans solution locale connue.",
    noRoute: "Aucune solution locale n'est connue à ce jour.",
    roles: {
      alarm: ["alarme", "alarmes"], camera: ["caméra ou sonnette", "caméras ou sonnettes"], lock: ["serrure", "serrures"], vacuum: ["robot aspirateur", "robots aspirateurs"], mower: ["robot tondeuse", "robots tondeuses"],
      air_conditioner: ["climatisation", "climatisations"], heating: ["thermostat", "thermostats"], water_heater: ["chauffe-eau", "chauffe-eau"], air_treatment: ["ventilateur ou traitement d'air", "ventilateurs ou traitements d'air"],
      garage: ["porte de garage ou portail", "portes de garage ou portails"], cover: ["volet ou store", "volets ou stores"], valve: ["vanne", "vannes"], media: ["lecteur multimédia", "lecteurs multimédias"], light: ["lumière", "lumières"], siren: ["sirène", "sirènes"],
      smoke: ["détecteur de fumée ou de gaz", "détecteurs de fumée ou de gaz"], leak: ["détecteur de fuite", "détecteurs de fuite"], contact: ["capteur d'ouverture", "capteurs d'ouverture"], motion: ["détecteur de mouvement", "détecteurs de mouvement"],
      plug: ["prise ou interrupteur", "prises ou interrupteurs"], energy: ["compteur d'énergie", "compteurs d'énergie"], air_quality: ["capteur de qualité d'air", "capteurs de qualité d'air"], climate_sensor: ["capteur de température", "capteurs de température"],
      appliance: ["appareil électroménager", "appareils électroménagers"], other: ["appareil", "appareils"],
    },
    failed: "Le rapport n'a pas pu être établi. Consultez le journal de Home Assistant, puis réessayez.",
    retry: "Réessayer",
    empty: "Aucun appareil pour l'instant. Ajoutez vos appareils à Home Assistant, puis revenez ici.",
    automations: (n, t) => `${n} ${n <= 1 ? "automatisation" : "automatisations"} sur ${t} ${n <= 1 ? "dépend" : "dépendent"} du cloud.`,
    score: (n) => `Score d'indépendance\u00a0: ${n}\u00a0%`,
    hover: "Survolez ou touchez une fenêtre pour voir l'appareil.",
    reach: { local: "fonctionne sans internet", cloud: "dépend du cloud", unknown: "on ne sait pas si internet est nécessaire" },
    via: (d, v, r) => `${d}, par ${v}\u00a0: ${r}.`,
    noArea: "Sans pièce",
    list: "Voir la liste des appareils",
    facade: (l, c) => `Façade avec une fenêtre par appareil\u00a0: sans internet, ${l} restent allumées et ${c} s'éteignent.`,
    nothing: "Rien chez vous ne dépend du cloud d'une marque.",
    devices: (n) => `${n} ${n <= 1 ? "appareil" : "appareils"}`,
    effort: { 1: "Un réglage", 2: "Quelques étapes", 3: "Du bricolage", 4: "Du matériel à remplacer" },
    type: { setting: "Déjà dans Home Assistant", core: "Inclus dans Home Assistant", hacs: "Intégration communautaire", server: "Serveur local", firmware: "Firmware ou électronique", radio: "Association directe", hardware: "Matériel" },
    good: "À savoir\u00a0:",
    open: (n) => `Guide\u00a0: ${n}`,
    setup: (n) => `Configurer ${n}`,
    install: (n) => `Installer ${n}`,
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
.travel { display: block; margin-top: 22px; }
.travel input { width: 100%; height: 32px; margin: 6px 0 0; accent-color: var(--lamp); cursor: pointer; }
.ends { display: flex; justify-content: space-between; gap: 12px; font-size: 14px; color: #b4c1dc; }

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
  transition: transform .45s ease-in-out;
}
.window.dark::after { transform: scaleY(1); }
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

.lead { margin-top: 6px; font-size: 18px; }
.aside { margin-top: 18px; padding: 14px 18px; border-radius: 12px; background: var(--secondary-background-color); }
.aside h3 { margin: 0 0 4px; font-size: 16px; font-weight: 500; }
.aside ul { margin: 4px 0 0; padding-left: 20px; }
.steps { margin: 18px 0 0; padding: 0; list-style: none; background: var(--card-background-color); border-radius: 12px; overflow: hidden; }
.steps > li + li { border-top: 1px solid var(--divider-color); }
.step > summary { display: grid; grid-template-columns: 36px 1fr auto; gap: 2px 16px; padding: 18px 20px; cursor: pointer; list-style: none; }
.step > summary::-webkit-details-marker { display: none; }
.step > summary:focus-visible { outline-offset: -3px; }
.step > summary:hover { background: var(--secondary-background-color); }
.number { display: grid; place-items: center; width: 34px; height: 34px; border-radius: 4px; background: var(--lamp); color: var(--night); font-size: 18px; font-weight: 500; }
.step b { display: block; font-size: 17px; font-weight: 500; line-height: 1.35; }
.step summary p { color: var(--secondary-text-color); }
.step summary .to { color: var(--primary-text-color); }
.tag { color: var(--success-color, #2e7d32); font-weight: 500; }
.gain { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.gain strong { display: block; font-size: 20px; font-weight: 500; line-height: 1.3; }
.gain span { color: var(--secondary-text-color); }
.how { display: inline-flex; align-items: center; gap: 8px; margin-top: 8px; color: var(--primary-color); font-weight: 500; }
.how::after { content: ""; width: 7px; height: 7px; border: solid currentColor; border-width: 0 2px 2px 0; transform: translateY(-2px) rotate(45deg); transition: transform .2s; }
.step[open] .how::after { transform: translateY(2px) rotate(-135deg); }
.body { padding: 0 20px 24px 72px; }
.body > * + * { margin-top: 14px; }
.warning { padding: 12px 16px; border-left: 5px solid var(--warning-color, #ffa600); border-radius: 4px 10px 10px 4px; background: var(--secondary-background-color); }
.todo { margin-bottom: 0; padding-left: 22px; max-width: 72ch; }
.todo > li { padding-left: 6px; }
.todo > li + li { margin-top: 14px; }
.todo p + p { margin-top: 6px; }
.todo .links { margin-top: 10px; }
.ids { margin: 8px 0 0; padding: 10px 14px 10px 30px; max-height: 220px; overflow: auto; border-radius: 8px; background: var(--secondary-background-color); font-size: 14px; }
.ids li, .body li { overflow-wrap: anywhere; }
.body details > summary { cursor: pointer; font-weight: 500; padding: 4px 0; }
.route { padding: 14px 0; }
.route + .route { border-top: 1px solid var(--divider-color); }
.route h4 { margin: 0; font-size: 16px; font-weight: 500; }
.route p + p { margin-top: 4px; }
.stays { margin: 12px 0 0; padding: 0; list-style: none; }
.stays li { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 6px 20px; padding: 12px 0; border-top: 1px solid var(--divider-color); }
.quiet { padding: 8px 0; border: 0; background: none; color: var(--primary-color); font-weight: 500; cursor: pointer; text-align: left; }
.links { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 20px; }
.route .links { margin-top: 10px; }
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
  .building { padding: 12px 14px 10px; }
  .floor { grid-template-columns: 72px 1fr; padding: 5px 0; }
  .window { width: 18px; height: 25px; }
  .windows { gap: 5px; }
  .step > summary { grid-template-columns: 36px 1fr; padding: 16px 14px; }
  .gain { grid-column: 2; text-align: left; margin-top: 4px; }
  .gain strong, .gain span { display: inline; margin-right: 10px; }
  .body { padding: 0 14px 22px; }
}
@media (prefers-reduced-motion: reduce) {
  .window::after, .how::after { transition: none; }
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
    this._keep = [];
    this._stop = 0;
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
      const saved = await this._hass.callWS({ type: "frontend/get_user_data", key: USER_DATA });
      const keep = saved?.value?.keep;
      this._keep = Array.isArray(keep) ? keep.filter((id) => typeof id === "string" && id.length <= 200).slice(0, 200) : [];
    } catch {
      this._keep = [];
    }
    await this._refresh();
  }

  async _refresh() {
    try {
      this._report = await this._hass.callWS({ type: "cloud_exit/report", keep: this._keep });
    } catch {
      this._show(
        h("p", { role: "alert" }, this._t.failed),
        h("p", {}, h("button", { class: "plain", onclick: () => this._load() }, this._t.retry)),
      );
      return;
    }
    this._stop = Math.min(this._stop, this._report.plan.steps.length);
    this._render();
  }

  /* Set a step aside, or put it back. The choice is kept in the user's profile. */
  async _choose(id, keep) {
    this._keep = this._keep.filter((item) => item !== id);
    if (keep) this._keep.push(id);
    try {
      await this._hass.callWS({ type: "frontend/set_user_data", key: USER_DATA, value: { keep: this._keep } });
    } catch {
      // Not saved, but still taken into account until the page is closed.
    }
    await this._refresh();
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
      ...this._plan(report),
      ...this._stays(report),
      ...this._shutdowns(report),
      ...this._automations(report),
      ...this._online(report),
      ...this._share(report),
      h("footer", {}, this._t.footer(this._date(report.knowledge_updated))),
    );
  }

  /* The building: a floor per room, a window per device, lit if it works offline. */
  _home({ counts, devices, score, plan }) {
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
      caption.textContent = [
        t.via(device.name, device.via.join(", "), t.reach[device.reach]),
        device.silent && t.isSilent,
        device.step && t.inStep(device.step),
      ]
        .filter(Boolean)
        .join(" ");
    };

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
              node.device = device;
              return node;
            }),
          ),
        ),
      ),
    );

    const { steps } = plan;
    const title = h("h2", { "aria-live": "polite" });
    const figures = h("div", {});
    const windows = [...building.querySelectorAll(".window")];
    const update = () => {
      const stop = this._stop;
      const step = steps[stop - 1];
      for (const node of windows) {
        const { reach, step: at } = node.device;
        node.classList.toggle("dark", reach === "cloud" && !(at && at <= stop));
      }
      const local = step ? step.local : counts.local;
      if (!counts.cloud) title.textContent = t.allLocal;
      else if (!stop) title.textContent = t.today(local, total);
      else if (stop === steps.length) title.textContent = t.finished(local, total);
      else title.textContent = t.after(stop, local, total);
      figures.replaceChildren(
        ...[
          score !== null && h("p", {}, t.score(step ? step.score : score)),
          counts.automations > 0 && h("p", {}, t.automations(step ? step.automations_left : counts.automations_cloud, counts.automations)),
        ].filter(Boolean),
      );
    };
    const slider = h("input", { type: "range", min: 0, max: steps.length, step: 1 });
    slider.value = String(this._stop);
    slider.addEventListener("input", () => {
      this._stop = Number(slider.value);
      update();
    });

    // The only motion on this page: the lights go out, as they would at home.
    if (this._seen) update();
    else {
      this._seen = true;
      title.textContent = t.today(counts.local, total);
      setTimeout(update, 500);
    }

    const silent = devices.filter((device) => device.silent).map((device) => device.name);
    const shown = silent.slice(0, 6);
    if (silent.length > shown.length) shown.push(t.more(silent.length - shown.length));

    return h(
      "section",
      { class: "home" },
      h(
        "div",
        {},
        title,
        figures,
        steps.length > 0 &&
          h("label", { class: "travel" }, h("span", {}, t.slider), slider, h("span", { class: "ends" }, h("span", {}, t.stopNow), h("span", {}, t.stopEnd))),
        counts.unknown > 0 && h("p", { class: "hint" }, t.unknown(counts.unknown)),
        silent.length > 0 && h("p", { class: "hint" }, t.silent(shown.join(", "))),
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

  _plan({ plan, score, counts }) {
    const t = this._t;
    if (!counts.cloud) return [h("h2", {}, t.plan), h("p", { class: "hint" }, t.nothing)];
    const { steps, equipment, twins } = plan;
    if (!steps.length) return [h("h2", {}, t.plan), h("p", { class: "hint" }, t.planEmpty)];
    const toBuy = new Set(equipment.filter((item) => item.buy).map((item) => item.id));
    const free = steps.filter(({ route }) => FREE.includes(route.type) && !route.missing.some((id) => toBuy.has(id))).length;
    let before = score;
    return [
      h("h2", {}, t.plan),
      h("p", { class: "lead" }, [t.planSummary(steps.length, score, plan.score), free > 0 && t.planFree(free)].filter(Boolean).join(" ")),
      h("p", { class: "hint" }, t.planOrder),
      twins.length > 0 &&
        h("div", { class: "aside" }, h("h3", {}, t.twins), h("p", {}, t.twinsText), h("ul", {}, twins.map((item) => h("li", {}, t.usedBy(item.name, item.automations))))),
      equipment.length > 0 &&
        h(
          "div",
          { class: "aside" },
          h("h3", {}, t.equipment),
          h("ul", {}, equipment.map((item) => h("li", {}, link(item.url, this._local(item.name)), `, ${t.forSteps(item.steps)}. ${this._local(item.text)}`))),
        ),
      h(
        "ol",
        { class: "steps" },
        steps.map((step, index) => {
          const node = h("li", {}, this._step(step, index + 1, step.score - before, equipment));
          before = step.score;
          return node;
        }),
      ),
    ].filter(Boolean);
  }

  _what({ integration, roles }) {
    const t = this._t;
    const list = roles.map(({ id, count }) => `${count} ${(t.roles[id] || t.roles.other)[count > 1 ? 1 : 0]}`);
    return `${integration}\u00a0: ${list.join(", ")}`.replace("\u00a0:", t === TEXT.fr ? "\u00a0:" : ":");
  }

  _step(step, number, points, equipment) {
    const t = this._t;
    const { route } = step;
    const name = this._local(route.name);
    const needs = equipment.filter((item) => route.missing.includes(item.id));
    const effort = [t.effort[route.effort], needs.length > 0 && t.buy(needs.map((item) => this._local(item.name)).join(", "))];
    return h(
      "details",
      { class: "step", open: number === 1 },
      h(
        "summary",
        {},
        h("span", { class: "number" }, String(number)),
        h(
          "div",
          {},
          h("b", {}, this._what(step)),
          h("p", { class: "to" }, t.route(name)),
          h("p", {}, effort.filter(Boolean).join(", ")),
          route.found.length > 0 && h("p", { class: "tag" }, t.foundTag),
          route.installed && h("p", { class: "tag" }, t.installedTag),
          h("span", { class: "how" }, t.how),
        ),
        h("div", { class: "gain" }, h("strong", {}, `${step.score}\u00a0%`.replace("\u00a0%", t === TEXT.fr ? "\u00a0%" : "%")), points > 0 && h("span", {}, t.points(points))),
      ),
      h(
        "div",
        { class: "body" },
        h("p", {}, `${t.concerned} ${step.devices.join(", ")}.`),
        step.note && h("p", { class: "hint" }, this._local(step.note)),
        route.warning && h("p", { class: "warning" }, this._local(route.warning)),
        h("ol", { class: "todo" }, this._todo(step, name, needs).map((item) => h("li", {}, item))),
        h("p", {}, t.left(step.automations_left)),
        step.options.length > 0 && h("details", {}, h("summary", {}, t.options(step.options.length)), step.options.map((option) => this._route(option))),
        h("button", { class: "quiet", onclick: () => this._choose(step.id, true) }, t.keep),
      ),
    );
  }

  /* The same path for every brand: prepare, connect, test, replace, carry over. */
  _todo(step, name, needs) {
    const t = this._t;
    const { route } = step;
    const todo = needs.map((item) => [h("p", {}, this._local(item.text)), h("p", { class: "links" }, link(item.url, t.open(this._local(item.name))))]);
    todo.push([
      route.found.length > 0 && h("p", {}, t.foundStep([...new Set(route.found.map((found) => found || name))].join(", "))),
      h("p", {}, this._setup(route)),
      route.limits && h("p", { class: "hint" }, `${t.good} ${this._local(route.limits)}`),
      h("p", { class: "links" }, this._action(route, name), link(route.url, t.open(name))),
    ]);
    todo.push([h("p", {}, t.check)]);
    if (!route.same) todo.push([h("p", {}, t.remove(step.integration))]);
    const { entities } = step;
    const count = step.automations - step.automations_by_device;
    if (entities.length) {
      todo.push([
        h("p", {}, route.same ? t.renameSame(step.automations) : t.rename(Math.max(count, 1))),
        h("ul", { class: "ids" }, entities.map((item) => h("li", {}, t.usedBy(item.entity_id, item.automations)))),
      ]);
    }
    if (step.automations_by_device && !route.same) todo.push([h("p", {}, t.byDevice(step.automations_by_device))]);
    return todo.map((item) => item.filter(Boolean));
  }

  _setup(route) {
    if (route.setup) return this._local(route.setup);
    return this._t.catalog[route.connection] || this._t.catalog.other;
  }

  _route(route) {
    const t = this._t;
    const name = this._local(route.name);
    return h(
      "article",
      { class: "route" },
      h("h4", {}, name),
      h("p", { class: "hint" }, `${t.type[route.type]}. ${t.effort[route.effort]}.`),
      route.found.length > 0 && h("p", { class: "tag" }, t.foundTag),
      h("p", {}, this._setup(route)),
      route.warning && h("p", { class: "warning" }, this._local(route.warning)),
      route.limits && h("p", { class: "hint" }, `${t.good} ${this._local(route.limits)}`),
      h("p", { class: "links" }, this._action(route, name), link(route.url, t.open(name))),
    );
  }

  _stays({ plan }) {
    const t = this._t;
    const { kept, stuck } = plan;
    if (!kept.length && !stuck.length) return [];
    return [
      h("h2", {}, t.stays),
      h("p", { class: "hint" }, t.staysHint),
      h(
        "ul",
        { class: "stays" },
        kept.map((step) =>
          h(
            "li",
            {},
            h("div", {}, h("p", {}, this._what(step)), h("p", { class: "hint" }, step.devices.join(", "))),
            h("button", { class: "quiet", onclick: () => this._choose(step.id, false) }, t.restore),
          ),
        ),
        stuck.map((item) =>
          h(
            "li",
            {},
            h("div", {}, h("p", {}, `${item.name} (${item.integration})`), h("p", { class: "hint" }, item.note ? this._local(item.note) : t.noRoute)),
            link(`${NEW_ISSUE}?${new URLSearchParams({ template: "alternative.yml", title: t.issueTitle(item.domain), integration: item.domain })}`, t.suggest),
          ),
        ),
      ),
    ];
  }

  /* Open Home Assistant's own page for the next step. It asks for confirmation. */
  _action({ action, found }, name) {
    if (found.length) return h("a", { class: "plain", href: "/config/integrations/dashboard" }, this._t.foundAction);
    if (action?.type === "entry") {
      const href = `/config/integrations/integration/${encodeURIComponent(action.domain)}`;
      return h("a", { class: "plain", href }, this._t.entryAction);
    }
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
