"""Terminal messages of the server, in English and Greek. The page has its own in web/i18n.js."""

TEXTS = {
    "en": {
        "bad_hz": "--hz must be greater than 0",
        "port_failed": "Could not open port {port} ({error}). Is the server already running?",
        "mock": "Test data, without the game. Press Ctrl+C to stop.",
        "game": "Reading the game through scs-sdk-plugin. Press Ctrl+C to stop.",
        "this_pc": "On this PC:     {url}",
        "tablet": "On the tablet:  {url}",
        "connected": "Connected:     {address}",
        "disconnected": "Disconnected:  {address}",
        "rejected": "Not accepted:  {command}",
        "game_found": "The game is sending data: {game}, telemetry {major}.{minor}, plugin revision {revision}.",
        "game_lost": "The game stopped sending data. Waiting for it to come back.",
        "wrong_revision": "The plugin has revision {found}, this server only knows {known}. The numbers would be wrong, so the truck is shown as not connected.",
        "input_trucktel": "Buttons go to TruckTel on port {port}.",
        "input_none": "The buttons are not connected to the game. Start with --input trucktel to use them.",
        "trucktel_silent": "TruckTel is not answering on port {port}. The buttons will work once the game starts with TruckTel.",
        "trucktel_missing": "TruckTel is missing these inputs: {names}. Check trucktel/dalika/config.yaml in the game's plugins folder.",
        "trucktel_ready": "TruckTel is answering, with every input the buttons need.",
    },
    "el": {
        "bad_hz": "το --hz πρέπει να είναι μεγαλύτερο από 0",
        "port_failed": "Η θύρα {port} δεν άνοιξε ({error}). Μήπως τρέχει ήδη ο server;",
        "mock": "Δοκιμαστικά δεδομένα, χωρίς το παιχνίδι. Ctrl+C για έξοδο.",
        "game": "Διαβάζω το παιχνίδι μέσω του scs-sdk-plugin. Ctrl+C για έξοδο.",
        "this_pc": "Σε αυτό το PC:  {url}",
        "tablet": "Στο tablet:     {url}",
        "connected": "Συνδέθηκε:     {address}",
        "disconnected": "Αποσυνδέθηκε:  {address}",
        "rejected": "Δεν έγινε δεκτό: {command}",
        "game_found": "Το παιχνίδι στέλνει δεδομένα: {game}, telemetry {major}.{minor}, plugin revision {revision}.",
        "game_lost": "Το παιχνίδι σταμάτησε να στέλνει δεδομένα. Περιμένω να ξαναρχίσει.",
        "wrong_revision": "Το plugin έχει revision {found}, ο server ξέρει μόνο την {known}. Τα νούμερα θα ήταν λάθος, οπότε το φορτηγό εμφανίζεται ως μη συνδεδεμένο.",
        "input_trucktel": "Τα κουμπιά πηγαίνουν στο TruckTel, στη θύρα {port}.",
        "input_none": "Τα κουμπιά δεν είναι συνδεδεμένα με το παιχνίδι. Τρέξε με --input trucktel για να δουλέψουν.",
        "trucktel_silent": "Το TruckTel δεν απαντά στη θύρα {port}. Τα κουμπιά θα δουλέψουν μόλις ξεκινήσει το παιχνίδι με το TruckTel.",
        "trucktel_missing": "Στο TruckTel λείπουν αυτά τα inputs: {names}. Έλεγξε το trucktel/dalika/config.yaml στον φάκελο plugins του παιχνιδιού.",
        "trucktel_ready": "Το TruckTel απαντά, με όλα τα inputs που χρειάζονται τα κουμπιά.",
    },
}

_language = "en"


def set_language(code):
    global _language
    _language = code


def t(key, **values):
    return TEXTS[_language][key].format(**values)
