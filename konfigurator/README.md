# Konfigurator VAULT

*English version: [README.en.md](README.en.md)*

## Instalacja

Bez instalacji można wypróbować wersję online (podgląd bez plików STL, generowania i przygotowania wydruku):
https://rawel2.github.io/Vault-Konfigurator-wydania/

Pobierz **`instaluj.bat`** z najnowszego wydania
(https://github.com/rawel2/Vault-Konfigurator-wydania/releases/latest) i uruchom go (`install.bat` to ta sama
instalacja z komunikatami po angielsku). Instalator wykona trzy kroki:

1. Sprawdzi Pythona 3.9+. Jeśli go brakuje, zaproponuje instalację przez winget albo otworzy python.org.
2. Zapyta o folder (domyślnie `%USERPROFILE%\VAULT`) i pobierze program do `...\konfigurator`.
   Obok utworzy foldery `vault` na pliki STL i `do_druku` na wyniki.
3. Zainstaluje `numpy`, utworzy skrót **Konfigurator VAULT** na pulpicie i uruchomi program.

### macOS i Linux

Pobierz **`install.sh`** z tego samego wydania i uruchom go w Terminalu:

```
bash install.sh
```

Albo jednym poleceniem, bez ręcznego pobierania:

```
curl -fsSL https://github.com/rawel2/Vault-Konfigurator-wydania/releases/latest/download/install.sh | bash
```

Instalator działa tak samo jak na Windows, a komunikaty wyświetla po polsku albo po angielsku według języka systemu.
Gdy brakuje Pythona, na Linuxie proponuje instalację menedżerem pakietów (apt, dnf, pacman, zypper), a na macOS otwiera
python.org. Gdy systemowy Python nie pozwala doinstalować numpy (Homebrew, nowe Debian/Ubuntu), program tworzy prywatne
środowisko `.venv` w swoim folderze; gdy domyślny Python zawodzi (np. 3.14/3.15 z Homebrew), próbuje innych
zainstalowanych wersji (3.13, 3.12…), a przy niepowodzeniu pokazuje koniec dziennika `numpy_instalacja.log`. Skrót: plik `Konfigurator VAULT.command` na pulpicie (macOS) albo wpis w menu
aplikacji (Linux). Program uruchamia też `./run.sh` w folderze `konfigurator`.

Przy pierwszym starcie program poprosi o folder z plikami STL VAULT. Gdy folder jest zły, poda odnośnik
do strony producenta. Od wersji 1.1.5 program sam sprawdza (raz na dobę, GitHub) nowszą wersję i proponuje
aktualizację jednym kliknięciem; można to wyłączyć w *Ustawieniach* (sekcja *Biblioteka plików*). Ręcznie: uruchom instalator
ponownie. Ustawienia zostają.
Pełna instrukcja ze zrzutami ekranu to `VAULT_instrukcja_PL.pdf` w wydaniu (źródło: `docs/instrukcja_pl.html`).

## Autorzy i prawa

- Autorzy programu: **rawel2** i **Claude** (Anthropic). Licencja programu: **MIT** (plik `LICENSE`);
  nie obejmuje materiałów USSA Design – szczegóły w `NOTICE.md`.
- System VAULT, jego projekt, pliki STL i instrukcje PDF należą do **USSA Design**. Pliki trzeba kupić u producenta:
  https://www.ussadesign.com/pages/vault. Program ich nie zawiera.
- Konfigurator jest nieoficjalnym narzędziem i nie jest powiązany z USSA Design.
- Udostępniane za zgodą USSA Design (październik 2026). Nadal nieoficjalne – USSA Design nie odpowiada za program ani go nie wspiera.

## Uruchamianie

Wymagania: Windows i Python 3.9+ z `numpy`. `uruchom.bat` sam znajduje Pythona i w razie potrzeby instaluje `numpy`.

Uruchom **`uruchom.bat`** (dwuklik). Startuje mały lokalny serwer i otwiera konfigurator
w przeglądarce. Okno konsoli musi zostać otwarte, póki pracujesz.
Samo `index.html` (dwuklik) też działa, ale bez kopiowania plików i tworzenia 3MF
(linki do instrukcji działają wtedy tylko, gdy biblioteka leży w `..\vault`).

Projekt zapisuje się w przeglądarce osobno dla każdego sposobu otwarcia (adresu).
Projekt z jednej wersji do drugiej przeniesiesz przyciskami *Zapisz/Wczytaj projekt* w menu *Projekt*.

Drugie uruchomienie `uruchom.bat`, gdy serwer już działa, nie startuje kolejnego serwera, tylko otwiera działający.

## Języki

Przełącznik **Język** w *Ustawieniach* (przycisk w prawym górnym rogu): *automatycznie* (według języka przeglądarki), *Polski*, *English*, *Deutsch*, *Français*, *Español*, *中文*.
Obok jest **Motyw**: *automatycznie* (jasny albo ciemny jak w systemie), *jasny*, *ciemny*.
Po angielsku są też komunikaty serwera i pliki wynikowe (`plates.txt`, `parts.csv`, `plate_NN.3mf`),
a CSV używa przecinka jako separatora i kropki dziesiętnej (tak samo po chińsku). Po polsku, niemiecku, francusku i hiszpańsku
CSV ma średniki i przecinek dziesiętny. Tłumaczenie niemieckie przygotował DocBig (https://github.com/DocBig);
francuskie, hiszpańskie i chińskie (od 1.1.32) – Claude, uwagi i poprawki mile widziane.

Tłumaczenia są w `tlumaczenia.js` (klucz to tekst polski). Kompletność sprawdzają
`python tools/sprawdz_tlumaczenia.py` oraz `tools/test_tlumaczen.js` (w konsoli przeglądarki).

## Biblioteka plików (STL/PDF)

Pliki VAULT (foldery `01. DRAWERS`, `02. SUSTAINERS`, `03. MODIFICATIONS` i instrukcje PDF) mogą leżeć
w dowolnym katalogu. Jego ścieżka jest zapisana w `ustawienia.json`. Domyślnie jest to `..\vault`.

- W konfiguratorze (uruchom.bat): *Ustawienia* (przycisk w prawym górnym rogu), sekcja **Biblioteka plików**. Wpisz ścieżkę (albo kliknij
  *Wybierz folder…*) i kliknij *Zmień i przeskanuj*. Po skanowaniu strona sama się odświeży.
- W konsoli: `python skanuj.py "D:\3d\pojemniki\vault"`.

Geometria jest pamiętana według ścieżek względem biblioteki, więc po przeniesieniu całego katalogu
w inne miejsce skanowanie trwa sekundy. Instrukcje PDF i obrazki z biblioteki są podlinkowane w *Ustawieniach*, w sekcji *Instrukcje*.
Folder na gotowe wydruki (domyślnie `do_druku`) zmienisz w tej samej sekcji: pole *Gotowe wydruki trafiają do*,
przyciski *Zmień* i *Wybierz folder…* (zapis w `ustawienia.json`, klucz `wyjscie`). Nie może leżeć w bibliotece
ani w folderze programu; brakujący folder program utworzy.

Program obsługuje obie wersje biblioteki USSA: z października 2026 i paczkę z poprawkami z 18.11.2026
(`Vault Archive_18.11.2026.zip` – rozpakuj ją do nowego folderu i wskaż go jako bibliotekę). Z nowej paczki bierze
pudełka szuflad „Upd”, prowadnice z folderu `S-M-L Runners`, nowy uchwyt wysuwany i wyższy uchwyt górny, a odnośniki
prowadzą do jednej instrukcji `Instructions Manual_14.11.26.pdf`.

### Naprawa siatek STL (`napraw_stl.bat`, macOS/Linux: `napraw_stl.sh`)

Wiele plików USSA ma błędy siatki (otwarte i nierozmaitościowe krawędzie, odwrócone ściany) i Bambu Studio
przy każdym wczytaniu proponuje „Napraw model”. `napraw_stl.bat` robi to raz dla całej biblioteki i zapisuje
**kopię biblioteki z naprawionymi plikami**; pliki bez błędów i PDF-y są kopiowane bez zmian. Potem wystarczy
wskazać nową kopię jako bibliotekę w *Ustawieniach* (sekcja *Biblioteka plików*).

```
napraw_stl.bat "D:\3d\pojemniki\vault2" "D:\3d\pojemniki\vault3"
```

Dwie metody naprawy (`--metoda`):

- **windows** (domyślna w Windows) – ta sama usługa Windows co „Napraw model” w Bambu Studio (API *3D Model Repair*,
  Windows 10/11). Naprawia wszystkie 310 plików z błędami, ale wolno: cała biblioteka ok. doby (szczegóły niżej).
- **numpy** (domyślna w macOS i Linuksie, w Windows `--metoda numpy`) – własna naprawa samym numpy: cała biblioteka
  ok. 2 godzin. Naprawia 308 z 310 plików; skrzynki S6 1F i 2F Module (ta sama ściana zapisana wielokrotnie) zostają
  bez zmian – metoda nigdy nie zapisuje pliku gorszego od oryginału.

Obie zachowują kształt: wymiary bez zmian, typowa odchyłka od oryginału 0–0,004 mm; większe tylko tam, gdzie
naprawa usuwa cienkie płaty bez objętości z oryginału (metoda numpy do 0,94 mm, Windows do 3,98 mm) albo łata
prawdziwą dziurę (S5 Roof, 0,8 mm). Na macOS i Linuksie: `./napraw_stl.sh` (`./repair_stl.sh`) z tymi samymi
argumentami – bierze Pythona przygotowanego przez `run.sh`. Przed naprawą każdego pliku z błędami pojawia się wiersz
„naprawiam: …”, więc widać, nad czym program pracuje.

Bez argumentów bierze bibliotekę z `ustawienia.json` i tworzy obok folder z końcówką `_naprawione`.
Opcje: `--procesy N` (domyślnie 2; duże moduły zajmują po kilka GB pamięci), `--wszystkie` (naprawiaj także pliki
bez wykrytych błędów), `--tylko tekst` (tylko pliki, których ścieżka zawiera tekst), `--pomin tekst` (pomiń pliki STL
z tekstem w ścieżce – moduły XL po 7 mln trójkątów trwają po ok. 1,5 godziny, więc `--pomin XL` oszczędza kilka godzin,
jeśli nie drukujesz XL). Opcje działają też po angielsku (`--workers`, `--all`, `--only`, `--skip`), a komunikaty są
w języku systemu (polski, angielski, niemiecki); `repair_stl.bat` to angielska nazwa tego samego skryptu. Cała biblioteka
metodą windows trwa ok. doby, metodą numpy ok. 2 godzin (22 h / 1,9 h na laptopie z Core Ultra 7, 2 procesy –
największe pliki idą pierwsze, więc na początku szacunek czasu jest zawyżony);
przerwane uruchomienie można wznowić – gotowe pliki są pomijane (`napraw_stl.json`). Wynik: `napraw_stl.csv` w folderze
docelowym (błędy przed i po, liczba trójkątów, czas). Potrzebne do metody windows pakiety `winrt-*` instalują się
same przy pierwszym uruchomieniu. Naprawione pliki są zapisywane ze środkiem bryły w punkcie (0,0,0): oryginały leżą 1–28 m od początku
układu, gdzie format STL (float32) ma krok ok. 0,001 mm i zlewałby mikrotrójkąty z naprawy; kształt i wymiary bez zmian. Sprawdzenie samych błędów bez naprawy: `python tools/sprawdz_stl.py`.

## Wizualizacja 3D

Przycisk **Wizualizacja 3D** w podglądzie zestawu otwiera wieżę w perspektywie, z wymiarami z plików STL.
Moduły, fronty (z zaślepkami, etykietą i zamkami skrzynek), pudełka, wieka, dachy, podstawa, stopki i koła mają kształt z Twoich plików STL (od 1.1.15): serwer
upraszcza siatki (moduł ~1 mln → ~100 tys. trójkątów) i zapamiętuje je w `siatki_cache/` – pierwsze otwarcie trwa
kilka sekund dłużej. Przełącznik *Kształty z plików STL* wraca do brył poglądowych.
Przeciągnij myszą, żeby obrócić widok, a kółkiem przybliżysz. Kliknięcie frontu wysuwa szufladę albo otwiera skrzynkę.
Przy systemowym ustawieniu „ogranicz ruch” szuflady, skrzynki i kamera zmieniają położenie od razu, bez animacji.
Dwuklik przywraca widok domyślny, a Esc zamyka okno.

- Gotowe widoki: przód, bok, 3/4, góra i tył. Jest też automatyczny obrót.
- Etykiety warstw i wymiary wieży w mm.
- Wszystkie zestawy obok siebie, jeśli projekt ma ich kilka.
- Kolory filamentu dla każdej grupy części (jak w „Kolorach części”): gotowe palety albo własne kolory. **Kolor kliknięciem** –
  kliknij część, a okienko z filamentami zmieni kolor jej grupy (z opcją „także do wydruku”).
- **Obok edytora** – okno 3D jako panel z prawej strony; każda zmiana w projekcie od razu przebudowuje widok.
- **Zdjęcie** – realistyczny obraz z miękkimi cieniami i światłem nieba (kilka sekund), potem *Zapisz PNG*.
- Zapis obrazu do PNG.

Wygląd i układ dodatków odwzorowują rysunki z instrukcji USSA. Koła stoją z tyłu, stopka z przodu, a uchwyt
wysuwany ma pręty z tyłu. Dachy, uchwyty, kręgosłup, pegboard, koła i stopki są narysowane w uproszczeniu. Potrzebna jest przeglądarka z WebGL 2,
czyli każda współczesna.

## Pojemniki gridfinity (zakładka „Pojemniki gridfinity”)

Własne pojemniki do płyt gridfinity w szufladach i skrzynkach. Ustawiasz szerokość i głębokość (w kratkach 42 mm),
wysokość (w jednostkach 7 mm), przegródki, półkę na etykietę (z tyłu, z przodu albo bez), zaokrąglone dno przy
przedniej ściance, rant do układania jeden na drugim i otwory na magnesy 6 × 2 mm. Pojemniki układasz w siatce płyty
każdej szuflady z wkładem gridfinity i każdej skrzynki z płytą osobno – w każdej warstwie, przy 2×S lewa i prawa
osobno (np. szuflada S4 – 3 × 4 kratki, z płytą z uchwytami 2 × 4). Do układu szuflady prowadzi przycisk „Pojemniki: ✎ N”
przy wkładzie w edytorze zestawu albo lista „Szuflada / skrzynka” w zakładce; są też układy własne dla szuflad spoza
projektu i kopiowanie pojemników z innego układu. Przeciągnij po wolnych kratkach, aby wstawić pojemnik, kliknij go,
aby zmienić. Bez myszy: klawiszem Tab przejdź do siatki – strzałki przesuwają kursor, Shift + strzałki zmieniają rozmiar, Enter
wstawia pojemnik albo wybiera ten pod kursorem, Delete usuwa (podpowiedź pod siatką). Wysokość jest ograniczona
do szuflady (1F – do 4 jednostek z rantem, 2F – 10, 4F – 24). Podgląd 3D pokazuje cały układ, szacunek filamentu
i czasu. **Pobierz wszystkie (ZIP)** zapisuje każdy rodzaj pojemnika raz z listą ilości, **Pobierz STL** – wybrany.
Układów może być kilka; zapisują się z projektem. Pojemniki z układów trafiają na listę części (grupa „Pojemniki
gridfinity”, z szacunkiem), do „Przygotuj wydruk” (pliki STL i płyty 3MF generuje program) i do widoku 3D – stoją
na płycie w wysuniętej szufladzie. Ilość: tyle, ile wynosi ilość zestawu (szufladę można
wyłączyć z listy); układ własny – ilość wpisana ręcznie. Wymiary są zgodne ze standardem gridfinity, więc pojemniki pasują też do
innych płyt.

Bryły liczy serwer biblioteką `manifold3d` (szczelne siatki, bez błędów w slicerze). `uruchom.bat` / `run.sh`
instalują ją same; bez niej zakładka jest wyłączona, a reszta programu działa (ręcznie: `pip install manifold3d`).

**Pojemniki z kieszeniami na przedmioty** (od 1.1.54): wybrany pojemnik → „rodzaj: na przedmioty (kieszenie)”. Wybierasz przedmiot
z listy (baterie AA, AAA, C, D, 9 V, CR123A, CR2032, ogniwa 18650 i 21700, bity 1/4″, karty SD i microSD, śruby M3–M8) albo
podajesz własny wymiar (okrągły, sześciokątny, prostokątny, śruba z łbem), liczbę sztuk, ułożenie na stojąco albo na leżąco
i napis. Program rozkłada kieszenie sam i mówi, jaki pojemnik wystarczy, gdy się nie mieszczą, albo że przedmiot jest za
wysoki do tej szuflady. Luz w kieszeni (domyślnie 0,5 mm) możesz zmienić. Kieszenie nie są jeszcze sprawdzone wydrukiem –
przed większym pojemnikiem wydrukuj mały, 1 × 1 kratka.

**Pojemniki na głowice Bambu Lab** (od 1.1.39): wybrany pojemnik → „rodzaj: na głowice Bambu Lab”. Dodajesz gniazda
na głowice standardowe (H2D, H2S, P2S, X2D), indukcyjne (H2C) i H3C z napisem, np. rozmiarem dyszy, oraz gniazda na
skarpety silikonowe. Głowice leżą czubkiem do przodu i wystają ok. 7 mm, napis jest przed czubkiem (wpuszczony w drugim
kolorze albo wklęsły). Gniazda sprawdzone wydrukami; pojemnik 3 × 2 kratki mieści 6 standardowych albo 7 indukcyjnych.
W szufladzie S można zamiast płyty gridfinity wybrać „Wkład: wkład na głowice Bambu Lab” – jeden wkład na całe pudełko
(S4: 12 standardowych albo 14 indukcyjnych), lista gniazd pod przyciskiem ✎ w edytorze zestawu. Wkład jest na liście
części, w widoku 3D i w „Składaniu”. Gniazdo H3C (wymiary ze wzoru uchwytu) nie jest jeszcze sprawdzone wydrukiem;
wkład S4 mieści 8 głowic H3C.

**Pudełka szuflad z płytą w dnie i bez otworów na piny:** w polu „Wkład” szuflady S, M albo L wybierz „gridfinity w dnie
pudełka (jedna część)” – konfigurator zrobi z pudełka USSA z Twojej biblioteki jedną część z płytą gridfinity wtopioną
w dno i otworami w dnie pod kieszeniami (mniej filamentu; pojemniki stoją jak na płycie). Ustawienia → „pudełka szuflad
bez otworów na piny (gdy bez przegródek)” – w szufladach bez przegródek Grid Dividers otwory w dnie są zalane. Pliki
powstają przy przygotowaniu wydruku (tylko na własny użytek); XL – bez zmian.

**Poprawki pasowania** (Ustawienia → Części i szacunek, od 1.1.48): *Zaślepki frontu* +1 / +2 / +3 % – zaślepka z Twojej
biblioteki szersza (Ø 9,94 / 10,04 / 10,13 zamiast 9,84 mm), żeby ciaśniej siedziała w pogłębieniu frontu Ø 10 mm;
*Pręty zawiasów skrzynek* +1 / +2 / +3 % – grubszy trzon pręta (Ø 7,98 / 8,06 / 8,14 zamiast 7,9 mm, łeb bez zmian), żeby
mniej latał w otworach zawiasów Ø 8,3 mm i nie wypadał. Na liście części i na płytach są wtedy części z poprawką (pomysł
z VAULTaway; tylko na własny użytek, jeszcze niesprawdzone wydrukiem).

## Etykiety z napisem (zakładka „Etykiety”)

> **Tylko na własny użytek.** Etykiety z napisem, fronty z logo, zmienione pudełka szuflad, części z poprawkami pasowania i naprawione siatki powstają z plików USSA z Twojej
> biblioteki, na Twoim komputerze – za zgodą USSA Design (listopad 2026) wyłącznie na Twój własny użytek. Nie udostępniaj
> ich ani nie sprzedawaj. Program ich nigdzie nie wysyła i nie zmienia oznaczeń USSA.

Etykiety do wnęk na frontach: `Label.stl` (szuflady, skrzynki 2F/4F) albo `Label for Sustainers.stl` (skrzynki 1F) z Twojej
biblioteki, z wypukłym napisem (do 3 linii; Enter albo `|`) i symbolem (371 do wyboru w 18 grupach: własne symbole złączek – śruby, łby, nakrętki,
kołki, narzędzia – i 325 ikon Material Icons: dom, kuchnia, warsztat, elektronika, biuro, ogród, hobby, zdrowie, podróże…). Podgląd pokazuje etykietę tak, jak będzie we froncie, i wysokość liter. „Pobierz 3MF” – wszystkie etykiety ułożone
na płytach drukarki z „Przygotuj wydruk”; „Pliki STL (ZIP)” – każda etykieta osobno. Etykiety z napisem trafiają też na
listę części zamiast tylu samo pustych. „Etykiety z projektu” dodaje po jednej etykiecie na każdy front szuflady
i skrzynki (z opisem miejsca) – wystarczy wpisać napisy; jeśli fronty bez napisu mają zostać bez etykiety, wyłącz puste
etykiety (przycisk „Nie drukuj pustych” albo Ustawienia). Etykiety przypisane do frontów widać też w oknie Wizualizacja 3D – z napisem
w kolorze liter. Drukuj licem do góry; drugi kolor napisu – w projekcie Bambu Studio
(„jeden projekt” w „Przygotuj wydruk”) zmiana filamentu na kolor napisu jest wpisana sama na pierwszej warstwie napisu,
w innych slicerach ustaw ją ręcznie na warstwie od wierzchu etykiety (ok. 2 mm). Styl wklęsły – napis wycięty w licu, plik leży licem do stołu (jeden kolor).
Czcionka: Barlow Semi Condensed (dołączona, licencja OFL; małe i wielkie litery, polskie znaki); chińskie znaki
z czcionki systemowej (Windows, macOS; w Dockerze WenQuanYi z obrazu). Bez biblioteki fonttools – prosta czcionka
kreskowa (wielkie litery).
Bogatszy edytor etykiet (więcej symboli, czcionki, wpuszczany drugi kolor): https://labels.vi-kan.net – przyjmuje też
oryginalny plik `Label.stl` z paczki USSA.

**Logo na frontach** (w tej samej zakładce, od 1.1.37): to samo logo na każdym froncie szuflad i skrzynek w projekcie –
napis (z symbolem), ikona albo własny plik SVG. Styl wpuszczony (drugi kolor równo z licem), wypukły albo wklęsły.
Logo stoi w prawym dolnym rogu frontu, na osi etykiety – to jedyne miejsce wolne na wszystkich frontach USSA – i ma
na wszystkich frontach projektu ten sam rozmiar: największy, jaki mieści się na każdym z nich (front S 1F – ok. 15 mm).
Na liście części fronty USSA zastępują fronty z logo (generuje je program z plików Twojej biblioteki); logo widać też
w widoku 3D i w zakładce „Składanie”.

## Przegródki szuflad Grid Dividers (zakładka „Przegródki”)

Przegródki USSA Grid Dividers wpinane w otwory w dnie pudełek szuflad (co 10,5 mm). W polu „Wkład” szuflady wybierz
„przegródki Grid Dividers” (wkład można ustawić osobno dla każdej szuflady w module), a w zakładce przeciągnij wzdłuż
rzędu albo kolumny otworów – program dobierze plik przegródki odpowiedniej długości, części brzegowe przy ściankach
i piny. Do tego własne elementy generowane przez program: łuki 90° i 180°, łączniki (krzyżak, trójnik, kątownik) na
skrzyżowaniach, krótkie przegródki (1–4 odstępy), części brzegowe na wymiar (dochodzą do ścianki) i piny z luzem
(domyślnie 0,2 mm; zamiast nich można wybrać piny USSA). Przegródki trafiają na listę części, do „Przygotuj wydruk”
i do widoku 3D; kolor – własny albo taki jak pojemniki gridfinity. Bez myszy: klawiszem Tab przejdź do siatki otworów –
strzałki przesuwają kursor (o jeden za skrajny otwór – ścianka), Enter na początku i na końcu wstawia przegródkę, łuk
i słupek – od razu w kursorze (łuk potem strzałkami i klawiszem R), spacja zaznacza element pod kursorem.

**Słupki** (od 1.1.39): pionowe słupki w otworach dna (Ø 8, 12 albo 16 mm, wysokość pełnej szuflady 1F, 2F albo 4F)
na 1 pin (okrągła podstawa 3 mm), 4 albo 5 pinów (podstawa 7 mm z krótkimi pinami) – w zakładce „Przegródki”,
„Rysuj: słupek”. Sprawdzone wydrukiem.

## Przygotowanie wydruku (zakładka „Przygotuj wydruk”)

Tworzy folder `do_druku/<nazwa projektu>/`, a w nim:
- `stl/`: kopie potrzebnych plików z ilością w nazwie, np. `2x S3 Box 1F.stl`,
- `3mf/plyta_NN.3mf`: części rozmieszczone na stole wybranej drukarki, jeden plik na płytę.
  Części z TPU (opony) trafiają na osobne płyty. Część większa niż stół dostaje płytę `_ZA_DUZE`.
- `3mf/plyty.txt`: zawartość każdej płyty z szacowanym czasem i filamentem,
- `lista.csv`: ta sama lista co eksport CSV.

**Kolory części** (sekcja w „Przygotuj wydruk”): kolor dla grupy części – moduły, fronty i zaślepki, pudełka szuflad,
wieka, dachy, wkłady gridfinity, przegródki, etykiety, uchwyty, modyfikacje, drobne części, opony – z palety kolorów
Bambu Lab albo własny; „Wklej kolory z widoku 3D” przenosi kolory palety z okna Wizualizacja 3D. Pole *Filamenty Bambu Lab*
wybiera linię, z której są kolory: PLA Basic, PLA Matte, PLA Silk, PLA Tough+, PETG HF, PETG Basic, ABS, ASA, TPU (opony –
zawsze TPU 95A HF); nazwy i kolory jak w Bambu Studio (`filamenty.js`, generuje `tools/filamenty_bambu.py`). Profil
filamentu w projekcie slicera zostaje PLA Basic / TPU – inny ustawiasz w slicerze.
Części w różnych kolorach trafiają na osobne płyty (`plyta_03_czarny.3mf`). W projekcie Bambu Studio kolory są
kolejnymi filamentami PLA Basic (od 1.1.14, wzorem projektów VAULTaway), a w Anycubic Slicer Next i Qidi Studio każdy
kolor ma osobny projekt. W podglądzie 3D paleta *kolory części* pokazuje moduły, fronty
i pudełka w tych kolorach. Pomysł: zgłoszenie nr 5 od rpr69.

**Jeden projekt Bambu Studio** (drukarki Bambu Lab, opcja pod „utwórz płyty 3MF”): zamiast plików `plyta_NN.3mf`
powstaje `3mf/projekt_bambu.3mf` ze wszystkimi płytami. Otwierasz go przez *Plik → Otwórz projekt*: płyty,
drukarka, proces (0.20mm Standard) i filament (PLA Basic) są już ustawione jako profile systemowe. Opony z TPU
trafiają do osobnego projektu `projekt_bambu_TPU.3mf` (filament TPU 95A HF) . Projekt nie jest centrowany, więc w H2D/H2C części leżą we wspólnym zasięgu obu dysz (300×300 mm),
a duża część na osobnej płycie ma filamenty przypisane do lewej dyszy (pomysł: zgłoszenie nr 3 od rpr69).
Projekt ma nazwy profili danego slicera – w innym (np. OrcaSlicer) wybierz po otwarciu swoją drukarkę z listy albo
użyj osobnych plików 3MF (zgłoszenie nr 6).
Tak samo dla **Anycubic Kobra S1 Max, Kobra S1 i Kobra 3 Max (V1 i V2)**: `3mf/projekt_anycubic.3mf` dla Anycubic Slicer Next (2.0 lub nowszy) z profilami
0.20mm Standard i Anycubic PLA (opony: Anycubic TPU / TPU 95A w `projekt_anycubic_TPU.3mf`) oraz dla **Qidi Q2**:
`3mf/projekt_qidi.3mf` dla Qidi Studio z profilami 0.20mm Standard @Q2 i QIDI PLA Basic (opony: QIDI TPU 95A-HF).

Pliki 3MF otwierasz w Bambu Studio, OrcaSlicer albo PrusaSlicer, a profil, filament i podpory
ustawiasz w slicerze. Części zostają w orientacji z plików STL.
Istniejący folder nie jest nadpisywany: kolejne przygotowanie tworzy np. `projekt (2)`.
W trakcie przygotowania widać pasek postępu (kopiowanie STL, potem kolejne siatki płyt 3MF).
Porządek w folderze wyników (od 1.1.19): opcja *najpierw wyczyść folder wyników* przy przygotowaniu wydruku albo
przycisk *Wyczyść* obok folderu wyników w *Ustawieniach* (sekcja *Biblioteka plików*). Usuwane są tylko foldery wyników
konfiguratora – od 1.1.35 każdy ma ukryty znacznik `.vault-wynik`; inne pliki i foldery w tym katalogu zostają. Starsze
wyniki (bez znacznika) program tylko wymienia – usuń je ręcznie. Folderem wyników nie może być korzeń dysku ani folder domowy.

Płetwy podporowe (od 1.1.52, jeszcze nie sprawdzone wydrukiem): opcja *płetwy podporowe dla wysokich części*. Części
co najmniej 150 mm wysokie i 3,5 raza wyższe niż grube (moduły i podstawy 5–7 stojące na tylnej ściance, połówki pudełek
XL6/XL7; bez Manual Supports – to zwężające się kolce) dostają w płytach 3MF trójkątne płetwy 2 mm po cienkich stronach, 0,3 mm od powierzchni
i połączone z nią cienkimi mostkami co 20 mm. To dodatkowa część tego samego obiektu (w projekcie Bambu Studio z brimem).
Po wydruku płetwy się odłamuje; kopie STL zostają bez zmian. Pomysł z VAULTaway.

Bez serwera: przycisk *Pobierz zlecenie (JSON)*, potem `python druk.py vault-zlecenie.json`.

### Drukarki (`drukarki.js`)

Obszary druku pochodzą z profili Bambu Studio. W drukarkach dwudyszowych (H2D, H2C, X2D)
każda dysza ma inny zasięg w osi X.

**Ważne:** Bambu Studio przy otwieraniu pliku 3MF spoza Bambu przesuwa całą grupę części
na środek stołu. Dlatego program układa każdą płytę od razu wyśrodkowaną i używa tylko części
obszaru symetrycznej względem środka stołu:
- H2D i H2C: przyjęty obszar 325×300 mm (zasięg jednej dyszy) na środku stołu. 300 mm głębokości
  omija strefę przy tylnej krawędzi. Szeroka płyta może po imporcie zachodzić na pas jednej dyszy;
  wtedy przesuń grupę w bok o kilkanaście mm albo przypisz filament do odpowiedniej dyszy.
- X2D: obie dysze X 20,5–235,5 (215×256), tylko lewa X 0–256 (256×256).
- H3C i A2L: cały stół 330×320 mm, wysokość 325 mm (H3C – jedna głowica z magazynkiem dysz). Moduły XL (339,6 × 319,7 mm)
  się na nim nie mieszczą – tak jak na H2D i H2C.

Przy wariancie „tylko lewa dysza” trzeba w slicerze przypisać filament do lewej dyszy.
Strefy wykluczone (np. wykrywanie owijania przy tylnej krawędzi H2S/H2D/H2C, róg X1/P1) są omijane.
Nową drukarkę dodasz, dopisując wpis do `drukarki.js`.
Spoza Bambu Lab: Prusa Core One i MK4, Elegoo Centauri Carbon / Carbon 2, Anycubic Kobra S1, Kobra S1 Max i Kobra 3 Max (V1, V2), Qidi Q2, Snapmaker U1
i LightMake L4 (354×370 mm – obszar użytkowy podany przez producenta). U1 i L4 mają po 4 głowice; program traktuje
je jak jedną.

**Serwer w sieci / Docker:** domyślnie serwer słucha tylko na 127.0.0.1. `VAULT_BIND=0.0.0.0` udostępnia go w sieci
(np. obraz Dockera DocBiga – projekt społeczności, sam pobiera najnowsze wydanie:
https://github.com/DocBigs-Lab/vault-konfigurator-docker). Serwer nie ma logowania,
a API przyjmuje tylko adresy `127.0.0.1`/`localhost`; inne adresy, pod którymi otwierasz konfigurator, dopisz w
`VAULT_HOSTS` (np. `VAULT_HOSTS=nas.local:8766,192.168.1.5:8766`). Używaj tylko w zaufanej sieci.

### Docker i Synology (folder `docker/`)

Gotowy obraz dla Dockera i Synology Container Managera: `docker/Dockerfile`, `docker-entrypoint.sh`,
`docker-compose.yml` i `.dockerignore` (są w repozytorium i w paczce wydania). Obraz pobiera przy budowaniu najnowsze
wydanie, a program trzyma w osobnym wolumenie razem z ustawieniami, pamięcią geometrii i siatkami 3D, więc przebudowa
obrazu (aktualizacja) niczego nie kasuje. Pasek „Dostępna nowa wersja” działa też w kontenerze.

1. Na NAS-ie (File Station) utwórz folder projektu, np. `docker/vault`, i skopiuj do niego te cztery pliki.
   Obok nich wgraj swoją bibliotekę USSA jako `vault2` (kilkanaście GB – najlepiej przez udział SMB) i utwórz puste
   foldery `konfigurator` (program i dane) i `do_druku` (wyniki) – Docker na Synology nie tworzy ich sam
   („Bind mount failed: … does not exist”).
2. W `docker-compose.yml` wpisz w `VAULT_HOSTS` adresy, pod którymi będziesz otwierał konfigurator
   (np. `192.168.1.50:8766,nas.local:8766`), ewentualnie język (`LANG`) i strefę czasową.
3. Container Manager → *Projekt* → *Utwórz*: nazwa `vault`, ścieżka = folder projektu, źródło „Użyj istniejącego
   docker-compose.yml”. Budowa obrazu trwa kilka minut (NAS pobiera obraz Pythona, numpy i paczkę programu).
4. Otwórz `http://<adres NAS>:8766/konfigurator/index.html`. Przy pierwszym uruchomieniu program pokaże okno
   biblioteki ze ścieżką `/vault/vault2` (tak biblioteka nazywa się wewnątrz kontenera) – kliknij *Zmień i skanuj*.
   Pamięć geometrii jest w paczce, więc skan biblioteki USSA z 2026-10 zajmuje chwilę (procesor NAS-a tylko czyta rozmiary plików).
5. Kształty do widoku 3D NAS liczy przy pierwszym otwarciu każdej części (moduł XL kilkadziesiąt sekund na
   DS420+). Jeśli masz już konfigurator na komputerze, skopiuj z jego folderu `siatki_cache` (i `geometria_cache.json`,
   gdy skanowałeś inną bibliotekę niż z paczki) do `docker/vault/konfigurator/` na NAS-ie – pliki są kluczowane
   ścieżką względną i rozmiarem, więc pasują na każdym komputerze.

Aktualizacja do nowego wydania: w Container Managerze *Projekt → Kompiluj* (albo `docker compose build --pull
--no-cache` i `docker compose up -d`). Bez pulpitu na NAS-ie przyciski *Otwórz folder* i *Wybierz folder…* nie są pokazywane
(od 1.1.19); wyniki bierz z udziału `do_druku` albo przyciskiem **Pobierz ZIP** (cały folder wyniku jako archiwum). Pliki tworzone przez kontener są zapisywane z pełnymi
uprawnieniami, żeby dało się je usuwać przez SMB. Bez Container Managera (modele ARM „j”) zostaje uruchomienie
`run.sh` na innym komputerze z udziałem NAS-a jako biblioteką. Pierwowzór obrazu: DocBig
(https://github.com/DocBigs-Lab/vault-konfigurator-docker, projekt społeczności).

- **Kreator wieży** (przycisk *Kreator…* przy zestawach, a w nowym projekcie karta *Pierwszy raz tutaj?*): pięć kroków –
  szablon (pusta wieża, biurko, warsztat na kółkach, skrzynka narzędziowa, biurko z gridfinity, przy drukarce Bambu Lab
  z wkładem na głowice, pod blat), szerokość i głębokość, warstwy od spodu,
  dach i dodatki (też kluczyk – zwykły albo ukryty), podsumowanie z liczbą wydruków, czasem i filamentem. Po prawej podgląd
  na żywo. *Utwórz i dalej* prowadzi przez całą resztę: kolory części (gotowe palety z filamentów Bambu Lab), etykiety
  i logo, drukarka, przygotowanie wydruku (z postępem i folderem wyniku) i składanie. Gotowy zestaw dalej zmieniasz
  w edytorze (wkłady i pojemniki gridfinity, przegródki skrzynek, pegboard).
- **Pomoc**: przycisk *Pomoc* w nagłówku (kroki pracy z przejściem do właściwego miejsca, skróty, obsługa myszy w widoku 3D);
  znak **?** przy opcjach pokazuje krótkie wyjaśnienie (najedź, kliknij albo Tab).
- **Klawiatura i czytnik ekranu**: pola i przyciski mają nazwy, pierwszy Tab pokazuje link *Przejdź do treści*, a siatki
  pojemników i przegródek obsługuje się też klawiaturą. Otwarta zakładka jest w adresie strony (np. `…/index.html#job`) –
  taki link otwiera od razu tę zakładkę, a *Wstecz* w przeglądarce wraca do poprzedniej.
- **Cofnij / Ponów**: strzałki w nagłówku albo *Ctrl+Z* / *Ctrl+Y* (poza polami tekstowymi). Usunięcie zestawu, warstwy,
  pojemnika czy etykiety pokazuje na dole komunikat z przyciskiem *Cofnij* – bez okien „Na pewno?”.
- **Zestawy**: każdy zestaw to jedna wieża o wspólnej głębokości. Ilość mnoży cały zestaw.
- **Warstwy**: warstwa 1 to spód i wyznacza szerokość. Szuflady mogą mieć kilka frontów w jednym module (np. 4F jako 2F / 1F / 1F).
  **XL² odwrócony** (szuflada M po lewej, S po prawej) – program tworzy moduł z pliku XL² z Twojej biblioteki: wnętrze
  w lustrze, a ząbki i listwy na styku z sąsiednimi warstwami zostają jak w oryginale (samo lustro w slicerze nie pasuje
  do zwykłych warstw XL). Część tylko na własny użytek; wydrukiem jeszcze niesprawdzona.
- **Modyfikacje**: podstawa z kołami i stopką albo z kółkami meblowymi (Casters Mode), kręgosłup, pegboard, uchwyt stały
  i wysuwany, uchwyty ścienne (pegboard i uchwyt stały wymagają kręgosłupa, uchwyt ścienny idzie w jego miejsce).
  Zawiasy skrzynek wystają z tyłu i skrzynka otwiera się do tyłu, dlatego kręgosłup (z pegboardem i uchwytem stałym)
  jest tylko na warstwach szuflad pod pierwszą skrzynką, a uchwyt wysuwany i ścienny – tylko w wieży bez skrzynek.
- **Wybrany zestaw albo cały projekt**: przy kilku zestawach nad zakładkami jest przełącznik *Zakładki pokazują: <nazwa zestawu> / Cały projekt*.
  Domyślnie wszystko (listy części, pojemniki, przegródki, etykiety, przygotowanie wydruku, składanie) dotyczy zestawu zaznaczonego po lewej;
  *Cały projekt* łączy wszystkie zestawy, np. w jedno zlecenie druku. Kolory części i licznik wydrukowanych są wspólne dla projektu.
- **Wynik**: zakładki w kolejności pracy – *Do druku* (pliki STL z ilościami, kliknięcie otwiera plik, po najechaniu – miniatura części z wymiarami; po przygotowaniu wydruku kolumna *Płyta* – na której płycie 3MF jest część, a przyciski *Wydrukowane płyty* jednym kliknięciem doliczają do licznika wszystkie części z płyty) i *Niedrukowane* (śruby, pręty, łożyska; haczyk *kupione* przy pozycji, licznik zakupów i *Kopiuj listę zakupów* – to, co zostało do kupienia, do schowka), potem opcjonalne *Pojemniki gridfinity*, *Przegródki* i *Etykiety*, *Przygotuj wydruk* i *Składanie* (kroki od spodu wieży: części, śruby i strony instrukcji USSA na jedną wieżę, z etykietami i pojemnikami danej szuflady; zrobione kroki odhacza się i zapisują z projektem). Na dole zakładek przyciski *Następny krok*. Gdy części mają różne kolory (albo są opony z TPU), nad listą jest *Filament według koloru* – ile którego potrzeba i ile zostało do wydruku. Eksport CSV (przy listach części) otwiera się w Excelu (po polsku rozdzielany średnikami).
- **Dodatkowe pliki**: ręczne dopisanie dowolnego STL, np. podpór ręcznych (Manual Supports).
- **Akcesoria pegboardu** (pod „Dodatkowymi plikami”, gdy w bibliotece jest paczka USSA `261020_PEGBOARD_USSA.rar` rozpakowana
  do folderu biblioteki – folder `PEGBOARD` – i biblioteka jest ponownie zeskanowana): haczyki A–I (20–100 mm), pojemniki,
  tace i płytki w 4 głębokościach i 5 szerokościach (z 2 haczykami do pojemnika), uchwyty 37 mm – pojedynczo z podglądem
  albo **gotowymi zestawami** (warsztat na początek, śrubokręty i szczypce, drobne części, kable i taśmy, klucze i bity;
  też w kreatorze, krok „Dodatki”). Panel otwiera przycisk „Akcesoria pegboardu…” (też w edytorze przy pegboardzie). Trafiają na listę części
  w grupie „Akcesoria pegboardu” z opisem rozmiaru; haczyk G dodaje śrubę M3 do „Niedrukowanych”. Rysunki wariantów –
  `PEGBOARD LIBRARY.pdf` w paczce.
- **Udostępnianie projektu** (menu *Projekt*, od 1.1.48): *Kopiuj link do projektu* – link do wersji online (https://rawel2.github.io/Vault-Konfigurator-wydania/) z całym projektem w samym adresie (zestawy, kolory, pojemniki, przegródki, etykiety; bez postępu druku, zakupów i drukarki – nic nie trafia na serwer); *Kopiuj kod projektu* – to samo jako tekst; *Wczytaj z linku albo kodu…* – wklejony link albo kod. Otwarty link niczego nie nadpisuje sam: pasek pyta, czy wczytać (poprzedni projekt wraca przez *Cofnij*, można go też najpierw zapisać). Link ponad 2000 znaków nie zmieści się w wiadomości na Discordzie – wtedy wyślij plik projektu.
- Projekt zapisuje się automatycznie w przeglądarce. *Zapisz/Wczytaj projekt* w menu *Projekt* robią kopię do pliku JSON (w Chrome i Edge zapis pyta o plik, więc można nadpisać poprzedni; w innych przeglądarkach nazwa pliku ma datę i godzinę). Wczytany plik zastępuje cały poprzedni projekt. *Nowy projekt* w tym samym menu zaczyna od zera (poprzedni wraca przez *Cofnij*). Lewą kolumnę (zestawy, dodatkowe pliki) zwija przycisk «, żeby edytor i wynik miały więcej miejsca.

## Szacunek czasu druku i filamentu

- Wartości z arkusza USSA (Bambu Lab H2S, basic settings) dotyczą modułów, pudełek, frontów, wiek, prowadnic, sprężyn i kluczyków. Oznaczone są ●.
- Pozostałe pliki są szacowane modelem dopasowanym do arkusza: objętość + powierzchnia z pliku STL. Oznaczone są ○.
- *Mnożnik czasu* przelicza czasy na inną drukarkę lub profil. *Filament zł/kg* liczy koszt materiału.
- Podpory, wymiany płyty i odpady nie są wliczone.

## Odświeżanie danych

Gdy w bibliotece pojawią się nowe pliki STL: *Przeskanuj* w *Ustawieniach* albo `python skanuj.py`.

`skanuj.py` liczy geometrię tylko nowych plików (pamięć podręczna: `geometria_cache.json`)
i na koniec uruchamia `kalibruj.py`, który łączy ją z arkuszem `dane/ussa_print_data.json` i zapisuje `dane_druku.js`.

## Kopia zapasowa

- GitHub (prywatne): https://github.com/rawel2/Vault-Konfigurator – po zmianach `git commit` i `git push`.
- Dropbox: `python kopia.py` tworzy `D:\Dropbox\pojemniki\RRRR-MM-DD\` (historia git .bundle, pliki .zip, CZYTAJ.txt);
  `python kopia.py --nadpisz` zastępuje dzisiejszą kopię nową zamiast tworzyć `_2`, `_3`…
- Biblioteka VAULT (STL/PDF) nie trafia ani do repo, ani do kopii programu, bo licencja USSA zabrania
  udostępniania plików. Jej kopia to `D:\Dropbox\pojemniki\261020_VAULT_USSA.rar`.

Pozycje oznaczone w wyniku jako „do weryfikacji” to ilości, których instrukcja nie podaje wprost
(akcesoria L², łączniki wiek/podstaw, uchwyty ścienne, kręgosłup uniwersalny).
