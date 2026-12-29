"""Lista filamentów Bambu Lab do wyboru kolorów części (filamenty.js).

Czyta filaments_color_codes.json z Bambu Studio (kolory i nazwy en/de/fr/es/zh) i zapisuje filamenty.js z jednolitymi
kolorami wybranych linii. PLA Basic jest w index.html (COLOR_PALETTE, nazwy przez tr()) – tu go nie ma. Polskie nazwy
z tabeli PL poniżej (nowa nazwa w Bambu Studio → dopisz ją, skrypt kończy się błędem).

    python tools/filamenty_bambu.py ["ścieżka\\filaments_color_codes.json"]

Zgłoszenie nr 9 (lista filamentów Bambu), 2026-11-07.
"""
import json
import sys
from pathlib import Path

KAT = Path(__file__).resolve().parent.parent
ZRODLO = Path(r"C:\Program Files\Bambu Studio\resources\profiles\BBL\filament\filaments_color_codes.json")
LINIE = ["PLA Matte", "PLA Silk", "PLA Tough+", "PETG HF", "PETG Basic", "ABS", "ASA", "TPU 95A HF", "TPU for AMS"]
JEZYKI = ["en", "de", "fr", "es", "zh"]
PL = {
    "Apple Green": "jabłkowozielony", "Ash Gray": "popielaty", "Azure": "lazurowy", "Bambu Green": "zielony Bambu",
    "Beige": "beżowy", "Black": "czarny", "Blue": "niebieski", "Bone White": "kremowobiały", "Bright Green": "jaskrawozielony",
    "Caramel": "karmelowy", "Charcoal": "węglowy", "Copper": "miedziany", "Cream": "kremowy", "Cyan": "cyjan",
    "Dark Beige": "ciemnobeżowy", "Dark Blue": "ciemnoniebieski", "Dark Brown": "ciemnobrązowy", "Dark Chocolate": "gorzka czekolada",
    "Dark Gray": "ciemnoszary", "Dark Green": "ciemnozielony", "Dark Red": "ciemnoczerwony", "Desert Tan": "piaskowy",
    "Forest Green": "leśna zieleń", "Gold": "złoty", "Grass Green": "trawiasty", "Gray": "szary", "Green": "zielony",
    "Hot Pink": "jaskraworóżowy", "Ice Blue": "lodowy błękit", "Ivory White": "kość słoniowa", "Lake Blue": "jeziorny błękit",
    "Latte Brown": "latte", "Lavender": "lawendowy", "Lemon Yellow": "cytrynowy", "Lilac Purple": "liliowy",
    "Lime Green": "limonkowy", "Mandarin Orange": "mandarynkowy", "Marine Blue": "morski", "Mint": "miętowy",
    "Misty Blue": "mglisty niebieski", "Nardo Gray": "szary Nardo", "Navy Blue": "granatowy", "Neon Green": "neonowa zieleń",
    "Olive": "oliwkowy", "Orange": "pomarańczowy", "Peanut Brown": "orzechowy", "Pine Green": "sosnowy", "Pink": "różowy",
    "Plum": "śliwkowy", "Purple": "fioletowy", "Red": "czerwony", "Reflex Blue": "niebieski reflex", "Sakura Pink": "różowa sakura",
    "Scarlet Red": "szkarłatny", "Silver": "srebrny", "Sky Blue": "błękitny", "Sunflower Yellow": "słonecznikowy",
    "Tangerine Yellow": "mandarynkowożółty", "Terracotta": "terakota", "White": "biały", "Yellow": "żółty",
}


def main():
    zrodlo = Path(sys.argv[1]) if len(sys.argv) > 1 else ZRODLO
    dane = json.loads(zrodlo.read_text(encoding="utf-8"))["data"]
    wynik, brak = {}, set()
    for linia in LINIE:
        kolory, byly = [], set()
        for x in dane:
            if x.get("fila_type") != linia or len(x.get("fila_color") or []) != 1:
                continue
            hexa = "#" + x["fila_color"][0].lstrip("#")[:6].upper()
            if hexa in byly:
                continue
            byly.add(hexa)
            n = x.get("fila_color_name") or {}
            en = n.get("en", "").strip()
            if en not in PL:
                brak.add(en)
            nazwy = {"pl": PL.get(en, en)}
            nazwy.update({j: (n.get(j) or en).strip() for j in JEZYKI})
            kolory.append([hexa, nazwy])
        if kolory:
            wynik[linia] = kolory
    if brak:
        sys.exit("Brak polskich nazw (dopisz do PL): " + ", ".join(sorted(brak)))
    wiersze = ",\n".join(f"  {json.dumps(k, ensure_ascii=False)}: [\n" + ",\n".join(
        f"    {json.dumps(c, ensure_ascii=False)}" for c in v) + "\n  ]" for k, v in wynik.items())
    tekst = ("// Generowany przez tools/filamenty_bambu.py z Bambu Studio (filaments_color_codes.json) – nie edytuj ręcznie.\n"
             "// Jednolite kolory linii filamentów Bambu Lab: [kolor, nazwy {pl, en, de, fr, es, zh}]; PLA Basic – COLOR_PALETTE w index.html.\n"
             "const FILAMENTS = {\n" + wiersze + "\n};\n")
    (KAT / "filamenty.js").write_text(tekst, encoding="utf-8", newline="\n")
    print(f"filamenty.js: {len(wynik)} linii, {sum(len(v) for v in wynik.values())} kolorów")


if __name__ == "__main__":
    main()
