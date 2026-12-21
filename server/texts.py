"""Terminal messages of the server, in English and Greek. The page has its own in web/i18n.js."""

TEXTS = {
    "en": {
        "bad_hz": "--hz must be greater than 0",
        "mock_only": "the connection to the game has not been written yet. Run with --mock",
        "port_failed": "Could not open port {port} ({error}). Is the server already running?",
        "mock": "Test data, without the game. Press Ctrl+C to stop.",
        "this_pc": "On this PC:     {url}",
        "tablet": "On the tablet:  {url}",
        "connected": "Connected:     {address}",
        "disconnected": "Disconnected:  {address}",
        "rejected": "Not accepted:  {command}",
        "input_trucktel": "Buttons go to TruckTel on port {port}.",
        "trucktel_silent": "TruckTel is not answering on port {port}. The buttons will work once the game starts with TruckTel.",
        "trucktel_missing": "TruckTel is missing these inputs: {names}. Check trucktel/dalika/config.yaml in the game's plugins folder.",
        "trucktel_ready": "TruckTel is answering, with every input the buttons need.",
    },
    "el": {
        "bad_hz": "το --hz πρέπει να είναι μεγαλύτερο από 0",
        "mock_only": "η σύνδεση με το παιχνίδι δεν έχει γραφτεί ακόμα. Τρέξε με --mock",
        "port_failed": "Η θύρα {port} δεν άνοιξε ({error}). Μήπως τρέχει ήδη ο server;",
        "mock": "Δοκιμαστικά δεδομένα, χωρίς το παιχνίδι. Ctrl+C για έξοδο.",
        "this_pc": "Σε αυτό το PC:  {url}",
        "tablet": "Στο tablet:     {url}",
        "connected": "Συνδέθηκε:     {address}",
        "disconnected": "Αποσυνδέθηκε:  {address}",
        "rejected": "Δεν έγινε δεκτό: {command}",
        "input_trucktel": "Τα κουμπιά πηγαίνουν στο TruckTel, στη θύρα {port}.",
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
