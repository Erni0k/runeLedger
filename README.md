# runeLedger

Dzieli kolekcję kart Riftbound wyeksportowaną z Piltover Archive (CSV) na karty do zatrzymania i bulk.

Karta trafia do **keep**, jeśli:

- jest **wartościowa**: kosztuje co najmniej `--min-value` (domyślnie 2 zł). Zostają wszystkie kopie.
- jest **grywalna**: występuje w co najmniej `--min-play-rate` procent decków turniejowych z ostatnich `--days` dni (domyślnie 3% i 60 dni). Zostaje tyle kopii, ile wchodzi do decka (3, dla legend i battlefieldów 1, dla run 12), w pierwszej kolejności najdroższe. Nadmiarowe kopie idą do bulku.

Wszystko inne trafia do **bulk**.

## Wynik

Obok pliku CSV (albo w `-o folder`) powstają:

- `<nazwa>-keep.xlsx` i `<nazwa>-bulk.xlsx`: **do czytania**. Karty są pogrupowane w kolejności Legends, Battlefields, Fury, Calm, Mind, Body, Chaos, Order, Multi & Colorless, Runes, Tokens. W każdej grupie są posortowane od najdroższej, a gruba linia oddziela kolejne grupy. Każda karta ma typ, domenę, cenę, procent grywalności i powód decyzji, a filtr w nagłówku pozwala pokazać jedną grupę.
- `<nazwa>-stats.xlsx`: statystyki kolekcji w arkuszach:
  - **Overview**: liczba kart, unikatów i foili, wartość całej kolekcji oraz części keep i bulk, ile kart zostało jako wartościowe, a ile jako grywalne, źródła danych
  - **Groups**, **Sets**, **Rarities**: liczba kart, keep/bulk i wartość w podziale na grupy, zestawy i rzadkość
  - **Most valuable**: 20 najdroższych kart
  - **Most played**: 20 Twoich kart najczęściej granych w turniejach (tylko z kluczem TopDeck.gg)
- `<nazwa>-piltover-import\keep.csv` i `bulk.csv`: **tylko do importu w Piltover Archive**. Mają dokładnie ten sam format co eksport, zmienia się tylko ilość. W polskim Excelu otworzą się jako jedna kolumna, bo Excel oczekuje średników, a Piltover przecinków.

## Źródła danych

- Typ karty i domena: TCGplayer przez [tcgcsv.com](https://tcgcsv.com), dopasowane po numerze karty.
- Ceny: domyślnie **Cardmarket**, czyli trend z publicznego cennika (price guide), osobno dla foil i non-foil, w euro. Cardmarket nie podaje numerów kart, więc karta jest dopasowywana po nazwie w edycji Cardmarketu, która ma najwięcej wspólnych nazw z danym zestawem. Jeśli jest kilka wersji o tej samej nazwie (np. zwykła i alt-art), wersja Standard dostaje najtańszą, a pozostałe najdroższą. Z opcją `--prices tcgplayer` ceny pochodzą z TCGplayera (rynek amerykański, w dolarach). Ceny są przeliczane po średnim kursie NBP.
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
- `--prices tcgplayer`: ceny z TCGplayera zamiast z Cardmarketu
- `--currency EUR` albo `--currency USD`: waluta wyniku (wtedy `--min-value` też jest w tej walucie)
- `--min-value 5`: próg wartości karty
- `--min-play-rate 5`: próg grywalności w procentach
- `--days 30`: z ilu ostatnich dni brać turnieje
- `--min-players 16`: licz tylko turnieje z co najmniej tyloma graczami (domyślnie wszystkie, łącznie z małymi lokalnymi eventami)
