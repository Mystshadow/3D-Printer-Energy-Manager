# Änderungsprotokoll

## 1.0.0-rc.4 – 25.12.2026
- Frische Startzeit derselben Minute nach kurz zuvor beobachtetem Leerlauf zulassen. Alte Kennungen und unklare Wiederholungen bleiben ausgeschlossen.
- Lokale Prüfung alle 30 Sekunden während des Drucks sowie Abschlussvergleich für gebundene IDs. Diagnoseereignisse bind_fresh_minute (Entscheidung) und identity_final.
- Keine zusätzlichen Sensoren erforderlich. Dashboard und Speicherformat unverändert. Keine rückwirkenden Änderungen.
- Automatisierte Tests und Nachspielen von Sensorverläufen mit HA-Mocks. Live-Test und GitHub-Prüfungen stehen aus.

## 1.0.0-rc.3 – Release Candidate
- Interner Frontend-Hotfix: private Vorschau-Funktion verhindert Namenskollision mit einer von außen gesetzten `preview`-Eigenschaft. Der gemeldete JavaScript-Fehler wurde im Regressionstest reproduziert und behoben. Messlogik unverändert.
- Korrigiert Bambu-Startzeitwerte, die zunächst auf die Minute gerundet und nach der beobachteten Vorbereitung auf Sekundenpräzision korrigiert werden, auch wenn beide Werte kurz vor dem von HA beobachteten Start liegen. Späte echte Wechsel bleiben getrennt.
- Statusunterbrechungen bis 120 Sekunden können unter strengen Bedingungen einem zuvor gültigen laufenden Druck zugeordnet werden (stabile ID, eingeschalteter konfigurierter Schalter, verfügbarer monotoner Energiezähler, erneut laufender Status). Unbestätigte Fälle bleiben unvollständig; keine Energie wird hinzugeschätzt. Energien und Zeiten werden bis zur Entscheidung nicht als vorläufige Kategorien veröffentlicht. Neustart während der Prüfung führt zur konservativen Behandlung.
- Diagnose um Beginn, Ergebnis und Ablehnungsgrund der Statusüberbrückung erweitert; echte ID-Wechsel werden als solche protokolliert.
- Optionales Druck-Titelbild pro Drucker mit lokaler Vorschau und anklickbarem Popup. Nur aktive Aufträge mit aktuellem Bild; keine Bildhistorie oder Bildbenachrichtigung. Sieben Sprachen aktualisiert.
- Storage-Schema, Domain und Sensor-IDs bleiben unverändert. Alte unvollständige Messungen werden nicht nachträglich korrigiert.
- Neue Regressionstests mit anonymisierten Sequenzen; privater Replay der aufgezeichneten Ereignisse ergibt einen vollständigen Druck mit 0,91 kWh und 0,3185 EUR ohne doppelten Eintrag. Keine privaten CSVs oder Diagnose-Dateien Teil des Pakets. Live-HA- und GitHub-Tests der RC3 stehen aus.

## 1.0.0-rc.2 – Release Candidate
- Vorläufige Startzeit-IDs bei beobachteter Druckvorbereitung und erster Running-Phase korrigieren, einschließlich der dokumentierten Verzögerungen von 18,9, 47,2 und 68,7 Sekunden. Späte echte Wechsel, Pausen, unbestätigte Wiederaufnahme und Messlücken bleiben konservativ.
- Besserer Hilfetext zur Wiedererkennung nach Neustart; eindeutigen Startzeit-Sensor desselben Bambu-Geräts bei Neueinrichtung vorschlagen. Keine automatische Änderung vorhandener Einstellungen.
- Prognosehinweis zur Aufheizphase und Browser-Neuladen im Assistenten (alle sieben Sprachen).
- Diagnose ergänzt: Grund für Ungültigkeit einer zuvor gültigen Messung; Version aktualisiert.
- Manifest-Kategorie, Config-Entry-only-Schema und Node-24-kompatible CI-Actions vorbereitet. Lokale Tests bestanden; GitHub-Validierungen vor Veröffentlichung ausführen.
- Storage-Schema, Domain und Historie unverändert. Keine nachträgliche Korrektur alter Teilmessungen.
- Offline-Zustände werden weiterhin nicht als vollständiger Druck angenommen; Ursachen weiterer Meldelücken und Neustarts werden beim Praxistest untersucht.

## 1.0.0-rc.1 – Release Candidate
- Funktionsstand der Beta 0.1.8 unverändert; Versionskennung und Dokumentation aktualisiert. Für GitHub/Marketplace wurden ausschließlich Manifest-Metadaten, Repository-Dateien und anonymisierte Testdaten ergänzt.
- Feldtest vom 19.12.2026: Schalterauswahl gespeichert, Ressourcenaktualisierung geprüft, Aus-/Einschalten beider Bambu-Drucker ohne fälschliche Druckaufträge. Alle Bilanzprüfungen in den beiden abschließenden Diagnosen ohne Abweichung.
- Vollständige Neueinrichtung und unabhängiger Einrichtungstest noch offen; keine stabile Freigabe.

## 0.1.8 – Beta-Hotfix
- Speicherfehler der Optionen: interne Flow-Daten nicht mehr in der schreibgeschützten HA-Eigenschaft `source` ablegen. Regressionstest mit entsprechendem read-only Mock und automatischer Profilwahl.
- Keine Änderung an Messlogik oder gespeicherten Statistiken.

## 0.1.7 – Beta
- Mehrstufiger Einrichtungsassistent mit eingeschaltetem Drucker, Live-Prüfung, Statusprofilen, Zuordnung nur bei Bedarf und Bestätigung. Sieben Sprachdateien aktualisiert.
- Optionaler, ausschließlich gelesener Stromschalter; Aus hat Vorrang, Offline bei eingeschaltetem Schalter bleibt unzugeordnet. Kein Start aus altem gecachtem Druckstatus beim Einschalten.
- Automatische Registrierung und Aktualisierung der eigenen Dashboard-Ressource im UI-Speichermodus; YAML bleibt unverändert.
- Diagnostik: Schalterstatus und -ereignisse, Statusprofil, Ressourcenstatus, zusammengehörige Messintervalle.
- Historische Beta-Hinweise aus der Bedienoberfläche entfernt; Energieanteile und Zeit-/Durchschnittslabels präzisiert, doppelter Druckername entfernt.
- Keine rückwirkenden Korrekturen und keine Löschung bestehender Messdaten.
- Lokale Tests inklusive Mocks; Live-HA-Test der neuen Funktionen erforderlich.

## 0.1.6 – Beta
- Wiederholungsdruck: alte IDs ignorieren, vorläufige IDs nur im kurzen Startfenster korrigieren; echte spätere Wechsel konservativ behandeln.
- Standardmäßig offline nicht zugeordnet statt Standby; eigene Statusgruppen unverändert.
- Gesamte Betriebszeit und erfasste Zeit als Sensoren, Details und Vergleich.
- ID-Hilfetext und Startzeit-Beispiel, sieben Sprachen aktualisiert.
- Markenname in regulärer und Testbenachrichtigung.
- Erweiterte native HA-Diagnose mit 250 Ereignissen, Bilanzprüfungen und Datenschutz-Filterung durch allowlist.
- 65 Python-Tests und JavaScript-Markup-/Syntaxprüfungen; Hardware-Test der neuen Version noch offen.

## 0.1.5 – Beta
- Wiederaufnahme per optionaler stabiler eindeutiger Auftrags-ID; konservativer Umgang mit nicht verifizierbaren Neustarts.
- Teilmessungen, Abbrüche und unbestätigte Abschlüsse getrennt, neue Sensoren und Historieneinträge.
- Geräte-Button für Testbenachrichtigung; Diagnose ohne private Namen und IDs.
- Separate Aus-Zustände; neue Betriebsart und Zeiten.
- Sprachpakete DE/EN/FR/ES/IT/NL/PL, englischer Fallback.
- Bestehende Storage-Schlüssel, Sensor-IDs und Karten bleiben kompatibel.
- Lokale automatisierte Tests; Live-HA-Test erforderlich.

## 0.1.4 – Beta (Hotfix)
- Ein Benachrichtigungs-Dropdown ersetzt zwei konkurrierende Einstellungsfelder.
- Vorhandene Notify-Entitäten und spezifische Notify-Aktionen werden automatisch gelistet; App-Aktionen mit Dashboard-Link stehen gekennzeichnet oben.
- Ein explizites „Keine Benachrichtigung“ deaktiviert beide bisherigen Konfigurationsschlüssel.
- Alte Zielauswahl bleibt erhalten, Wechsel löscht konkurrierendes Ziel.
- 44 Python-Tests; Dashboard- und Rechenlogik unverändert. Kein Live-Test der neuen Einstellungsoberfläche.
- Neustart-Wiederherstellung und weitere Sprachen sind für eine spätere Version vorgesehen.

## 0.1.3 – Beta
- Neu formatierte Druckabschlussbenachrichtigung mit Emoji-Symbolen, Druckername, optionalem Drucknamen, Dauer, Verbrauch, Durchschnittsleistung und Stromkosten.
- Frei konfigurierbarer interner Dashboard-Pfad je Drucker. Optionales Antippen und Details-Schaltfläche für Companion-App-Benachrichtigungen auf iOS und Android.
- Bei allgemeinen Notify-Entitäten wird der Druckername sicher im Nachrichtentext angegeben; keine mobile Link-Payload für andere Benachrichtigungsziele.
- Keine Änderung der Rechenlogik, Karte oder Storage-Struktur.
- 35 Python-Tests sowie JavaScript-Markup-/Syntaxprüfungen. Kein Live-Test der neuen Zustellung oder des Links auf dem Telefon.

## 0.1.2 – Beta
- Betriebszeiten Druck, Standby und unzugeordnet ab Update; lokale Kalendergrenzen inklusive Sommerzeit.
- Durchschnittliche Standby-Leistung und Kosten pro Stunde aus neuen, zusammengehörigen Zählerintervallen.
- Live-Dauer, Durchschnittsleistung, Kosten pro Druckstunde; optionale Restzeit und Hochrechnung der Gesamtkosten/Gesamtenergie.
- Optionaler Druckname im laufenden Druck, Historie, CSV und Benachrichtigung.
- Eigener Druckervergleich und Prozentänderungen der Zeiträume mit Hinweis auf unterschiedliche Abdeckung.
- Lokaler Fünf-Minuten-Zeitgeber ohne Hardwareabfrage; alte Sensor-IDs, Daten und Präzisionswahl bleiben bestehen.
- 27 Python-Tests sowie JavaScript-Markup-/Syntaxprüfungen. Kein Live-Test in Home Assistant.

## 0.1.1 – Beta
- Zwei oder drei Nachkommastellen in den Integrationsoptionen und optional je Dashboard-Karte; keine Änderung der Rechengenauigkeit.
- Lokalisierte Statusanzeige, farbige Status und Eurozeichen, Kalenderwoche, lokalisierte Monatsnamen.
- Gemeinsamer Tages- und Gesamtverbrauch samt Stromkosten aller ausgewählten Drucker.
- Stabile Farben je Drucker; grafische Aufteilung Druckbetrieb/Standby/unbekannt.
- 24-Stunden-Leistungsdiagramm mit beobachtetem Stundenmaximum, rein lokale Datenerfassung.
- CSV-Export der Druckhistorie.
- Optionaler Benachrichtigungsversand ausschließlich bei neuem gültigen Druckabschluss.
- Eigene lokale Integrationsmarke (ab HA 2026.3).
- Nicht destruktive Storage-Erweiterung; alte Konfiguration, Entitäten und Historie bleiben bestehen.
- 19 Python-Tests sowie JavaScript-Markup- und Syntaxprüfungen. Nicht in echtem HA oder iOS getestet.

## 0.1.0 – Beta
- Erste Integration mit eigenständiger Energie- und Kostenmessung, Druckhistorie, Dialogen und Dashboard-Ansichten.
