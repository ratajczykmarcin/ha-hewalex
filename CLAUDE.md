# HewalexHA — instrukcje dla Claude

Cel projektu: integracja Home Assistant (instalowana z HACS) dla pompy ciepła
Hewalex PCCO Split 13 kW (sterownik G-426), komunikacja RS485 przez konwerter
Waveshare RS485 TO ETH (B). Na razie tylko ODCZYT parametrów (sensory).

## Pamięć projektu

Cała pamięć projektu jest w katalogu `claude-memory/` w tym repozytorium
(nie w globalnej pamięci Claude). Na początku każdej sesji:

1. Przeczytaj `claude-memory/README.md` (indeks plików i zasady pracy).
2. Przeczytaj `claude-memory/postep.md`: miejsce, w którym skończyliśmy, i następny krok.

Po każdym zakończonym kroku zaktualizuj `claude-memory/postep.md`.

## Zasady pracy (od użytkownika)

- Pracę prowadzimy etapami; będzie przerywana i wznawiana w inne dni.
- Przed uruchomieniem podagenta (Agent/Workflow) lub innej długiej pracy zapytaj o zgodę.
- Odpowiadaj po polsku.
- Integracja **tylko słucha** magistrali: nigdy nie wysyłamy ramek (masterem jest modem ekontrol).
- Kod po angielsku, komentarze po polsku i po angielsku.
- Repozytorium jest publiczne: bez numeru seryjnego pompy, adresów MAC i prywatnych zrzutów ekranu.

## Środowisko

- Python 3.14 w `.venv` projektu: `.venv\Scripts\python.exe` (pytest, ruff). Nie używać `py -3.9`.
- Komputer dev to VM VirtualBox; w LAN ma adres 192.168.2.210 (interfejs `2_Wifi`).
  Node-RED w HA powiela ramki UDP na 192.168.2.210:4196 (surowe) i :4197 (JSON wzorcowy).
