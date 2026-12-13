# HewalexHA — instrukcje dla Claude

Cel projektu: integracja Home Assistant (instalowana z HACS) dla pompy ciepła
Hewalex PCCO Split 13 kW (sterownik G-426), komunikacja RS485 przez konwerter
Waveshare RS485 TO ETH (B). Na razie tylko ODCZYT parametrów (sensory); w wersji 1.x dochodzą tryby
z własnymi zapytaniami (dodatkowe odpytywanie przy ekontrol i praca bez ekontrol).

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
- Integracja **domyślnie tylko słucha** magistrali (masterem jest modem ekontrol). Ramki wysyła wyłącznie
  w trybie jawnie włączonym przez użytkownika w ustawieniach integracji (decyzja użytkownika 2026-12-13).
  Przy obecnym ekontrol nadawać tylko w oknach ciszy, bo drugi master koliduje z ekontrol. Testy nadawania
  na prawdziwej magistrali tylko za zgodą użytkownika i pod jego nadzorem.
- Kod po angielsku, komentarze po polsku i po angielsku.
- Repozytorium jest publiczne: bez numeru seryjnego pompy, adresów MAC i prywatnych zrzutów ekranu.

## Środowisko

- Python 3.14 w `.venv` projektu: `.venv\Scripts\python.exe` (pytest, ruff). Nie używać `py -3.9`.
- Komputer dev to VM; w LAN ma adres **192.168.2.89** (interfejs `Ethernet2`, od 2026-12-13; wcześniej
  192.168.2.210). Node-RED w HA powiela surowe ramki UDP na 192.168.2.89:4196 (i na :4198 dla integracji
  na głównym HA). Konwerter: 192.168.2.102, Device Port 4196; HA: 192.168.2.122; testowy HA (RPi): 192.168.2.204.
