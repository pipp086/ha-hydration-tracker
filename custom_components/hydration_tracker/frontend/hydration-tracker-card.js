/*
 * Hydration Tracker Card – part of the hydration_tracker integration.
 * Shows a person's daily drink log, quick-add buttons, reminder settings and history.
 */
const HT_VERSION = "1.1.0";

const HT_I18N = {
  de: {
    today: "Trinkbilanz heute", goal: "Ziel", reminder: "Erinnerung", every: "alle", off: "aus",
    streak_day: "Tag in Folge", streak_days: "Tage in Folge",
    of: "von", target_now: "Soll bis jetzt", remaining: "Noch offen", last_drink: "Letztes Getränk",
    next_reminder: "Nächste Erinnerung", tomorrow: "morgen", reached: "Tagesziel erreicht",
    on_track: "Gut im Plan", behind: "ml hinter Plan", glass: "Glas", glasses_left: "noch ca. {n} Gläser bis zum Ziel",
    done: "Ziel geschafft", line_hint: "Strich = Soll zur aktuellen Uhrzeit",
    quick: "Schnell eintragen", quick_sub: "Ein Tipp trägt sofort ein", custom: "Individuell",
    amount: "Menge", add: "eintragen", undo: "Rückgängig", undo_confirm: "Nochmal tippen zum Entfernen",
    no_entry: "Noch kein Eintrag heute",
    drunk: "Heute getrunken", drunk_sub: "Protokoll und Aufteilung", entries: "Einträge", entry: "Eintrag",
    total: "Gesamt", water: "Wasser", count: "Getränke", timeline: "Tagesverlauf", split: "Aufteilung",
    log: "Verlauf", nothing: "Noch nichts eingetragen – über die Schnelltasten oder die Push-Nachricht.",
    more: "weitere Einträge", clock: "Uhr",
    settings: "Erinnerung & Ziel", settings_sub: "Push an", no_phone: "Kein Handy eingestellt",
    reminders: "Erinnerungen", window: "Zeitfenster", interval: "Intervall", test: "Test-Erinnerung senden",
    active: "Aktiv", paused: "Pausiert", none: "keine", history: "Letzte 14 Tage", avg: "Ø",
    not_found: "Entität nicht gefunden", hint_off: "Erinnert nur, wenn seit dem Intervall nichts eingetragen wurde.",
    min: "min", ago_min: "vor {n} min", ago_h: "vor {n} h", ago_d: "vor {n} Tagen", now: "gerade eben",
    other: "Sonstiges",
    day_hint: "Tipp auf einen Tag zeigt das Protokoll", day_close: "Schließen", no_details: "Für diesen Tag ist nur die Gesamtmenge gespeichert.", no_data: "Keine Daten für diesen Tag.", loading: "Lade …", today_lbl: "Heute",
  },
  en: {
    today: "Today's hydration", goal: "Goal", reminder: "Reminder", every: "every", off: "off",
    streak_day: "day streak", streak_days: "day streak",
    of: "of", target_now: "Target by now", remaining: "Remaining", last_drink: "Last drink",
    next_reminder: "Next reminder", tomorrow: "tomorrow", reached: "Daily goal reached",
    on_track: "On track", behind: "ml behind", glass: "glass", glasses_left: "about {n} glasses to go",
    done: "Goal reached", line_hint: "Line = target for the current time",
    quick: "Quick log", quick_sub: "One tap logs instantly", custom: "Custom",
    amount: "Amount", add: "log", undo: "Undo", undo_confirm: "Tap again to remove",
    no_entry: "Nothing logged today",
    drunk: "Drunk today", drunk_sub: "Log and breakdown", entries: "entries", entry: "entry",
    total: "Total", water: "Water", count: "Drinks", timeline: "Timeline", split: "Breakdown",
    log: "Log", nothing: "Nothing logged yet – use the quick buttons or the push notification.",
    more: "more entries", clock: "",
    settings: "Reminder & goal", settings_sub: "Push to", no_phone: "No phone configured",
    reminders: "Reminders", window: "Time window", interval: "Interval", test: "Send test reminder",
    active: "Active", paused: "Paused", none: "none", history: "Last 14 days", avg: "avg",
    not_found: "Entity not found", hint_off: "Only reminds when nothing was logged for the interval.",
    min: "min", ago_min: "{n} min ago", ago_h: "{n} h ago", ago_d: "{n} days ago", now: "just now",
    other: "Other",
    day_hint: "Tap a day to see its log", day_close: "Close", no_details: "Only the total is stored for this day.", no_data: "No data for this day.", loading: "Loading …", today_lbl: "Today",
  },
};

const HT_DRINKS = {
  wasser: ["#4fc3f7", "mdi:cup-water"], water: ["#4fc3f7", "mdi:cup-water"],
  sprudel: ["#80d8ff", "mdi:bottle-soda-outline"], "sparkling water": ["#80d8ff", "mdi:bottle-soda-outline"],
  tee: ["#aed581", "mdi:tea-outline"], tea: ["#aed581", "mdi:tea-outline"],
  kaffee: ["#bcaaa4", "mdi:coffee-outline"], coffee: ["#bcaaa4", "mdi:coffee-outline"],
  saftschorle: ["#ffb74d", "mdi:glass-tulip"], schorle: ["#ffb74d", "mdi:glass-tulip"], juice: ["#ffb74d", "mdi:glass-tulip"],
  milch: ["#eceff1", "mdi:cup"], milk: ["#eceff1", "mdi:cup"],
};
const htDrink = (n) => HT_DRINKS[(n || "").toLowerCase()] || ["#ce93d8", "mdi:glass-cocktail"];
const htEsc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

class HydrationTrackerCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement("hydration-tracker-card-editor");
  }

  static getStubConfig(hass) {
    const e = Object.keys(hass.states).find(
      (id) => id.startsWith("sensor.") && hass.states[id].attributes.config_entry_id && "target_now" in hass.states[id].attributes
    );
    return { entity: e || "" };
  }

  setConfig(config) {
    if (!config || !config.entity) throw new Error("entity (Heute getrunken sensor) is required");
    this._config = { accent: "", ...config };
    this._sel = null;
    this._amount = null;
    this._arm = null;
    this._day = null;
    this._dayCache = {};
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._onClick(ev));
    }
    this._render();
  }

  set hass(hass) {
    const prev = this._hass;
    this._hass = hass;
    const keys = this._watched();
    if (!prev || keys.some((k) => prev.states[k] !== hass.states[k]) || prev.language !== hass.language) this._render();
  }

  getCardSize() { return 12; }
  getGridOptions() { return { columns: "full", rows: "auto" }; }

  _watched() {
    const st = this._hass && this._hass.states[this._config.entity];
    const ents = st ? Object.values(st.attributes.entities || {}) : [];
    return [this._config.entity, this._config.person, ...ents].filter(Boolean);
  }

  _t(k, vars) {
    const lang = ((this._hass && this._hass.language) || "en").split("-")[0];
    let s = (HT_I18N[lang] || HT_I18N.en)[k] ?? HT_I18N.en[k] ?? k;
    if (vars) Object.entries(vars).forEach(([a, b]) => { s = s.replace(`{${a}}`, b); });
    return s;
  }

  _ago(iso) {
    const t = new Date(iso);
    if (!iso || isNaN(t)) return "–";
    const m = Math.round((Date.now() - t) / 60000);
    if (m < 1) return this._t("now");
    if (m < 60) return this._t("ago_min", { n: m });
    const h = Math.round(m / 60);
    if (h < 48) return this._t("ago_h", { n: h });
    return this._t("ago_d", { n: Math.round(h / 24) });
  }

  _time(iso) {
    const d = new Date(iso);
    if (!iso || isNaN(d)) return "–";
    const today = new Date();
    const hm = d.toLocaleTimeString(this._hass.language, { hour: "2-digit", minute: "2-digit" });
    return d.toDateString() === today.toDateString() ? hm : `${this._t("tomorrow")} ${hm}`;
  }

  _call(domain, service, data) {
    return this._hass.callService(domain, service, data).catch((e) => console.error("hydration-tracker-card", e));
  }

  _onClick(ev) {
    const el = ev.composedPath().find((n) => n.dataset && n.dataset.act);
    if (!el) return;
    const a = this._attrs;
    const ents = a.entities || {};
    const entry = a.config_entry_id;
    const act = el.dataset.act;
    el.classList.add("hit");
    setTimeout(() => el.classList.remove("hit"), 250);
    if (act === "quick") {
      this._call("hydration_tracker", "add_drink", { config_entry_id: entry, drink: el.dataset.drink, amount: Number(el.dataset.amount) });
    } else if (act === "sel") {
      this._sel = el.dataset.drink; this._render();
    } else if (act === "amt") {
      this._amount = Math.max(50, Math.min(2000, (this._amount || a.glass_size || 250) + Number(el.dataset.step))); this._render();
    } else if (act === "add") {
      this._call("hydration_tracker", "add_drink", { config_entry_id: entry, drink: this._sel || (a.quick_drinks[0] || {}).drink, amount: this._amount || a.glass_size || 250 });
    } else if (act === "undo") {
      if (this._arm !== "undo") { this._arm = "undo"; this._render(); setTimeout(() => { if (this._arm === "undo") { this._arm = null; this._render(); } }, 3000); return; }
      this._arm = null;
      this._call("hydration_tracker", "undo_last", { config_entry_id: entry });
    } else if (act === "toggle" && ents.reminders) {
      this._call("switch", "toggle", { entity_id: ents.reminders });
    } else if (act === "num") {
      const e = ents[el.dataset.key];
      const s = this._hass.states[e];
      if (!s) return;
      const v = Math.max(s.attributes.min, Math.min(s.attributes.max, Number(s.state) + Number(el.dataset.step)));
      this._call("number", "set_value", { entity_id: e, value: v });
    } else if (act === "test") {
      this._call("hydration_tracker", "send_reminder", { config_entry_id: entry });
    } else if (act === "day") {
      this._openDay(this._day === el.dataset.day ? null : el.dataset.day);
    } else if (act === "dayshift") {
      const d = this._parseDay(this._day);
      d.setDate(d.getDate() + Number(el.dataset.step));
      const key = this._dayKey(d);
      if (key > this._dayKey(new Date())) return;
      this._openDay(key);
    } else if (act === "dayclose") {
      this._openDay(null);
    } else if (act === "more") {
      this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: el.dataset.entity } }));
    }
  }

  _dayKey(d) {
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  _parseDay(key) {
    const [y, m, d] = key.split("-").map(Number);
    return new Date(y, m - 1, d);
  }

  _openDay(key) {
    this._day = key;
    this._render();
    if (!key || key === this._dayKey(new Date()) || this._dayCache[key]) return;
    const entry = this._attrs && this._attrs.config_entry_id;
    this._hass
      .callWS({ type: "call_service", domain: "hydration_tracker", service: "get_day", service_data: { config_entry_id: entry, date: key }, return_response: true })
      .then((r) => { this._dayCache[key] = r.response; if (this._day === key) this._render(); })
      .catch((e) => { console.error("hydration-tracker-card", e); this._dayCache[key] = { error: true }; if (this._day === key) this._render(); });
  }

  _hourBars(entries, nowH) {
    const T = (k) => this._t(k);
    const HR = Array.from({ length: 17 }, () => 0);
    entries.forEach((e) => { const h = parseInt(e.time, 10); if (h >= 6 && h <= 22) HR[h - 6] += e.amount; });
    const mx = Math.max(500, ...HR);
    return `<div class="hbw">${HR.map((v, i) => `<div class="hb" title="${i + 6}:00 · ${v} ml"><div class="hbi"><span style="height:${Math.max(v > 0 ? 8 : 3, (v / mx) * 100).toFixed(0)}%;background:${v > 0 ? "linear-gradient(180deg,#80d8ff,#4fc3f7)" : i + 6 <= nowH ? "rgba(255,255,255,.14)" : "rgba(255,255,255,.06)"}"></span></div><em class="${i + 6 === nowH ? "now" : ""}">${i % 2 === 0 ? i + 6 : ""}</em></div>`).join("")}</div>`;
  }

  _split(bd) {
    const sum = Object.values(bd || {}).reduce((x, y) => x + y, 0);
    if (!sum) return "";
    return `<div class="lbl">${this._t("split")}</div><div class="sb">${Object.entries(bd).map(([k, v]) => `<span style="flex:${v};background:${htDrink(k)[0]}"></span>`).join("")}</div><div class="chips" style="margin-top:8px">${Object.entries(bd).map(([k, v]) => `<span class="chip static"><ha-icon icon="${htDrink(k)[1]}" style="color:${htDrink(k)[0]}"></ha-icon>${htEsc(k)} ${v} ml</span>`).join("")}</div>`;
  }

  _rows(entries, limit) {
    const list = entries.slice().reverse();
    const shown = limit ? list.slice(0, limit) : list;
    return shown.map((e) => { const dc = htDrink(e.drink); return `<div class="row"><span><ha-icon icon="${dc[1]}" style="color:${dc[0]}"></ha-icon><span><div class="rn">${htEsc(e.drink)}</div><div class="st">${htEsc(e.time)} ${this._t("clock")}</div></span></span><b>${e.amount} ml</b></div>`; }).join("");
  }

  _dayPane(key, todayData) {
    const T = (k, v) => this._t(k, v);
    const lang = this._hass.language;
    const isToday = key === this._dayKey(new Date());
    const d = isToday ? todayData : this._dayCache[key];
    const label = isToday ? T("today_lbl") : this._parseDay(key).toLocaleDateString(lang, { weekday: "long", day: "2-digit", month: "2-digit" });
    const nav = `<span class="dnav"><i data-act="dayshift" data-step="-1">‹</i><i data-act="dayshift" data-step="1" class="${isToday ? "dis" : ""}">›</i><i data-act="dayclose" title="${T("day_close")}">×</i></span>`;
    let body;
    if (!d) body = `<div class="note">${T("loading")}</div>`;
    else if (d.error || d.total === null || d.total === undefined) body = `<div class="note">${T("no_data")}</div>`;
    else {
      const pct = Math.round((d.total / (d.goal || 1)) * 100);
      const col = d.total >= d.goal ? "#4fc3f7" : d.total >= d.goal * 0.75 ? "#ffd740" : "#ffab40";
      const head = `<div class="dsum"><b style="color:${col}">${d.total} ml</b><span>${T("of")} ${d.goal} ml · ${pct} %${d.detailed ? ` · ${d.entries.length} ${d.entries.length === 1 ? T("entry") : T("entries")}` : ""}</span></div>`;
      body = d.detailed
        ? `${head}<div class="dgrid"><div><div class="lbl">${T("timeline")}</div>${this._hourBars(d.entries, isToday ? new Date().getHours() : 99)}${this._split(d.by_drink)}</div><div><div class="lbl">${T("log")}</div>${this._rows(d.entries) || `<div class="note">${T("nothing")}</div>`}</div></div>`
        : `${head}<div class="note">${T("no_details")}</div>`;
    }
    return `<div class="dpane"><div class="hd"><div class="tt">${htEsc(label)}</div>${nav}</div>${body}</div>`;
  }

  _render() {
    if (!this.shadowRoot || !this._config) return;
    const hass = this._hass;
    if (!hass) return;
    const st = hass.states[this._config.entity];
    if (!st) {
      this.shadowRoot.innerHTML = `<ha-card><div style="padding:16px">${this._t("not_found")}: ${htEsc(this._config.entity)}</div></ha-card>`;
      return;
    }
    const a = (this._attrs = st.attributes);
    const T = (k, v) => this._t(k, v);
    const total = Math.round(Number(st.state) || 0);
    const goal = a.goal || 2000;
    const pct = Math.round((total / goal) * 100);
    const soll = a.target_now || 0;
    const diff = total - soll;
    const ok = pct >= 100;
    const c = ok ? "#69f0ae" : diff >= -150 ? "#64ffda" : diff >= -500 ? "#ffd740" : "#ffab40";
    const pc = this._config.accent || "#82b1ff";
    const ents = a.entities || {};
    const remOn = !!a.reminders_enabled;
    const streak = a.streak || 0;
    const glass = a.glass_size || 250;
    const entries = a.entries || [];
    const quick = a.quick_drinks || [];
    if (!this._sel) this._sel = (quick[0] || {}).drink || T("water");
    if (!this._amount) this._amount = glass;

    // ---------- hero
    const pers = this._config.person && hass.states[this._config.person];
    const pic = pers && pers.attributes.entity_picture;
    const name = a.person || st.attributes.friendly_name;
    const avatar = pic ? `<img class="av" src="${htEsc(pic)}">` : `<div class="av">${htEsc((name || "?")[0])}</div>`;
    const R = 74, C = 2 * Math.PI * R;
    const q = Math.max(0, Math.min(1, total / goal)), sq = Math.max(0, Math.min(1, soll / goal));
    const ma = sq * 2 * Math.PI - Math.PI / 2;
    const ng = Math.min(16, Math.max(1, Math.ceil(goal / glass)));
    const full = Math.floor(total / glass);
    let gl = "";
    for (let i = 0; i < ng; i++) gl += `<ha-icon icon="${i < full ? "mdi:cup-water" : "mdi:cup-outline"}" style="color:${i < full ? "#4fc3f7" : "rgba(255,255,255,.25)"}"></ha-icon>`;
    const msg = ok ? [T("reached"), "mdi:trophy-outline"] : diff >= 0 ? [T("on_track"), "mdi:check-circle-outline"] : [`${Math.abs(diff)} ${T("behind")}`, "mdi:clock-alert-outline"];
    const rest = Math.max(0, goal - total);
    const box = (k, v, col, e) => `<div class="box"${e ? ` data-act="more" data-entity="${e}"` : ""}><div class="k" style="color:${col}">${k}</div><div class="v">${v}</div></div>`;
    const nextTxt = !remOn ? T("off") : a.next_reminder ? this._time(a.next_reminder) : "–";
    const hero = `
      <div class="ph" style="--pc:${pc}">${avatar}
        <div class="pt"><div class="pk">${T("today")}</div><div class="pn">${htEsc(name)}</div>
        <div class="ps">${T("goal")} ${(goal / 1000).toFixed(1)} l · ${T("reminder")} ${remOn ? `${T("every")} ${a.interval} ${T("min")}` : T("off")}${streak ? ` · <b style="color:#ffab40">${streak} ${streak === 1 ? T("streak_day") : T("streak_days")}</b>` : ""}</div></div>
      </div>
      <div class="hero">
        <div class="ring" data-act="more" data-entity="${this._config.entity}"><svg viewBox="0 0 180 180">
          <defs><linearGradient id="htg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4fc3f7"/><stop offset="1" stop-color="${c}"/></linearGradient></defs>
          <circle cx="90" cy="90" r="${R}" class="trk"/>
          <circle cx="90" cy="90" r="${R}" transform="rotate(-90 90 90)" class="val" style="stroke-dasharray:${(q * C).toFixed(1)} ${C.toFixed(1)};filter:drop-shadow(0 0 6px ${c})"/>
          ${!ok && sq > 0 ? `<circle cx="${(90 + R * Math.cos(ma)).toFixed(1)}" cy="${(90 + R * Math.sin(ma)).toFixed(1)}" r="5" class="mk"/>` : ""}
        </svg><div class="rv"><b>${total}<small> ml</small></b><span>${T("of")} ${goal} ml</span><em style="color:${c}">${pct} %</em></div></div>
        <div class="hr">
          <div class="msg" style="color:${c}"><ha-icon icon="${msg[1]}"></ha-icon><span>${msg[0]}</span></div>
          <div class="g4">${box(T("target_now"), `${soll} ml`, "#80d8ff")}${box(T("remaining"), `${rest} ml`, "#b388ff")}${box(T("last_drink"), a.last_drink ? this._ago(a.last_drink) : "–", "#64ffda", ents.last_drink)}${box(T("next_reminder"), nextTxt, remOn ? "#ffd740" : "#9e9e9e", ents.next_reminder)}</div>
          <div class="wv"><span style="width:${(q * 100).toFixed(1)}%;background:linear-gradient(90deg,#4fc3f7,${c})"></span>${sq > 0 && sq < 1 ? `<i style="left:calc(${(sq * 100).toFixed(1)}% - 1px)"></i>` : ""}</div>
          <div class="wl"><span>${htEsc(a.window_start)}</span><span>${T("line_hint")}</span><span>${htEsc(a.window_end)}</span></div>
          <div class="gl">${gl}</div>
          <div class="note">1 ${T("glass")} = ${glass} ml · ${rest > 0 ? T("glasses_left", { n: Math.ceil(rest / glass) }) : T("done")}</div>
        </div>
      </div>`;

    // ---------- quick
    const qa = quick.map((d) => { const dc = htDrink(d.drink); return `<div class="qa" data-act="quick" data-drink="${htEsc(d.drink)}" data-amount="${d.amount}" style="--c:${dc[0]}"><ha-icon icon="${dc[1]}"></ha-icon><b>${htEsc(d.drink)}</b><span>${d.amount} ml</span></div>`; }).join("");
    const names = [...new Set([...quick.map((d) => d.drink), T("other")])];
    const chips = names.map((n) => { const dc = htDrink(n); const on = n === this._sel; return `<span class="chip${on ? " on" : ""}" data-act="sel" data-drink="${htEsc(n)}" style="--c:${dc[0]}"><ha-icon icon="${dc[1]}"></ha-icon>${htEsc(n)}</span>`; }).join("");
    const last = entries.length ? entries[entries.length - 1] : null;
    const quickCard = `<div class="pane"><div class="hd"><div><div class="tt">${T("quick")}</div><div class="st">${T("quick_sub")}</div></div></div>
      <div class="qg">${qa}</div><div class="lbl">${T("custom")}</div><div class="chips">${chips}</div>
      <div class="row"><span><ha-icon icon="mdi:beaker-outline"></ha-icon>${T("amount")}</span><span class="stp"><i data-act="amt" data-step="-50">−</i><b>${this._amount}<small> ml</small></b><i data-act="amt" data-step="50">+</i></span></div>
      <div class="sp"></div>
      <div class="btn ok" data-act="add"><ha-icon icon="mdi:plus-circle-outline"></ha-icon>${this._amount} ml ${htEsc(this._sel)} ${T("add")}</div>
      ${last ? `<div class="btn bad" data-act="undo"><ha-icon icon="mdi:undo-variant"></ha-icon>${this._arm === "undo" ? T("undo_confirm") : `${T("undo")}: ${last.amount} ml ${htEsc(last.drink)} (${htEsc(last.time)})`}</div>` : `<div class="note">${T("no_entry")}</div>`}</div>`;

    // ---------- today
    const nH = new Date().getHours();
    const bd = a.by_drink || {};
    const rows = this._rows(entries, 8);
    const tile = (ic, v, u, k, col) => `<div class="tile"><ha-icon icon="${ic}" style="color:${col}"></ha-icon><div class="v">${v}<small> ${u}</small></div><div class="k" style="color:${col}">${k}</div></div>`;
    const todayCard = `<div class="pane"><div class="hd"><div><div class="tt">${T("drunk")}</div><div class="st">${T("drunk_sub")}</div></div><span class="pill" style="--c:#64ffda">${entries.length} ${entries.length === 1 ? T("entry") : T("entries")}</span></div>
      <div class="g3">${tile("mdi:water", (total / 1000).toFixed(2), "l", T("total"), "#4fc3f7")}${tile("mdi:water-percent", a.water_share ?? "–", "%", T("water"), "#80d8ff")}${tile("mdi:glass-mug-variant", entries.length, "×", T("count"), "#bcaaa4")}</div>
      <div class="lbl">${T("timeline")}</div>${this._hourBars(entries, nH)}${this._split(bd)}
      <div class="lbl">${T("log")}</div>${rows || `<div class="note">${T("nothing")}</div>`}${entries.length > 8 ? `<div class="note">+ ${entries.length - 8} ${T("more")}</div>` : ""}</div>`;

    // ---------- settings
    const numRow = (ic, label, key, step, unit, col) => {
      const s = hass.states[ents[key]];
      return `<div class="row"><span data-act="more" data-entity="${ents[key] || ""}"><ha-icon icon="${ic}" style="color:${col}"></ha-icon>${label}</span><span class="stp"><i data-act="num" data-key="${key}" data-step="-${step}">−</i><b>${s ? Math.round(Number(s.state)) : "–"}<small> ${unit}</small></b><i data-act="num" data-key="${key}" data-step="${step}">+</i></span></div>`;
    };
    const setCard = `<div class="pane"><div class="hd"><div><div class="tt">${T("settings")}</div><div class="st">${a.notify_service ? `${T("settings_sub")} ${htEsc(a.notify_service.replace("notify.", ""))}` : T("no_phone")}</div></div><span class="pill" style="--c:${remOn ? "#69f0ae" : "#9e9e9e"}">${remOn ? T("active") : T("paused")}</span></div>
      <div class="row"><span data-act="more" data-entity="${ents.reminders || ""}"><ha-icon icon="mdi:bell-ring-outline" style="color:${remOn ? "#69f0ae" : "#9e9e9e"}"></ha-icon><span><div class="rn">${T("reminders")}</div><div class="st">${htEsc(a.window_start)} – ${htEsc(a.window_end)}</div></span></span><div class="sw${remOn ? " on" : ""}" data-act="toggle"><i></i></div></div>
      ${numRow("mdi:flag-checkered", T("goal"), "goal", 100, "ml", "#b388ff")}
      ${numRow("mdi:timer-outline", T("interval"), "interval", 15, T("min"), "#ffd740")}
      <div class="kv" data-act="more" data-entity="${ents.window_start || ""}"><span>${T("window")}</span><b>${htEsc(a.window_start)} – ${htEsc(a.window_end)}</b></div>
      <div class="kv"><span>${T("next_reminder")}</span><b>${nextTxt}</b></div>
      <div class="kv"><span>${T("streak_days")}</span><b style="color:${streak ? "#ffab40" : "inherit"}">${streak}</b></div>
      <div class="sp"></div>
      ${a.notify_service ? `<div class="btn" data-act="test"><ha-icon icon="mdi:bell-ring"></ha-icon>${T("test")}</div>` : ""}
      <div class="note">${T("hint_off")}</div></div>`;

    // ---------- history
    const hist = a.history || {};
    const today = new Date();
    const days = [];
    for (let i = 13; i >= 0; i--) {
      const d = new Date(today); d.setDate(d.getDate() - i);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      days.push([d, i === 0 ? total : hist[key], key]);
    }
    const hmx = Math.max(goal * 1.15, ...days.map((x) => x[1] || 0));
    const vals = days.filter((x) => x[1] !== undefined).map((x) => x[1]);
    const avg = vals.length ? Math.round(vals.reduce((x, y) => x + y, 0) / vals.length) : 0;
    const hbars = days.map(([d, v, key], i) => { const has = v !== undefined; const sel = key === this._day; const col = !has ? "rgba(255,255,255,.06)" : v >= goal ? "#4fc3f7" : v >= goal * 0.75 ? "#ffd740" : "#ffab40"; return `<div class="db${sel ? " sel" : ""}" data-act="day" data-day="${key}" title="${d.toLocaleDateString(hass.language)} · ${has ? v + " ml" : "–"}"><div class="dbi"><span style="height:${has ? Math.max(4, (v / hmx) * 100).toFixed(0) : 3}%;background:${col}${i === 13 ? ";opacity:.75" : ""}"></span></div><em>${d.toLocaleDateString(hass.language, { weekday: "narrow" })}</em></div>`; }).join("");
    const histCard = `<div class="pane hist"><div class="hd"><div><div class="tt">${T("history")}</div><div class="st">${T("avg")} ${avg} ml · ${T("goal")} ${goal} ml · ${T("day_hint")}</div></div></div><div class="dbw"><i class="gline" style="bottom:calc(17px + (100% - 17px) * ${(goal / hmx).toFixed(3)})"></i>${days.length ? hbars : ""}</div>${this._day ? this._dayPane(this._day, { total, goal, entries, by_drink: bd, detailed: true }) : ""}</div>`;

    this.shadowRoot.innerHTML = `<style>${HT_CSS}</style><ha-card><div class="wrap">${hero}<div class="cols">${quickCard}${todayCard}${setCard}</div>${histCard}</div></ha-card>`;
  }
}

const HT_CSS = `
:host{--ht-bg:rgba(255,255,255,.05);--ht-br:rgba(255,255,255,.09);--ht-sub:var(--secondary-text-color,rgba(255,255,255,.65));display:block}
ha-card{padding:20px;overflow:hidden;color:var(--primary-text-color)}
.wrap{container-type:inline-size}
ha-icon{--mdc-icon-size:20px;flex:none}
.ph{display:flex;align-items:center;gap:14px;margin-bottom:18px;padding-bottom:16px;border-bottom:1px solid var(--ht-br)}
.av{width:60px;height:60px;border-radius:50%;flex:none;object-fit:cover;box-sizing:border-box;display:flex;align-items:center;justify-content:center;font-size:26px;font-weight:800;color:var(--pc);background:color-mix(in srgb,var(--pc) 22%,transparent);border:3px solid var(--pc);box-shadow:0 0 20px color-mix(in srgb,var(--pc) 55%,transparent)}
.pt{min-width:0;flex:1}.pk{font-size:10px;font-weight:700;letter-spacing:1.6px;text-transform:uppercase;color:var(--pc)}
.pn{font-size:32px;font-weight:800;letter-spacing:-.6px;line-height:1.05;margin-top:2px}
.ps{font-size:12px;color:var(--ht-sub);margin-top:5px}
.hero{display:grid;grid-template-columns:230px minmax(0,1fr);gap:30px;align-items:center}
.ring{position:relative;width:210px;height:210px;margin:0 auto;cursor:pointer}.ring svg{width:100%;height:100%;display:block}
.trk{fill:none;stroke:rgba(255,255,255,.10);stroke-width:14}.val{fill:none;stroke:url(#htg);stroke-width:14;stroke-linecap:round;transition:stroke-dasharray .8s}
.mk{fill:#fff;stroke:rgba(0,0,0,.35);stroke-width:2}
.rv{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
.rv b{font-size:40px;font-weight:800;letter-spacing:-1px;line-height:1}.rv b small{font-size:14px;font-weight:600;opacity:.7}
.rv span{font-size:10px;font-weight:700;letter-spacing:1.4px;text-transform:uppercase;color:var(--ht-sub);margin-top:6px}.rv em{font-style:normal;font-size:12px;font-weight:700;margin-top:6px}
.hr{min-width:0}.msg{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:700}
.g4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:12px}.g3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
.box,.tile,.qa{background:var(--ht-bg);border:1px solid var(--ht-br);border-radius:14px}
.box{padding:10px 12px;min-width:0}.k{font-size:9px;font-weight:700;letter-spacing:1px;text-transform:uppercase}
.box .v{font-size:15px;font-weight:700;margin-top:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.wv{position:relative;height:10px;border-radius:5px;background:rgba(255,255,255,.10);margin-top:14px}.wv>span{display:block;height:100%;border-radius:5px}
.wv>i{position:absolute;top:-4px;width:2px;height:18px;background:#fff;border-radius:1px;box-shadow:0 0 6px #fff}
.wl{display:flex;justify-content:space-between;font-size:10.5px;color:var(--ht-sub);margin-top:6px}
.gl{display:flex;flex-wrap:wrap;gap:6px;margin-top:14px}.gl ha-icon{--mdc-icon-size:22px}
.cols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin-top:20px;align-items:stretch}
.pane{display:flex;flex-direction:column;padding:16px;border-radius:20px;background:rgba(255,255,255,.03);border:1px solid var(--ht-br);min-width:0}
.hist{margin-top:14px}
.hd{display:flex;justify-content:space-between;align-items:flex-start;gap:8px;margin-bottom:12px}.tt{font-size:16px;font-weight:700}.st{font-size:11px;color:var(--ht-sub);margin-top:2px}
.pill{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;border:1px solid color-mix(in srgb,var(--c) 45%,transparent);background:color-mix(in srgb,var(--c) 12%,transparent);color:var(--c);font-size:10px;font-weight:700;letter-spacing:1px;text-transform:uppercase;white-space:nowrap}
.lbl{font-size:10px;font-weight:700;letter-spacing:1.4px;text-transform:uppercase;color:var(--ht-sub);margin:14px 0 8px}
.qg{display:grid;grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:8px}
.qa{display:flex;flex-direction:column;align-items:center;gap:3px;padding:12px 6px;cursor:pointer;text-align:center}
.qa ha-icon{--mdc-icon-size:24px;color:var(--c)}.qa b{font-size:12.5px}.qa span{font-size:11px;color:var(--ht-sub)}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{display:inline-flex;align-items:center;gap:6px;padding:6px 11px;border-radius:999px;font-size:12px;font-weight:600;background:var(--ht-bg);border:1px solid var(--ht-br);cursor:pointer}
.chip ha-icon{--mdc-icon-size:16px;color:var(--c)}.chip.on{border-color:var(--c);background:color-mix(in srgb,var(--c) 18%,transparent)}.chip.static{cursor:default}
.row{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:9px 2px;border-bottom:1px solid rgba(255,255,255,.06);font-size:13px}
.row>span{display:flex;align-items:center;gap:10px;min-width:0}.rn{font-weight:600}.row .st{margin:0}
.stp{display:flex;align-items:center;gap:8px}.stp i{width:30px;height:30px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;background:var(--ht-bg);border:1px solid var(--ht-br);font-style:normal;font-size:17px;cursor:pointer;user-select:none}
.stp b{min-width:64px;text-align:center}.stp small{font-size:10px;color:var(--ht-sub)}
.sw{width:42px;height:24px;border-radius:12px;background:rgba(255,255,255,.18);position:relative;cursor:pointer;flex:none;transition:background .2s}
.sw i{position:absolute;top:3px;left:3px;width:18px;height:18px;border-radius:50%;background:#fff;transition:left .2s}.sw.on{background:#69f0ae}.sw.on i{left:21px}
.kv{display:flex;justify-content:space-between;gap:10px;padding:8px 2px;border-bottom:1px solid rgba(255,255,255,.06);font-size:12px}.kv span{color:var(--ht-sub)}
.btn{display:flex;align-items:center;justify-content:center;gap:8px;padding:12px;margin-top:8px;border-radius:14px;font-size:13px;font-weight:700;cursor:pointer;border:1px solid var(--ht-br);background:var(--ht-bg)}
.btn.ok{color:#69f0ae;border-color:#69f0ae55;background:#69f0ae14}.btn.bad{color:#ff8a80;border-color:#ff8a8055;background:#ff8a8012}
.sp{flex:1;min-height:10px}.note{font-size:10.5px;color:var(--ht-sub);margin-top:8px}
.tile{padding:12px 4px;text-align:center}.tile .v{font-size:16px;font-weight:700;margin-top:6px}.tile small{font-size:11px;color:var(--ht-sub)}.tile .k{margin-top:4px}
.hbw{display:flex;gap:4px;flex:1;min-height:110px}.hb{flex:1;display:flex;flex-direction:column;min-width:0}.hbi{flex:1;display:flex;align-items:flex-end}
.hbi span,.dbi span{display:block;width:100%;border-radius:4px 4px 2px 2px}
.hb em,.db em{font-style:normal;font-size:9.5px;color:var(--ht-sub);height:13px;margin-top:4px;text-align:center}.hb em.now{color:var(--primary-text-color);font-weight:700}
.sb{display:flex;height:10px;border-radius:5px;overflow:hidden;gap:2px}
.dbw{position:relative;display:flex;gap:6px;height:150px}.db{flex:1;display:flex;flex-direction:column;min-width:0}.dbi{flex:1;display:flex;align-items:flex-end}
.db.sel em{color:var(--primary-text-color);font-weight:700}.db.sel .dbi{background:rgba(255,255,255,.07);border-radius:6px}
.dpane{margin-top:14px;padding-top:14px;border-top:1px solid var(--ht-br)}
.dnav{display:flex;gap:6px}.dnav i{width:30px;height:30px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;background:var(--ht-bg);border:1px solid var(--ht-br);font-style:normal;font-size:18px;cursor:pointer;user-select:none}.dnav i.dis{opacity:.3;pointer-events:none}
.dsum{display:flex;align-items:baseline;gap:10px;margin-bottom:4px}.dsum b{font-size:22px;font-weight:800}.dsum span{font-size:12px;color:var(--ht-sub)}
.dgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}
@container (max-width:640px){.dgrid{grid-template-columns:1fr}}
.gline{position:absolute;left:0;right:0;height:0;border-top:1px dashed #4fc3f7aa;pointer-events:none}
[data-act]{cursor:pointer;-webkit-tap-highlight-color:transparent;user-select:none;transition:transform .15s,background .2s}
.qa:hover,.chip:hover,.btn:hover,.box[data-act]:hover,.stp i:hover{background:rgba(255,255,255,.09)}.hit{transform:scale(.95)}
@container (max-width:900px){.cols{grid-template-columns:repeat(2,minmax(0,1fr))}.cols .pane:last-child{grid-column:1/-1}}
@container (max-width:640px){.hero{grid-template-columns:1fr;gap:14px}.g4{grid-template-columns:repeat(2,minmax(0,1fr))}.cols{grid-template-columns:1fr}.pn{font-size:27px}.av{width:50px;height:50px}}
`;

class HydrationTrackerCardEditor extends HTMLElement {
  setConfig(config) { this._config = config; this._render(); }
  set hass(hass) { this._hass = hass; this._render(); }
  _render() {
    if (!this._hass || !this._config) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (s) => ({ entity: "Sensor „Heute getrunken“ / “Drunk today” sensor", person: "Person (Profilbild / picture)", accent: "Akzentfarbe / accent colour (z. B. #f48fb1)" }[s.name] || s.name);
      this._form.addEventListener("value-changed", (ev) => {
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: ev.detail.value }, bubbles: true, composed: true }));
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.data = this._config;
    this._form.schema = [
      { name: "entity", required: true, selector: { entity: { integration: "hydration_tracker", domain: "sensor" } } },
      { name: "person", selector: { entity: { domain: "person" } } },
      { name: "accent", selector: { text: {} } },
    ];
  }
}

if (!customElements.get("hydration-tracker-card")) customElements.define("hydration-tracker-card", HydrationTrackerCard);
if (!customElements.get("hydration-tracker-card-editor")) customElements.define("hydration-tracker-card-editor", HydrationTrackerCardEditor);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "hydration-tracker-card")) {
  window.customCards.push({ type: "hydration-tracker-card", name: "Hydration Tracker", description: "Trinkbilanz, Schnelltasten, Erinnerungen und Verlauf pro Person", preview: true });
}
console.info(`%c HYDRATION-TRACKER-CARD %c ${HT_VERSION} `, "color:#fff;background:#4fc3f7;font-weight:700", "color:#4fc3f7");
