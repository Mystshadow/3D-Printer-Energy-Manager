# 3D Printer Energy Manager – 1.0.0 RC4 – Vorabversion

Lokale Home-Assistant-Integration zur Stromverbrauchsüberwachung von 3D-Druckern. Sie liest bereits in Home Assistant vorhandene Sensoren; sie bindet keine Drucker oder Strommessgeräte selbst an und steuert weder Drucker noch Steckdosen. Keine externe Bibliothek oder zusätzliche Dashboard-Karte erforderlich.

**Release Candidate 4 – Vorabversion zum Testen.** RC4 kann eine frisch gemeldete Startzeit derselben Minute einem beobachteten Druckbeginn zuordnen, auch wenn kurz zuvor Leerlauf gemeldet wurde. Die gespeicherten Werte werden während des Drucks zusätzlich alle 30 Sekunden lokal geprüft. Beim Abschluss wird eine gebundene Kennung mit dem Sensor verglichen. Nach Überbrückung oder Wiederaufnahme muss die Kennung zum Abschluss verfügbar sein und übereinstimmen. Ein bereits laufender Druck ohne beobachteten Beginn bleibt unvollständig. Bestehende Messungen werden nicht rückwirkend geändert.

## Voraussetzungen
- Home Assistant mit einem eingerichteten Druckstatussensor, der zwischen Druck, Leerlauf, erfolgreichem Abschluss und Fehler unterscheidet. Ohne eindeutige Zustände ist keine zuverlässige Statistik pro Druck möglich.
- Ein fortlaufender Energiezähler pro Drucker mit Einheit Wh, kWh oder MWh und `state_class: total` oder `total_increasing`. Ein momentaner Watt-Wert reicht nicht aus.
- Optional: Leistungssensor in W, kW, mW oder MW, eigene schaltbare Steckdose (`switch.*`), Sensor für Druckname, Restzeit (s/min/h/d), eindeutige Auftrags-ID, Bildentität für das Druck-Titelbild (`image.*`).
- **Drucker und Strommessgerät vor der Einrichtung einschalten** und warten, bis ihre Sensoren Daten liefern. Der Drucker muss nicht drucken.

## Installation über HACS / Marketplace

Das Repository https://github.com/Mystshadow/3D-Printer-Energy-Manager als benutzerdefinierte Integration in Home Assistant Marketplace bzw. HACS hinzufügen. Vorabversionen aktivieren und 1.0.0-rc.4 nach Veröffentlichung auswählen. Vor dem Update Druckaufträge beenden und Backup anlegen. Home Assistant neu starten und Browser/App neu laden. Bestehende Integrationseinträge nicht entfernen und keine Storage-Dateien löschen.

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
| Druckinformationen | Optional Druckname, Restzeit, eindeutige Auftrags-ID und Druck-Titelbild |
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

Die optionale Druckerkennung nach Neustart muss pro Druck eindeutig und während des Drucks einschließlich Neustarts stabil sein. Bei Bambu Lab kann ein Startzeit-Sensor geeignet sein. Bei einer neuen Einrichtung wird ein eindeutig identifizierter aktiver Startzeit-Sensor desselben Bambu-Geräts als optionaler Vorschlag ausgewählt. Bei bestehenden Installationen wird die Sensorwahl nicht geändert. Der Druckname alleine ist keine eindeutige ID (dieselbe Datei kann mehrfach gedruckt werden).

### Kurze Statusunterbrechungen (RC4)

Bei einem zuvor gültigen, laufenden Druck kann eine Statusunterbrechung von maximal 120 Sekunden überbrückt werden, sofern der konfigurierte Stromschalter eingeschaltet bleibt, die stabile Auftrags-ID unverändert verfügbar ist, der kumulative Zähler verfügbar und monoton bleibt und derselbe Auftrag wieder als laufend gemeldet wird. Ein beobachteter Wechsel des bekannten Drucknamens, ein Abschluss/Abbruch, eine unklare ID, ein Zählerreset, ein nicht verfügbarer Zähler, Zeitüberschreitung oder ein Neustart während der Prüfung verhindern die Überbrückung. Während der Prüfung bleiben die veröffentlichten Energiesummen und Zeitstatistiken beim letzten bestätigten Stand; anschließend werden die erfassten Werte einmalig zugeordnet. Dies ist eine begrenzte Kontinuitätsannahme, kein lückenloser Nachweis des Druckerzustands. Ohne verwertbare ID und konfigurierten eingeschalteten Schalter bleibt die bisherige konservative Behandlung erhalten.

### Druck-Titelbild (optional)

In den Optionen des jeweiligen Druckereintrags das Feld **Druck-Titelbild (optional)** auswählen. Bei Bambu Lab ist das die Entität „Titelbild“ bzw. „Cover Image“ (`image.*`). Bei einer Neueinrichtung kann eine eindeutig erkannte Bildentität desselben Bambu-Geräts vorgeschlagen werden; bestehende Einträge erhalten keine automatische Änderung. Die Auswahl kann jederzeit im Leerlauf entfernt werden.

Die Karte zeigt eine kleine Vorschau (64 × 64 px) beim aktiven Druck. Antippen öffnet die große Ansicht. Das Bild und ein eventuell geöffnetes Bild-Popup verschwinden bei Ende, Abbruch, unbekanntem Status oder Wechsel des Drucks. Ein Bild wird nur gezeigt, wenn die Bildentität für den aktuellen Auftrag aktualisiert wurde; alte Bilder werden nicht übernommen. Die Bilddaten werden nicht in der Druckhistorie gespeichert oder als Benachrichtigung verschickt. Ist die Bildentität nicht verfügbar, bleibt die Karte ohne Vorschau nutzbar.

### Dashboard
Die Integration liefert die lokale JavaScript-Datei selbst aus. In der üblichen, über die Oberfläche verwalteten Ressourcen-Konfiguration wird die Ressource bei Einrichtung oder Neustart automatisch hinzugefügt bzw. auf die aktuelle Version geändert. Bestehende eigene Ressourcen werden in-place aktualisiert; doppelte lokale Einträge derselben Datei werden zusammengeführt. Andere Ressourcen bleiben unangetastet.

Browser oder HA-App danach vollständig neu laden. Dashboard bearbeiten → Karte hinzufügen → **3D Printer Energy Manager** → Drucker oder alle Drucker sowie gewünschte Ansicht auswählen.

**Manueller Ersatzweg**, falls die automatische Registrierung nicht gelingt oder Ressourcen über YAML verwaltet werden:
- Im HA-Profil „Erweiterter Modus“ einschalten.
- Einstellungen → Dashboards → Menü → Ressourcen.
- Ressource (bestehenden Eintrag aktualisieren, nicht doppelt hinzufügen): `/printer_energy_manager/card.js?v=1.0.0-rc.4`, Typ JavaScript-Modul.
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

## Update von RC3 auf RC4 (ohne Datenverlust vorgesehen)
1. Drucke abschließen lassen, HA-Backup erstellen.
2. Neue Dateien über die alte Installation kopieren, alle Unterordner hinzufügen. Integration nicht entfernen und keine Storage-Dateien löschen.
3. HA neu starten und Browser/App neu laden.
4. Vorhandene Konfiguration nicht ändern, sofern sie bereits passt. Bei Bedarf pro Drucker den passenden Stromschalter, die stabile Startzeit-ID und optional das Druck-Titelbild auswählen. Änderungen möglichst im Leerlauf vornehmen.
5. Dashboard-Ressourcen prüfen. Falls die automatische Registrierung nicht funktioniert, den manuellen Ersatzweg verwenden.

Es werden keine alten Messungen, Betriebszeiten oder Historieneinträge rückwirkend korrigiert. Das Löschen eines Integrationseintrags entfernt dessen Messstand. Vor einer bewusst geplanten Neueinrichtung sichern. Bestehende Automationen und andere Integrationen bleiben unberührt.

## Abnahmetest für RC4

- Vor dem Update: Diagnose je Drucker und ggf. CSV sichern, Gesamtwerte und Historie notieren. Vollständiges Backup erstellen.
- Nach dem Update: bestehende Einträge, Summen, Historie, Dashboard und Benachrichtigungsziele kontrollieren.
- H2C und X1C: neuen Druck starten, Vorbereitung und Übergang in Running beobachten. Kein zusätzlicher Eintrag „Unbestätigter Abschluss“ und keine Teilmessung allein durch die korrigierte Startzeit.
- Einen Druck vollständig abschließen, Verbrauch, Kosten, Dauer, Historie und Benachrichtigung samt Dashboard-Link kontrollieren.
- Wiederholungsdruck mit gleichem Dateinamen und längerer Vorbereitung testen; anschließend Abbruch und Druck über Mitternacht.
- Optional nach erfolgreichen normalen Drucken: HA-Neustart während des Drucks testen. Nur bei eindeutig wiedererkanntem Auftrag und zuverlässigem Zähler darf eine vollständige Messung entstehen.
- Kurze natürliche Offline-Phasen beobachten (nicht absichtlich den Strom abschalten). Diagnose auf `status_gap_started` und `status_gap_resolved` prüfen. Bei echter Messlücke, längerer Unterbrechung, Schalter-Aus oder Identitätswechsel keine ungesicherte Vollmessung erwarten.
- Optionales Titelbild im Leerlauf konfigurieren. Vorschau während des Drucks und großes Popup auf PC und Mobilgerät prüfen; kein altes Bild bei Wechsel, kein Bild nach Abschluss/Abbruch und keine Vorschau ohne Auswahl.
- Diagnose je Drucker und Screenshot sichern, insbesondere bei neuen Warnungen.
- Auf einem unabhängigen HA-System dieselben Schritte prüfen. Keine bestehenden Integrationseinträge entfernen.

## Tests und Referenzen
`python -m unittest discover -s tests -v`, `node tests/test_card.cjs`, `node --check custom_components/printer_energy_manager/www/card.js`, `python -m compileall -q custom_components`. Die Tests prüfen die Rechenlogik und Adapter-/Dialog-/Ressourcenlogik mit Mocks sowie JavaScript-Markup, nicht echtes Home Assistant. Die Ressourcenregistrierung verwendet die interne Lovelace-Speicherschnittstelle; deren Kompatibilität muss auf HA geprüft werden.

- Home Assistant Contributors: [Sensor entity](https://contributors.home-assistant.io/core/entities/sensor/), [Register resources](https://contributors.home-assistant.io/frontend/custom-ui/resources/) (abgerufen 19.12.2026).
- Home Assistant Core: [Lovelace-Speicherstruktur](https://github.com/home-assistant/core/blob/dev/homeassistant/components/lovelace/__init__.py) (abgerufen 19.12.2026).
- Home Assistant Companion: [Opening a URL](https://companion.home-assistant.io/docs/notifications/notifications-basic/#opening-a-url), [Actionable notifications](https://companion.home-assistant.io/docs/notifications/actionable-notifications/).

## Lizenz und Fehlerberichte
MIT (siehe LICENSE). Fehler bitte über https://github.com/Mystshadow/3D-Printer-Energy-Manager/issues melden. Keine privaten Diagnosedaten ungeprüft veröffentlichen.

- Home Assistant Contributors: [YAML configuration](https://contributors.home-assistant.io/core/integrations/yaml/), [Integration categories](https://contributors.home-assistant.io/core/integrations/categories/) (abgerufen 22.12.2026).
- greghesp/ha-bambulab: [Entities](https://github.com/greghesp/ha-bambulab/blob/main/docs/entities.mdx), Startzeit-Sensor (abgerufen 22.12.2026). Die Startzeit muss in der verwendeten Version über Neustarts geprüft werden.
