# 3D Printer Energy Manager – 1.0.0 RC1

Lokale Home-Assistant-Integration zur Stromverbrauchsüberwachung von 3D-Druckern. Sie liest bereits in Home Assistant vorhandene Sensoren; sie bindet keine Drucker oder Strommessgeräte selbst an und steuert weder Drucker noch Steckdosen. Keine externe Bibliothek oder zusätzliche Dashboard-Karte erforderlich.

**Release Candidate 1 – öffentliche Vorabversion:** Die Version basiert auf der Beta 0.1.8 ohne Änderung der Messlogik. Wiederholungsdruck, HA-Neustart während des Drucks, parallele Drucke, Benachrichtigungen, Standby und Tageswechsel wurden auf H2C und X1C mit der Vorgängerversion praktisch geprüft. Am 19.12.2026 wurden mit 0.1.8 die Speicherung der Stromschalter, die Aktualisierung der Dashboard-Ressource und die Zustandswechsel beim Aus- und Wiedereinschalten erfolgreich geprüft. Die vollständige Neueinrichtung und der unabhängige Test auf einem weiteren HA-System stehen noch aus. Noch keine stabile Freigabe und keine Aufnahme in den offiziellen Katalog.

## Voraussetzungen
- Home Assistant mit einem eingerichteten Druckstatussensor, der zwischen Druck, Leerlauf, erfolgreichem Abschluss und Fehler unterscheidet. Ohne eindeutige Zustände ist keine zuverlässige Statistik pro Druck möglich.
- Ein fortlaufender Energiezähler pro Drucker mit Einheit Wh, kWh oder MWh und `state_class: total` oder `total_increasing`. Ein momentaner Watt-Wert reicht nicht aus.
- Optional: Leistungssensor in W, kW, mW oder MW, eigene schaltbare Steckdose (`switch.*`), Sensor für Druckname, Restzeit (s/min/h/d), eindeutige Auftrags-ID.
- **Drucker und Strommessgerät vor der Einrichtung einschalten** und warten, bis ihre Sensoren Daten liefern. Der Drucker muss nicht drucken.

## Installation über HACS / Marketplace

Das Repository als benutzerdefinierte Integration hinzufügen:

https://github.com/Mystshadow/3D-Printer-Energy-Manager

Die Vorabversion 1.0.0-rc.1 auswählen, installieren, Home Assistant neu starten.
Dann unter Einstellungen → Geräte & Dienste die Integration hinzufügen.

## Manuelle Installation
1. Backup von Home Assistant anlegen.
2. ZIP entpacken und den gesamten Ordner `custom_components/printer_energy_manager` einschließlich Unterordnern nach `/config/custom_components/` kopieren. Das Manifest muss unter `/config/custom_components/printer_energy_manager/manifest.json` liegen.
3. Home Assistant vollständig neu starten.
4. Einstellungen → Geräte & Dienste → Integration hinzufügen → **3D Printer Energy Manager** suchen.
5. Die fünf Schritte des Assistenten ausfüllen und bestätigen.

| Schritt | Benötigte Daten |
|---|---|
| Drucker | Name, Druckstatussensor, Statusprofil; optional Stromschalter |
| Strommessung | Kumulativer Energiezähler, Preis in HA-Währung; optional Leistungssensor, Nachkommastellen |
| Druckinformationen | Optional Druckname, Restzeit und eindeutige Auftrags-ID |
| Benachrichtigungen | Optional Ziel sowie interner Dashboard-Pfad |
| Bestätigung | Auswahl kontrollieren; Sensoren werden erneut geprüft |

Weitere Drucker einzeln über „Integration hinzufügen“ einrichten. Derselbe Energiezähler kann nur einmal verwendet werden. Unter Optionen können Preis, Stromschalter, Statusprofil, Druckinformationen und Benachrichtigungseinstellungen geändert werden (möglichst im Leerlauf).

### Statusprofil und Stromschalter

„Automatisch“ nutzt bekannte interne Druckzustände und prüft die vom Sensor bereitgestellte Liste möglicher Zustände (`options`), sofern vorhanden. „Bambu Lab“ verwendet dieselben auf den getesteten Bambu-Druckern basierenden Standardgruppen. Bei nicht zugeordneten angebotenen Werten oder bei „Benutzerdefiniert“ öffnet sich die Zuordnung mit dem aktuellen Rohzustand und den verfügbaren Zuständen. Verwende die internen Werte aus Einstellungen → Entwicklerwerkzeuge → Zustände, nicht die angezeigte Übersetzung. Die Gruppen dürfen sich nicht überschneiden.

| Interner Zustand | Zuordnung |
|---|---|
| prepare, init, slicing, running, printing, pause, paused | Druckbetrieb |
| finish, finished, complete, completed | Erfolgreicher Druckabschluss, danach Standby |
| idle, ready, standby | Standby |
| failed, error, cancelled, canceled, aborted | Fehler/Abbruch |
| off | Aus |
| offline, unknown, unavailable | Nicht zugeordnet (Standard) |

Nicht jeder Sensor meldet alle möglichen Zustände. Ein unbekannter Zustand wird nicht geraten. Prüfe bei anderen Druckermodellen einen vollständigen Druck und einen Abbruch. „unknown“ und „unavailable“ bleiben reserviert.

Wird ein **Stromschalter** ausgewählt, gilt dessen explizites „off“ als ausgeschaltet, auch wenn der Druckstatus noch einen alten Wert zeigt. Bei eingeschaltetem oder nicht verfügbarem Schalter bedeutet „offline“ nicht automatisch „aus“. Nach einem beobachteten Einschalten wartet die Integration bei altem Druckstatus auf eine neue Statusmeldung. Der Schalter wird ausschließlich gelesen. Ohne Schalter bleiben eindeutige Aus-Zustände des Druckstatus nutzbar und nicht zugeordnete Zeiten werden getrennt angezeigt.

Die optionale Auftrags-ID muss pro Druck eindeutig und während des Drucks einschließlich Neustarts stabil sein. Bei Bambu Lab kann ein Startzeit-Sensor geeignet sein. Der Druckname alleine ist keine eindeutige ID (dieselbe Datei kann mehrfach gedruckt werden).

### Dashboard
Die Integration liefert die lokale JavaScript-Datei selbst aus. In der üblichen, über die Oberfläche verwalteten Ressourcen-Konfiguration wird die Ressource bei Einrichtung oder Neustart automatisch hinzugefügt bzw. auf die aktuelle Version geändert. Bestehende eigene Ressourcen werden in-place aktualisiert; doppelte lokale Einträge derselben Datei werden zusammengeführt. Andere Ressourcen bleiben unangetastet.

Browser oder HA-App danach vollständig neu laden. Dashboard bearbeiten → Karte hinzufügen → **3D Printer Energy Manager** → Drucker oder alle Drucker sowie gewünschte Ansicht auswählen.

**Manueller Ersatzweg**, falls die automatische Registrierung nicht gelingt oder Ressourcen über YAML verwaltet werden:
- Im HA-Profil „Erweiterter Modus“ einschalten.
- Einstellungen → Dashboards → Menü → Ressourcen.
- Ressource (bestehenden Eintrag aktualisieren, nicht doppelt hinzufügen): `/printer_energy_manager/card.js?v=1.0.0-rc.1`, Typ JavaScript-Modul.
- Bei YAML-Ressourcen die URL mit `type: module` in der vorhandenen Ressourcenliste aktualisieren und Ressourcen neu laden. Die Integration schreibt keine YAML-Datei um.
- Browser/App neu laden.

Alternativ manuelle Karte:

```yaml
type: custom:printer-energy-card
entity: all
mode: overview
```

Weitere Modi: `periods`, `charts`, `history`, `compare`, `all`. In der Übersicht öffnen die Schaltflächen Zeiträume, Diagramme, Betriebsverbrauch und Historie. Kein Bubble Card erforderlich.

### Benachrichtigung
Im Dropdown ein Ziel wählen. Bei einem App-Ziel mit Dashboard-Link kann ein interner Pfad wie `/dashboard/printers` angegeben werden (keine vollständige URL). Der Link öffnet die Ansicht, nicht automatisch ein Pop-up. Bei Notify-Entitäten wird der Titel in den Text aufgenommen. Bereits vorhandene Automationen werden nicht verändert. Test: Einstellungen → Geräte & Dienste → Druckergerät → **Testbenachrichtigung**. Die TEST-Meldung verändert keine Statistik. Abschlussmeldungen nur bei vollständiger, erfolgreich abgeschlossener Messung.

### Messregeln
- Messungen beginnen bei Einrichtung. Der physische Zählerstand ist nicht der Verbrauch seit Einrichtung.
- Gesamtverbrauch umfasst alle Betriebszustände; Standby und Druck werden getrennt ausgewertet. Gesamte Betriebszeit = Druck + Standby. Erfasste Zeit = Druck + Standby + Aus + nicht zugeordnet. HA-Ausfallzeiten werden nicht rückwirkend als beobachtete Zeiten ergänzt.
- Durchschnittsleistung und Druckstundenkosten im Betriebsverbrauch beruhen auf zusammengehörigen gemessenen Zählerintervallen. Sie sind nicht zwingend der gesamte historische Energieverbrauch geteilt durch die gesamte beobachtete Zeit.
- Durchschnittswerte pro Druck und CSV enthalten nur vollständig gemessene erfolgreiche Drucke. Fehler, Abbruch, unbestätigter Abschluss und Teilmessungen erscheinen separat. Ein bereits laufender Druck bei Installation ist eine Teilmessung.
- Bei Neustart kann ein gespeicherter gültiger Druck mit identischer stabiler ID, weiter aktivem Status und plausibel monotonem Zähler fortgesetzt werden. Ist die Zuordnung unklar, wird keine vollständige Messung angenommen.
- Kosten werden mit dem zum Zeitpunkt der Verarbeitung gültigen Preis fortgeschrieben. Ein neuer Preis oder eine Änderung der HA-Währung rechnet alte Daten nicht um.
- Zeiträume folgen der lokalen HA-Zeitzone, Woche beginnt Montag. Zählerzuwächse sind sensorintervallabhängig; eine exakte Aufteilung von Energie über Tages- oder Statusgrenzen ist nicht möglich. Daher können auch nach dem Ausschalten kleine Zählerzuwächse der Kategorie Aus zugeordnet werden.
- Bei Messlücken bzw. Reset des Zählers wird fehlender Verbrauch nicht geschätzt. Nicht sicher zuordenbare Energie bleibt unzugeordnet. Ein Zählerreset während HA-Ausfall kann unerkannt bleiben, wenn der Zähler wieder über den vorherigen Stand steigt.
- Speicherung lokal: maximal 100 vollständige und 100 sonstige Druckmessungen pro Drucker; bis 90 Tages-, 14 Wochen-, 13 Monats- und 3 Jahresperioden. Gesamtwerte bleiben erhalten. Speicherung bei Änderungen verzögert um ca. 5 Sekunden, beim regulären Entladen sofort.
- CSV über die Druckhistorie: vollständige gespeicherte Messungen, Semikolon, UTF-8-BOM, Dezimalpunkt. Kein Import.
- Deutsch, Englisch, Französisch, Spanisch, Italienisch, Niederländisch, Polnisch. Übersetzungen nicht muttersprachlich geprüft; Englisch als Fallback.

### Diagnose
Einstellungen → Geräte & Dienste → Integration → Drei-Punkte-Menü des jeweiligen Druckereintrags → **Diagnosedaten herunterladen**. Die JSON-Datei beinhaltet Bilanzprüfungen, Statusprofil, Schalterstatus, Ressourcenstatus, Messzeiten und bis zu 250 relevante Ereignisse. Eigene Diagnosedaten enthalten keine Quellen-Entitäts-IDs, Drucknamen, Zieladressen oder Dashboard-Pfade. Die HA-Systeminformationen und den Dateinamen vor dem Teilen prüfen. Null in einer Bilanz bedeutet rechnerische Übereinstimmung, nicht zwingend richtige Zuordnung zum realen Zustand.

## Update von einer Beta
1. Drucke abschließen lassen, HA-Backup erstellen.
2. Neue Dateien über die alte Installation kopieren, alle Unterordner hinzufügen. Integration nicht entfernen und keine Storage-Dateien löschen.
3. HA neu starten und Browser/App neu laden.
4. In den Optionen pro Drucker den passenden Stromschalter auswählen. Vorhandene individuelle Statuslisten bleiben erhalten; voreingestellte Gruppen können bewusst gewechselt werden.
5. Dashboard-Ressourcen prüfen. Falls die automatische Registrierung nicht funktioniert, den manuellen Ersatzweg verwenden.

Es werden keine alten Messungen, Betriebszeiten oder Historieneinträge rückwirkend korrigiert. Das Löschen eines Integrationseintrags entfernt dessen Messstand. Vor einer bewusst geplanten Neueinrichtung sichern. Bestehende Automationen und andere Integrationen bleiben unberührt.

## RC1: bewusst vollständig neu einrichten (nur für einen bewusst geplanten Test-Reset)

**Achtung: Beim Entfernen der Integrationseinträge werden die gespeicherten Messdaten des jeweiligen Druckers gelöscht.** Nur durchführen, wenn die bisherigen Testdaten nicht mehr benötigt werden. Zuerst ein vollständiges HA-Backup anlegen und gegebenenfalls Diagnosen, CSV und die eigene Dashboard-Konfiguration sichern. Für ein normales Update gilt stattdessen der Abschnitt oben.

1. Alle Druckaufträge beenden. Unter Einstellungen → Geräte & Dienste die Einträge von 3D Printer Energy Manager einzeln entfernen. Die Drucker- und Strommessgeräteintegrationen selbst bleiben installiert.
2. Falls auch die automatische Erstregistrierung der Ressource geprüft werden soll: nur den Eintrag mit dem Pfad `/printer_energy_manager/card.js` aus der Ressourcenliste entfernen. Andere Ressourcen nicht verändern.
3. Den RC1-Ordner gemäß Installation kopieren, Home Assistant neu starten.
4. Beide Drucker und Strommessgeräte einschalten und warten, bis ihre Sensoren gültige Werte liefern.
5. Jeden Drucker über „Integration hinzufügen“ neu einrichten. Die korrekten Status- und Energieentitäten auswählen, möglichst die eigene schaltbare Steckdose zuordnen und optional Druckinformationen und Benachrichtigungen ergänzen.
6. Prüfen, ob die RC1-Dashboard-Ressource automatisch eingetragen wurde. Browser vollständig neu laden (am PC ggf. Strg+F5).
7. Die Dashboard-Karte hinzufügen oder die Druckerauswahl alter Karten aktualisieren, falls deren zuvor ausgewählte Entität nicht mehr existiert.
8. Die Statistik beginnt bei der Neueinrichtung, nicht beim bisherigen physischen Zählerstand. Standby-Verbrauch und Zeit können bereits während der Einrichtung ansteigen.

### Abnahmetest für RC1
- Einrichtung ohne persönliche Hilfestellung nachvollziehbar; Hinweise und Entitätsauswahl verständlich.
- Zwei Drucker mit unabhängigem Zähler zuordnen, sofern vorhanden.
- Dashboard-Karte und Ressource ohne manuelle Ergänzung verfügbar (bei UI-verwalteten Ressourcen).
- Je Drucker Leerlauf, Aus und erneutes Einschalten prüfen; kein Druckauftrag im Leerlauf.
- Einen vollständigen Druck abschließen, Verbrauch, Kosten, Dauer, Historie und ggf. Benachrichtigung prüfen. Optional denselben Druck erneut starten.
- HA-Neustart und Erhalt der neuen Messwerte prüfen.
- Diagnosedaten pro Drucker herunterladen. Vor dem Teilen HA-Systeminformationen und Dateiname prüfen.
- Probleme mit Schritt, Screenshot, Diagnose und relevanter HA-Fehlermeldung dokumentieren.

## Tests und Referenzen
`python -m unittest discover -s tests -v`, `node tests/test_card.cjs`, `node --check custom_components/printer_energy_manager/www/card.js`, `python -m compileall -q custom_components`. Die Tests prüfen die Rechenlogik und Adapter-/Dialog-/Ressourcenlogik mit Mocks sowie JavaScript-Markup, nicht echtes Home Assistant. Die Ressourcenregistrierung verwendet die interne Lovelace-Speicherschnittstelle; deren Kompatibilität muss auf HA geprüft werden.

- Home Assistant Contributors: [Sensor entity](https://contributors.home-assistant.io/core/entities/sensor/), [Register resources](https://contributors.home-assistant.io/frontend/custom-ui/resources/) (abgerufen 19.12.2026).
- Home Assistant Core: [Lovelace-Speicherstruktur](https://github.com/home-assistant/core/blob/dev/homeassistant/components/lovelace/__init__.py) (abgerufen 19.12.2026).
- Home Assistant Companion: [Opening a URL](https://companion.home-assistant.io/docs/notifications/notifications-basic/#opening-a-url), [Actionable notifications](https://companion.home-assistant.io/docs/notifications/actionable-notifications/).

## Lizenz und Fehlerberichte
MIT (siehe LICENSE). Fehler bitte über https://github.com/Mystshadow/3D-Printer-Energy-Manager/issues melden. Keine privaten Diagnosedaten ungeprüft veröffentlichen.
