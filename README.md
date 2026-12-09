# runeLedger

Segreguje kolekcję kart Riftbound wyeksportowaną z Piltover Archive (CSV) do pliku Excel.

Arkusze:

- **Summary**: liczba kart i wartość każdej grupy
- **Legends**, **Battlefields**
- **Fury**, **Calm**, **Mind**, **Body**, **Chaos**, **Order**: karty jednej domeny
- **Multi & Colorless**: karty dwudomenowe (np. Signature Spell) i bezkolorowe
- **Runes**, **Tokens**
- **Unmatched**: karty, których nie udało się znaleźć (pojawia się tylko, gdy takie są)

W każdym arkuszu karty są posortowane od najdroższej. Karty warte co najmniej `--valuable` (domyślnie 10) za sztukę są podświetlone.

Typ karty, domena i cena pochodzą z TCGplayer przez [tcgcsv.com](https://tcgcsv.com) (cena rynkowa w USD, osobno dla foil i non-foil). Ceny są przeliczane na PLN po średnim kursie NBP z dnia uruchomienia.

## Instalacja

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Użycie

```powershell
.venv\Scripts\python runeledger.py "C:\ścieżka\piltover-collection.csv"
```

Wynik zapisuje się obok pliku CSV jako `<nazwa>-sorted.xlsx`.

Opcje:

- `-o plik.xlsx`: inna ścieżka wyniku
- `--currency USD`: ceny w dolarach zamiast PLN
- `--valuable 5`: próg podświetlania wartościowych kart
