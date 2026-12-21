// The page's language. Every text the driver sees is here.
//
// In panels:  <dt data-i18n="fuel"></dt>   or, for screen readers,  data-i18n-label="left"
// City and cargo names come from the game and are not translated.

const LANGUAGES = {
  el: {
    locale: "el-GR",
    days: ["Δευ", "Τρί", "Τετ", "Πέμ", "Παρ", "Σάβ", "Κυρ"],
    hours: "ώ",
    minutes: "λ",
    texts: {
      connecting: "Σύνδεση με το PC…",
      lost: "Χάθηκε η σύνδεση με το PC. Έλεγξε ότι τρέχει ο server. Ξαναπροσπαθώ…",
      waiting: "Περιμένω το παιχνίδι. Ξεκίνα το ETS2 και μπες στο φορτηγό.",
      mock: "Δοκιμαστικά δεδομένα",
      paused: "Το παιχνίδι είναι σε παύση",
      fullscreen: "Πλήρης οθόνη",

      gaugesView: "Όργανα",
      controlsView: "Χειρισμός",
      notAccepted: "Το παιχνίδι δεν δέχτηκε την εντολή. Τρέχει το TruckTel;",

      lights: "Φώτα",
      highBeam: "Μεγάλη σκάλα",
      horn: "Κόρνα",
      cruiseDown: "Cruise −",
      cruiseUp: "Cruise +",
      resume: "Επαναφορά",
      retarderDown: "Retarder −",
      retarderUp: "Retarder +",

      left: "Αριστερό φλας",
      right: "Δεξί φλας",
      parking: "Θέσης",
      low: "Μεσαία",
      high: "Μεγάλα",
      beacon: "Φάρος",
      hazard: "Αλάρμ",
      wipers: "Υαλοκαθ.",
      parkBrake: "Χειρόφρενο",
      retarder: "Retarder",
      motorBrake: "Μηχανόφρενο",
      diffLock: "Διαφορικό",
      liftAxle: "Άξονας",
      trailer: "Ρυμουλκ.",

      gear: "Σχέση",
      cruise: "Cruise",
      rpm: "στροφές/λεπτό",

      fuel: "Καύσιμο",
      range: "Αυτονομία",
      average: "Μέση κατανάλωση",
      tonnes: "τόνοι",
      remaining: "Απομένουν",
      arrival: "Άφιξη",
      income: "Αμοιβή",
      noJob: "Δεν έχεις δουλειά. Πάρε μία από την αγορά εργασίας του παιχνιδιού.",
      time: "Ώρα",
      rest: "Ανάπαυση σε",
      odometer: "Χιλιόμετρα",
      truck: "Φορτηγό",

      damage: "Ζημιές",
      engine: "Κινητήρας",
      transmission: "Κιβώτιο",
      cabin: "Καμπίνα",
      chassis: "Πλαίσιο",
      wheels: "Τροχοί",
    },
  },
  en: {
    locale: "en-GB",
    days: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    hours: "h",
    minutes: "min",
    texts: {
      connecting: "Connecting to the PC…",
      lost: "Lost connection to the PC. Check that the server is running. Trying again…",
      waiting: "Waiting for the game. Start ETS2 and get in your truck.",
      mock: "Test data",
      paused: "The game is paused",
      fullscreen: "Full screen",

      gaugesView: "Gauges",
      controlsView: "Controls",
      notAccepted: "The game did not take the command. Is TruckTel running?",

      lights: "Lights",
      highBeam: "High beam",
      horn: "Horn",
      cruiseDown: "Cruise −",
      cruiseUp: "Cruise +",
      resume: "Resume",
      retarderDown: "Retarder −",
      retarderUp: "Retarder +",

      left: "Left indicator",
      right: "Right indicator",
      parking: "Parking",
      low: "Low beam",
      high: "High beam",
      beacon: "Beacon",
      hazard: "Hazard",
      wipers: "Wipers",
      parkBrake: "Park brake",
      retarder: "Retarder",
      motorBrake: "Engine brake",
      diffLock: "Diff lock",
      liftAxle: "Lift axle",
      trailer: "Trailer",

      gear: "Gear",
      cruise: "Cruise",
      rpm: "rpm",

      fuel: "Fuel",
      range: "Range",
      average: "Average use",
      tonnes: "tonnes",
      remaining: "Remaining",
      arrival: "Arrival",
      income: "Income",
      noJob: "You have no job. Take one from the in-game job market.",
      time: "Time",
      rest: "Rest in",
      odometer: "Odometer",
      truck: "Truck",

      damage: "Damage",
      engine: "Engine",
      transmission: "Gearbox",
      cabin: "Cabin",
      chassis: "Chassis",
      wheels: "Wheels",
    },
  },
};

const DEFAULT = "en";
const STORAGE_KEY = "language";

function firstLanguage() {
  let saved = null;
  try { saved = localStorage.getItem(STORAGE_KEY); } catch { /* the browser does not allow storage */ }
  return Object.keys(LANGUAGES).includes(saved) ? saved : DEFAULT;
}

let code = firstLanguage();

/** The current language: locale, days, units of time. */
export const language = () => LANGUAGES[code];
export const languageCode = () => code;
export const t = key => LANGUAGES[code].texts[key] ?? key;

export function setLanguage(next) {
  code = next;
  try { localStorage.setItem(STORAGE_KEY, next); } catch { /* lasts until the page is closed */ }
}

/** Writes the page's fixed texts in the current language. */
export function translatePage() {
  document.documentElement.lang = code;
  for (const element of document.querySelectorAll("[data-i18n]")) element.textContent = t(element.dataset.i18n);
  for (const element of document.querySelectorAll("[data-i18n-label]")) element.setAttribute("aria-label", t(element.dataset.i18nLabel));
}
