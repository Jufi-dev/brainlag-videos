# Brain Lag – Shorts-Generator

Erzeugt Quiz-Shorts (1080x1920, ~28 Sekunden, mit Countdown-Ticks und Auflösungs-Sound).

## Einrichten (einmalig, Windows)
1. Python 3 installieren (python.org, Haken bei „Add to PATH“).
2. ffmpeg installieren: `winget install ffmpeg` (danach Terminal neu öffnen).
3. Im Ordner: `pip install -r requirements.txt`

## Videos erzeugen
```
python make_short.py quizzes/week1.json            # alle Sets
python make_short.py quizzes/week1.json 03-logic   # nur eins
```
Die Videos landen in `output/`.

## Neue Quizze
Kopiere `quizzes/week1.json` (z. B. nach `week2.json`) und ändere die Fragen.
Pro Set: `id`, `category`, genau 3 Fragen. Pro Frage: `q`, 4 `options`,
`answer` (Index der richtigen Antwort: 0 = A, 1 = B, 2 = C, 3 = D) und `explain` (ein kurzer Satz).
Tipp: Die richtige Antwort nicht immer an dieselbe Stelle setzen.

Farben und Zeiten (Denkzeit, Auflösung) stehen oben in `make_short.py`.
Schriften: Archivo Black und Space Grotesk (SIL Open Font License, frei nutzbar).
