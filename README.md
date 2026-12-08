# najtanszycatering.pl

Statyczna strona porównująca ceny cateringów dietetycznych.

## Aktualizacja cen

1. Popraw liczby w `data/caterings.json`. Wpisuj tylko ceny potwierdzone w oficjalnym cenniku marki i zawsze uzupełniaj `pricing_url` oraz `accessed`.
2. Zmień datę `UPDATED_ISO` i `UPDATED_TXT` w `build.py`.
3. Uruchom `python3 build.py`. Gotowa strona trafi do katalogu `docs/`, z którego publikuje GitHub Pages.

## Ustawienia (`config.json`)

- `publisher`: dane wydawcy wyświetlane w stopce, na stronie „O nas” i w polityce prywatności.
- `excluded_brands`: marki pominięte w zestawieniach.
- `price_verified_override`: marki oznaczone w danych do ręcznej weryfikacji, których cenę mimo to publikujemy.
- `promo_excluded`: marki, których promocji nie pokazujemy.
- `disclosure`: zdanie o powiązaniach z branżą (strona „O nas”).
- `gsc_verification`: kod weryfikacyjny Google Search Console (meta tag).

## Publikacja

GitHub Pages publikuje katalog `docs/` z gałęzi `main` pod domeną najtanszycatering.pl (plik `docs/CNAME`). Po każdej zmianie danych uruchom `python3 build.py` i wypchnij zmiany.
