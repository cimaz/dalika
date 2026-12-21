// Connects a panel's data-* attributes to the state of the truck.
// The fixed texts (data-i18n) are in i18n.js.
//
//   data-text="truck.rpm" data-format="int"    text
//   data-lamp="lights.low"                     class "on" when true
//   data-show="job"                            hidden when there is no value
//   data-bar="fuel.liters" data-of="fuel.capacity" data-warn="fuel.low"
//   data-gauge="truck.speed_kmh" data-max="140" data-major="20" data-minor="5"
//     optional: data-scale="0.01", data-red="truck.limit_kmh", data-zone="10-15"

import { language } from "/web/i18n.js";

// One Intl.NumberFormat per language, because creating it 20 times a second is slow.
const number = digits => {
  const formats = {};
  return value => {
    const { locale } = language();
    formats[locale] ??= new Intl.NumberFormat(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits });
    return formats[locale].format(value);
  };
};
const two = value => String(value).padStart(2, "0");

const FORMATS = {
  int: number(0),
  one: number(1),
  speed: value => String(Math.abs(Math.round(value))),
  percent: value => `${Math.round(value * 100)}%`,
  gear: value => value === 0 ? "N" : value < 0 ? "R" : String(value),
  clock: value => `${language().days[Math.floor(value / 1440) % 7]} ${two(Math.floor(value / 60) % 24)}:${two(value % 60)}`,
  duration: value => `${Math.floor(value / 60)} ${language().hours} ${two(value % 60)} ${language().minutes}`,
};

const read = (state, path) => path.split(".").reduce((value, key) => value?.[key], state);

function setText(element, text) {
  if (element.textContent !== text) element.textContent = text;
}

// Round gauge, 270 degrees, in a 400x400 viewBox centred on 0,0.
const START = -135;
const SWEEP = 270;
const SVG = "http://www.w3.org/2000/svg";

function svg(parent, tag, attributes) {
  const element = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  return parent.appendChild(element);
}

function point(angle, radius) {
  const radians = angle * Math.PI / 180;
  return [radius * Math.sin(radians), -radius * Math.cos(radians)].map(v => v.toFixed(2));
}

function arc(from, to, radius) {
  const large = to - from > 180 ? 1 : 0;
  return `M${point(from, radius)}A${radius} ${radius} 0 ${large} 1 ${point(to, radius)}`;
}

function createGauge(host) {
  const { gauge, red, zone } = host.dataset;
  const max = Number(host.dataset.max);
  const major = Number(host.dataset.major);
  const minor = Number(host.dataset.minor);
  const scale = Number(host.dataset.scale ?? 1);
  const angle = value => START + SWEEP * Math.min(Math.max(value / max, 0), 1);

  const root = document.createElementNS(SVG, "svg");
  root.setAttribute("viewBox", "-200 -200 400 400");
  root.setAttribute("aria-hidden", "true");
  svg(root, "circle", { class: "face", r: 196 });
  if (zone) {
    const [from, to] = zone.split("-").map(Number);
    svg(root, "path", { class: "zone", d: arc(angle(from), angle(to), 180) });
  }
  const redArc = svg(root, "path", { class: "red" });
  for (let value = 0; value <= max; value += minor) {
    const isMajor = value % major === 0;
    const [x1, y1] = point(angle(value), 186);
    const [x2, y2] = point(angle(value), isMajor ? 160 : 173);
    svg(root, "line", { class: isMajor ? "tick major" : "tick", x1, y1, x2, y2 });
    if (isMajor) {
      const [x, y] = point(angle(value), 134);
      svg(root, "text", { class: "numeral", x, y }).textContent = value;
    }
  }
  const needle = svg(root, "path", { class: "needle", d: "M-4 26 -2 -166 2 -166 4 26Z" });
  svg(root, "circle", { class: "hub", r: 17 });
  host.prepend(root);

  let target = START;
  let shown = START;
  let redFrom;
  return {
    update(state) {
      const value = Math.abs(read(state, gauge) ?? 0) * scale;
      target = angle(value);
      const limit = red ? read(state, red) * scale : 0;
      if (limit !== redFrom) {
        redFrom = limit;
        redArc.setAttribute("d", limit > 0 && limit < max ? arc(angle(limit), angle(max), 180) : "");
      }
      host.classList.toggle("over", limit > 0 && value > limit + 1);
    },
    animate(elapsed) {
      if (Math.abs(target - shown) < 0.05) return;
      shown += (target - shown) * Math.min(1, elapsed / 90);
      needle.setAttribute("transform", `rotate(${shown.toFixed(2)})`);
    },
    reset() { needle.setAttribute("transform", `rotate(${shown})`); },
  };
}

/** Returns the function that shows a new state on the panel. */
export function bindPanel(panel) {
  const all = name => [...panel.querySelectorAll(`[data-${name}]`)];
  const texts = all("text");
  const lamps = all("lamp");
  const shows = all("show");
  const bars = all("bar");
  const gauges = all("gauge").map(createGauge);
  gauges.forEach(gauge => gauge.reset());

  let last = performance.now();
  requestAnimationFrame(function animate(now) {
    gauges.forEach(gauge => gauge.animate(now - last));
    last = now;
    requestAnimationFrame(animate);
  });

  return state => {
    for (const element of texts) {
      const value = read(state, element.dataset.text);
      const format = FORMATS[element.dataset.format] ?? String;
      setText(element, value === null || value === undefined ? "–" : format(value));
    }
    for (const element of lamps) element.classList.toggle("on", Boolean(read(state, element.dataset.lamp)));
    for (const element of shows) {
      const value = read(state, element.dataset.show);
      element.classList.toggle("absent", value === null || value === undefined || value === false);
    }
    for (const element of bars) {
      const { bar, of, warn } = element.dataset;
      const full = of ? read(state, of) : 1;
      const part = full > 0 ? (read(state, bar) ?? 0) / full : 0;
      element.style.setProperty("--part", Math.min(Math.max(part, 0), 1).toFixed(3));
      element.classList.toggle("warn", Boolean(warn && read(state, warn)));
    }
    gauges.forEach(gauge => gauge.update(state));
    // As in a real truck, the gauge lighting comes on with the lights.
    document.documentElement.classList.toggle("night", Boolean(state.lights?.parking));
  };
}
