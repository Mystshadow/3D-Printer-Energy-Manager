"""Generate and route a notification from a completed, valid energy measurement."""
from urllib.parse import unquote, urlsplit

LEXICON = {'fr': {'Energy': 'Énergie', 'Electricity cost': 'Coût électrique', 'Print completed': 'Impression terminée', 'Print duration': 'Durée d’impression', 'Average power': 'Puissance moyenne', 'Print details': 'Détails de l’impression', 'Tap for energy statistics and print details.': 'Touchez pour les statistiques et les détails.'}, 'es': {'Energy': 'Energía', 'Electricity cost': 'Coste eléctrico', 'Print completed': 'Impresión completada', 'Print duration': 'Duración de impresión', 'Average power': 'Potencia media', 'Print details': 'Detalles de impresión', 'Tap for energy statistics and print details.': 'Pulsa para ver estadísticas y detalles.'}, 'it': {'Energy': 'Energia', 'Electricity cost': 'Costo elettrico', 'Print completed': 'Stampa completata', 'Print duration': 'Durata stampa', 'Average power': 'Potenza media', 'Print details': 'Dettagli stampa', 'Tap for energy statistics and print details.': 'Tocca per statistiche e dettagli.'}, 'nl': {'Energy': 'Energie', 'Electricity cost': 'Stroomkosten', 'Print completed': 'Print voltooid', 'Print duration': 'Printduur', 'Average power': 'Gemiddeld vermogen', 'Print details': 'Printdetails', 'Tap for energy statistics and print details.': 'Tik voor statistieken en printdetails.'}, 'pl': {'Energy': 'Energia', 'Electricity cost': 'Koszt prądu', 'Print completed': 'Wydruk ukończony', 'Print duration': 'Czas druku', 'Average power': 'Średnia moc', 'Print details': 'Szczegóły wydruku', 'Tap for energy statistics and print details.': 'Dotknij, aby zobaczyć statystyki i szczegóły.'}}

def tr(language, de, en):
    lang = str(language).lower().replace("_", "-").split("-")[0]
    return de if lang == "de" else LEXICON.get(lang, {}).get(en, en)


def valid_dashboard_path(value):
    """Allow only an internal relative HA path, or no link."""
    path = str(value or "").strip()
    if not path:
        return True
    decoded = unquote(path)
    if not path.startswith("/") or decoded.startswith("//"):
        return False
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in decoded) or "\\" in decoded:
        return False
    try:
        parts = urlsplit(path)
    except ValueError:
        return False
    return not parts.scheme and not parts.netloc and bool(parts.path)


def print_message(name, job, config, fallback_currency="EUR", language="en"):
    de = str(language).lower().startswith("de")
    digits = int(config.get("precision", 3))
    currency = config.get("currency", fallback_currency)
    symbol = "€" if currency == "EUR" else currency

    def fmt(n, places=digits):
        s = f"{n:.{places}f}"
        return s.replace(".", ",") if str(language).lower().split("-")[0] in {"de","fr","es","it","nl","pl"} else s

    minutes = round(job["seconds"] / 60)
    duration = f"{minutes // 60} h {minutes % 60} min"
    printer = " ".join(str(name).split())
    title = f"✅ {printer} – " + tr(language, "Druck abgeschlossen", "Print completed")
    lines = []
    if job.get("name"):
        lines += ["📦 " + " ".join(str(job["name"]).split()), ""]
    lines += [
        ("⏱️ " + tr(language, "Druckdauer", "Print duration") + ": ") + duration,
        ("⚡ " + tr(language, "Stromverbrauch", "Energy") + ": ") + fmt(job["kwh"]) + " kWh",
        ("📊 " + tr(language, "Ø Leistung", "Average power") + ": ") + fmt(job["watts"], 1) + " W",
        "",
        ("🔌 " + tr(language, "Stromkosten", "Electricity cost") + ": ") + fmt(job["cost"]) + " " + symbol,
    ]
    return title, "\n".join(lines)


def notification_payload(name, job, config, fallback_currency="EUR", language="en", test=False):
    """Build a notify service call; use Companion metadata only for mobile_app."""
    title, message = print_message(name, job, config, fallback_currency, language)
    if test:
        title += " (TEST)"
    target = config.get("notify_entity")
    action = str(config.get("notify_action") or "").strip()
    if target:
        # Some notify entities do not support separate titles.
        return "send_message", {"entity_id": target, "message": title + "\n" + message + "\n\n3D Printer Energy Manager"}
    if not action.startswith("notify.") or action in {"notify.notify", "notify.send_message"}:
        return None
    service = action.split(".", 1)[1]
    payload = {"title": title, "message": message}
    path = str(config.get("notify_dashboard_path") or "").strip()
    if service.startswith("mobile_app_") and path and valid_dashboard_path(path):
        de = str(language).lower().startswith("de")
        payload["message"] += "\n\n" + tr(language, "Antippen für Stromstatistik und Druckdetails.", "Tap for energy statistics and print details.")
        payload["data"] = {
            "url": path,            # iOS
            "clickAction": path,    # Android
            "actions": [{
                "action": "URI",
                "title": tr(language, "Druckdetails", "Print details"),
                "uri": path,
            }],
        }
    payload["message"] += "\n\n3D Printer Energy Manager"
    return service, payload
