# tricoma.energy

<img src="custom_components/tricoma_energy/brand/icon.png" width="72" alt="tricoma.energy">

Version 0.3.0 · Für das [Portal von tricoma.energy](https://portal.tricoma.energy/Smart-Home-/-Schnittstellen/) und die Haussteuerung im eigenen tricoma.

Die Integration öffnet aus Home Assistant eine verschlüsselte WebSocket-Verbindung zum gemeinsamen tricoma-Gateway. Du brauchst keine eingehende Portfreigabe. Die Integration ruft die Home-Assistant-API im Heimnetz auf. Der Gateway-Server erhält die angeforderten Daten, darunter die Zustandsliste, und leitet sie an dein tricoma weiter. Das lokale Zugriffstoken wird bei der Kopplung nicht an das Gateway übertragen.

## Installation mit HACS

Voraussetzungen sind Home Assistant ab 2026.10, ein aktuelles tricoma mit der Verbindungsart **HACS-Plugin** und ausgehende HTTPS- und WebSocket-Verbindungen über Port 443 zum gewählten tricoma-System und zu `gateway.tricoma.ai`.

1. Öffne **HACS → ⋮ → Benutzerdefinierte Repositories**. Füge `https://github.com/tricomaAI/tricoma.energy-HA-Integration` als **Integration** hinzu.
2. Suche in HACS nach **tricoma.energy** und lade die gewünschte Version herunter.
3. Prüfe die Home-Assistant-Konfiguration und starte Home Assistant neu. Während des Neustarts pausieren die Automationen.
4. Öffne in Home Assistant **Einstellungen → Geräte & Dienste → Integration hinzufügen** und suche nach **tricoma.energy**.

### Manuelle Installation

Lade die ZIP-Datei aus den [GitHub-Releases](https://github.com/tricomaAI/tricoma.energy-HA-Integration/releases) herunter. Entpacke sie und kopiere den Ordner `custom_components/tricoma_energy` mit allen Unterordnern nach `/config/custom_components/tricoma_energy`. Die Datei `manifest.json` liegt danach unmittelbar in diesem Ordner. Folge anschließend den Schritten 3 und 4. Nutze pro Installation nur einen Updateweg.

## Verbinden

| Zugang | Ort der Einrichtung | Adresse für die Kopplung |
|---|---|---|
| Portal von tricoma.energy | Smart Home → Schnittstellen | `https://portal.tricoma.energy` |
| Eigenes tricoma | Haussteuerung → Einstellungen → Schnittstellen | HTTPS-Adresse des eigenen Systems, ohne `/cmssystem` |

1. Wähle im passenden System den Standort und **Home Assistant → HACS-Plugin (empfohlen)**. Wenn du bereits die direkte API nutzt, öffne für diese Schnittstelle **Verbindung** oder **Verbindung verwalten**. So behältst du die Gerätezuordnungen.
2. Erzeuge einen Kopplungscode. Er gilt zehn Minuten. Trage Zieladresse und Code in Home Assistant ein.
3. Verwende für den lokalen Zugriff normalerweise `http://127.0.0.1:8123`. Passe die Adresse bei abweichendem Port oder lokaler TLS-Konfiguration an. Ein langlebiges Zugriffstoken kannst du im Home-Assistant-Profil unter **Sicherheit** erstellen. Gib es nur im lokalen Einrichtungsdialog ein. Aktiviere die Steuerung nur, wenn tricoma Schalter oder Klimageräte bedienen soll.
4. Vergleiche die Kontrollnummern. Bestätige das Gerät bei Übereinstimmung in tricoma und schließe danach den Dialog in Home Assistant ab.
5. Teste die Verbindung. Bei einem Wechsel von der API zuerst **API und HACS vergleichen** ausführen. Prüfe Geräte, Einheiten, Zuordnungen und benötigte Steuerungen. Bestätige dann **Auf HACS umstellen**. Bei einer Abweichung bleibt die direkte API aktiv.

## Energie und Laden in Home Assistant

Nach Aktivierung fragt die Integration einmal pro Minute über HTTPS die Daten des gekoppelten Standorts ab. Die Anfrage wird mit dem bei der Kopplung vereinbarten Gerätenachweis signiert. Bei den aus tricoma kommenden Werten können sich Zeitversatz und Lücken ergeben. Die Attribute der Leistungssensoren zeigen, wie viele zugeordnete Quellen aktuell Werte liefern.

| Gerät | Entitäten |
|---|---|
| tricoma.energy | Netzleistung, Bezug, Einspeisung, PV-Leistung, mittlerer Speicherstand, aktueller und nächster Viertelstundenpreis sowie Tagesminimum und Tagesmaximum |
| Je Ladepunkt | OCPP-Status, Ladeleistung, Fahrzeug lädt, Ladefreigabe, Fahrzeug-Akkustand bei übermitteltem SoC, laufende und letzte Sitzung, letzter Ladepreis, heutige, monatliche und gesamte Ladeenergie, Anzahl abgeschlossener Vorgänge |

Für eine eigene Ansicht öffne **Einstellungen → Geräte & Dienste → tricoma.energy**, wähle das Gerät und füge die gewünschten Entitäten deinem Dashboard hinzu. Für Langzeitstatistiken steht je Ladepunkt der Zähler **Ladeenergie gesamt** zur Verfügung. Tages- und Monatssummen berücksichtigen abgeschlossene Vorgänge nach deren Enddatum. Noch laufende Sitzungen werden separat angezeigt. Der Strompreis aus tricoma und der zuletzt abgerechnete Ladepreis können voneinander abweichen.

### Standard-Ladekarte und Steuerung

1. Erlaube die Steuerung beim Koppeln. Aktiviere die Verbindung in tricoma.
2. Öffne im Portal oder in der Haussteuerung die Verbindung und danach **Standard-Ladekarte für Home Assistant**.
3. Wähle je Ladepunkt die gewünschte Ladekarte und speichere sie. Ohne Karte bleibt die Anzeige verfügbar. Kartennummern und Abrechnungsdaten werden bei der Auswahl in tricoma verwaltet.
4. Bei angeschlossenem Fahrzeug und freier, betriebsbereiter Wallbox wird **Laden starten** verfügbar. Es gelten die Konditionen der ausgewählten Ladekarte. Auch Automationen können die Schaltflächen betätigen. **Laden stoppen** ist nur für eine über diese Kopplung gestartete Sitzung mit derselben Karte möglich. Beende die Sitzung vor einem Kartenwechsel.

Setze die Auswahl auf **Keine Standard-Ladekarte**, um die Ladesteuerung zu sperren. Meldet eine Wallbox keinen Fahrzeug-Akkustand, bleibt der Sensor nicht verfügbar. Der Speicherstand der Hausbatterie ist ein eigener Wert.

## Energiemanagement in Home Assistant

Für jede Gruppe am gekoppelten Standort erscheint ein Gerät unter **Klima und Heizung**, **Schalter und Aktoren** oder **Wallboxen**. Die Installation lässt die bisherigen Vorgaben unverändert. **Zuletzt angewandte Regel** zeigt die letzte Auswertung einschließlich Zeitpunkt, Prioritäten und Vorgabe in den Attributen. Eine pausierte Gruppe kann hier noch den letzten Wert anzeigen.

Mit Steuerfreigabe gibt es je Gruppe zwei Auswahlfelder. Füge sie als Entitäten zu einem Dashboard hinzu oder verwende in Automationen die Aktion `select.select_option` mit der exakten Option aus der Liste.

| Auswahl | Wirkung in tricoma |
|---|---|
| Profil und Regel → Automatik | Aktiviert die Gruppe. tricoma wertet Bedingungen und Prioritäten aus. |
| Profil und Regel → Profilname mit Nummer | Aktiviert die Gruppe und setzt diese Regel fest. Ihre normalen Auswahlbedingungen werden übergangen, bis du wieder Automatik wählst. Die Nummer unterscheidet gleichnamige Regeln. |
| Profil und Regel → Pausiert | Unterbricht weitere Auswertungen dieser Gruppe. Bereits eingeschaltete Geräte können eingeschaltet bleiben. |
| Prüfintervall | Wähle jeden Durchlauf oder einen der für das System angebotenen Minutenwerte. Dadurch bleibt die Betriebsart erhalten. |

Die Auswahl wird in tricoma gespeichert. Geräte reagieren beim nächsten fälligen Regellauf. Prüfe vor dem Aktivieren die hinterlegten Aktionen, besonders bei Wallboxen. Regeln können unabhängig von den Schaltflächen für direktes Laden vorhandene Ladeautomationen ausführen. Deren Freigaben und Abrechnung bleiben in tricoma konfiguriert. Bedingungen, Gerätezuordnung und neue Regeln bearbeitest du weiterhin im Energiemanagement des Portals oder deines tricoma. Änderungen dort werden beim nächsten Abruf in Home Assistant sichtbar.

Wenn sich die Konfiguration zeitgleich geändert hat, lade die Ansicht neu und prüfe die Auswahl. Eine ältere Schnittstelle ohne Gruppen liefert weiterhin die bisherigen Daten.

## Rückwechsel und Widerruf

Unter **Verbindung** kannst du die direkte API testen und aktivieren. Wenn die Schnittstelle ursprünglich mit HACS angelegt wurde, benötigst du dafür eine für tricoma erreichbare URL und ein API-Token. Die alte API-Konfiguration bleibt bei einer Migration für den Rückwechsel in tricoma gespeichert.

Ein Wechsel auf die API beendet die Kopplung nicht automatisch. Um die Verbindung zu entfernen, widerrufe sie in tricoma und entferne den zugehörigen Eintrag in Home Assistant. Bei einer Unterbrechung wird der WebSocket neu aufgebaut. Schaltbefehle werden nicht automatisch wiederholt.

## Updates und Hilfe

Erstelle vor einem Update eine Sicherung von Home Assistant. Installiere das Update über HACS oder ersetze bei manueller Installation den Integrationsordner durch den aus dem neuen Release. Starte Home Assistant anschließend neu und teste die bestehende Verbindung in tricoma.

Bei Problemen prüfe, ob die Zieladresse im Heimnetz erreichbar ist, der Kopplungscode noch gilt und das lokale Zugriffstoken gültig ist. Bei einer bestehenden Verbindung prüfe den Zeitpunkt des letzten erfolgreichen Zustandsabrufs in tricoma. Melde reproduzierbare Fehler im [Issue-Tracker](https://github.com/tricomaAI/tricoma.energy-HA-Integration/issues). Entferne vor dem Veröffentlichen alle Zugangsdaten, Kopplungscodes, Gerätekennungen und privaten Messwerte.
