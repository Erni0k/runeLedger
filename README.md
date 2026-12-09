# runeLedger

Dzieli kolekcję kart Riftbound wyeksportowaną z Piltover Archive (CSV) na karty do zatrzymania i bulk.

Karta trafia do **keep**, jeśli:

- jest **wartościowa**: kosztuje co najmniej `--min-value` (domyślnie 2 zł). Zostają wszystkie kopie.
- jest **grywalna**: występuje w co najmniej `--min-play-rate` procent decków turniejowych z ostatnich `--days` dni (domyślnie 3% i 60 dni). Zostaje tyle kopii, ile wchodzi do decka (3, dla legend i battlefieldów 1, dla run 12), w pierwszej kolejności najdroższe. Nadmiarowe kopie idą do bulku.

Wszystko inne trafia do **bulk**.

## Wynik

Obok pliku CSV (albo w `-o folder`) powstają:

- `<nazwa>-keep.csv` i `<nazwa>-bulk.csv`: te same kolumny co eksport z Piltover Archive, ze zmienioną ilością, plus kolumny `Group`, `Price`, `Play %` i `Reason`
- `<nazwa>-sorted.xlsx`: podsumowanie oraz arkusze Legends, Battlefields, osobne dla każdej domeny (Fury, Calm, Mind, Body, Chaos, Order), Multi & Colorless, Runes i Tokens. Karty są posortowane od najdroższej, a karty do zatrzymania podświetlone na zielono.

## Źródła danych

- Typ karty, domena i cena: TCGplayer przez [tcgcsv.com](https://tcgcsv.com) (cena rynkowa, osobno foil i non-foil). Ceny są przeliczane na PLN po średnim kursie NBP.
- Grywalność: decklisty z zakończonych turniejów. Data provided by [TopDeck.gg](https://topdeck.gg).

Do grywalności potrzebny jest darmowy klucz API TopDeck.gg, który wygenerujesz na <https://topdeck.gg/developers>. Bez klucza skrypt dzieli karty tylko po cenie. Skopiuj `.env.example` do `.env` i wpisz w nim klucz:

```
TOPDECK_API_KEY=twój-klucz
```

Plik `.env` jest w `.gitignore`, więc klucz nie trafi do repo. Zamiast pliku możesz też ustawić zmienną środowiskową `TOPDECK_API_KEY`. Pobrane statystyki są zapisywane na dany dzień w `.cache/`, więc kolejne uruchomienia tego samego dnia nie odpytują już API.

## Instalacja

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Użycie

```powershell
.venv\Scripts\python -m runeledger "C:\ścieżka\piltover-collection.csv"
```

Opcje:

- `-o folder`: gdzie zapisać wynik
- `--currency USD`: ceny w dolarach (wtedy `--min-value` też jest w USD)
- `--min-value 5`: próg wartości karty
- `--min-play-rate 5`: próg grywalności w procentach
- `--days 30`: z ilu ostatnich dni brać turnieje
- `--min-players 16`: licz tylko turnieje z co najmniej tyloma graczami (domyślnie wszystkie, łącznie z małymi lokalnymi eventami)
