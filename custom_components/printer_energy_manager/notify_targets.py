"""One notification picker, compatible with the original stored settings."""
import re

LEXICON = {'fr': {'No notifications': 'Aucune notification', 'App with dashboard link': 'Application avec lien', 'Entity': 'Entité', 'Action': 'Action'}, 'es': {'No notifications': 'Sin notificaciones', 'App with dashboard link': 'App con enlace', 'Entity': 'Entidad', 'Action': 'Acción'}, 'it': {'No notifications': 'Nessuna notifica', 'App with dashboard link': 'App con collegamento', 'Entity': 'Entità', 'Action': 'Azione'}, 'nl': {'No notifications': 'Geen meldingen', 'App with dashboard link': 'App met dashboardlink', 'Entity': 'Entiteit', 'Action': 'Actie'}, 'pl': {'No notifications': 'Brak powiadomień', 'App with dashboard link': 'Aplikacja z linkiem', 'Entity': 'Encja', 'Action': 'Akcja'}}

OFF = "off"
EXCLUDED = {"notify", "send_message"}


def selected_target(config):
    """Match the old runtime preference (entity first), never send twice."""
    if config.get("notify_entity"):
        return "entity:" + str(config["notify_entity"])
    if config.get("notify_action"):
        return "action:" + str(config["notify_action"]).strip()
    return OFF


def target_config(value):
    """Explicit selection writes BOTH old keys, preventing inherited defaults."""
    result = {"notify_action": "", "notify_entity": ""}
    if value == OFF:
        return result
    kind, sep, identifier = str(value).partition(":")
    if not sep or not re.fullmatch(r"notify\.[a-z0-9_]+", identifier):
        raise ValueError("Invalid notification target")
    if kind == "action" and identifier.split(".", 1)[1] not in EXCLUDED:
        result["notify_action"] = identifier
    elif kind == "entity":
        result["notify_entity"] = identifier
    else:
        raise ValueError("Invalid notification target")
    return result


def target_choices(services, entities, config, language="en"):
    """Build choices with explicit type tags to distinguish equal IDs."""
    de = str(language).lower().startswith("de")
    def tr(d, e):
        return d if de else LEXICON.get(str(language).lower().split("-")[0], {}).get(e, e)
    options = [{"value": OFF, "label": tr("Keine Benachrichtigung", "No notifications")}]

    def add(value, label):
        options.append({"value": value, "label": label})

    mobile = sorted(s for s in services if s.startswith("mobile_app_"))
    for s in mobile:
        name = s[len("mobile_app_"):].replace("_", " ")
        add("action:notify." + s, f"{name} · " + (tr("App mit Dashboard-Link", "App with dashboard link")) + f" (notify.{s})")
    for entity_id, name in sorted(entities.items(), key=lambda p: (str(p[1]).casefold(), p[0])):
        add("entity:" + entity_id, f"{name} · " + (tr("Entität", "Entity")) + f" ({entity_id})")
    for s in sorted(set(services) - set(mobile) - EXCLUDED):
        add("action:notify." + s, f"notify.{s} · " + (tr("Aktion", "Action")))

    saved = selected_target(config)
    if saved not in {o["value"] for o in options}:
        try:
            target_config(saved)
        except ValueError:
            pass
        else:
            add(saved, saved.partition(":")[2] + (" · gespeichert, derzeit nicht registriert" if de else " · saved, currently not registered"))
    return options
