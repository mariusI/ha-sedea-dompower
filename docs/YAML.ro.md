# SEDEA DOMPOWER 531006 pentru Home Assistant

[English](YAML.md) · [Pachet](../dompower.yaml) · [Panou](../dashboard.yaml) · [Licență MIT](../LICENSE)

Monitorizezi local **cele șase prize ale unui prelungitor SEDEA DOMPOWER 531006**. Vezi starea fiecărui releu, puterea în W, curentul în A, energia estimată în kWh pentru fiecare priză și puterea totală. Pachetul folosește integrările incluse în Home Assistant. Nu ai nevoie de HACS, de o componentă Python separată sau de un cont în cloud.

**Inițial poți doar să monitorizezi.** Alegi separat prizele pe care Home Assistant le poate comuta. Lasă în afara listei calculatorul pe care rulează Home Assistant, echipamentele de rețea și aparatele a căror alimentare nu trebuie întreruptă.

## Verifică mai întâi compatibilitatea

Conectează prelungitorul la rețeaua locală înainte de instalare. Pachetul nu configurează Wi-Fi. Rezervă în router adresa IPv4 privată a prelungitorului (ultimul octet între 1 și 254) și verifică dacă Home Assistant îl poate accesa prin HTTP. Prototipul a comunicat prin HTTP necriptat, fără autentificare. Limitează accesul la dispozitive de încredere și nu expune portul prelungitorului pe internet.

Din rețeaua Home Assistant, deschide `http://<IP_PRELUNGITOR>/?cmd=511` după ce înlocuiești marcajul cu adresa prelungitorului. Cererea citește starea prizelor. Răspunsul trebuie să conțină `response` 511, `code` 200 și trei liste a câte șase valori în `data`. Mai jos este un **exemplu fictiv**.

```json
{
  "response": 511,
  "code": 200,
  "data": {
    "switch": [1, 0, 0, 0, 0, 1],
    "watt": ["8.50", "0.00", "0.00", "0.00", "0.00", "0.00"],
    "amp": ["0.1", "0.0", "0.0", "0.0", "0.0", "0.0"]
  }
}
```

**Ce am verificat**

Prototipul inițial a funcționat pe un exemplar fizic 531006 cu Home Assistant Core 2026.12.3. Am citit toate cele șase canale și am confirmat oprirea și repornirea prizei 6, fără aparat conectat. Pachetul public are teste separate, fără hardware. Acestea nu confirmă funcționarea versiunii publice pe echipamente reale, pe alte versiuni de firmware sau la comutarea tuturor prizelor.

## Instalare

1. Fă o copie de siguranță a configurației Home Assistant. Copiază [dompower.yaml](../dompower.yaml) lângă `configuration.yaml`.
2. În copia locală, înlocuiește `SET_ME` din `host: "SET_ME"` doar cu adresa IPv4 privată a prelungitorului. Păstrează ghilimelele și lasă `writable: []` neschimbat.
3. Adaugă [pachetul](https://www.home-assistant.io/docs/configuration/packages/) în `configuration.yaml`. Dacă ai deja secțiunile `homeassistant` sau `packages`, completează-le fără să le dublezi.

   ```yaml
   homeassistant:
     packages:
       sedea_dompower: !include dompower.yaml
   ```

   Dacă folosești deja `packages: !include_dir_named packages`, pune doar `dompower.yaml` în acel director și omite blocul de mai sus.
4. Verifică fișierele în [Configurare → Instrumente → YAML](https://www.home-assistant.io/docs/tools/dev-tools/). Rezolvă eventualele erori înainte de a reporni Home Assistant Core. În **Instrumente → States**, caută `sensor.dompower_531006` și verifică dacă are starea `ok`.
5. Pentru [panoul opțional](https://www.home-assistant.io/dashboards/dashboards/), mergi la **Configurare → Tablouri de bord** și creează un panou nou, gol. Deschide-l, alege **Modifică panou → ⋮ → Raw configuration editor**, lipește tot conținutul din [dashboard.yaml](../dashboard.yaml) și salvează. Operațiunea înlocuiește conținutul panoului pe care îl editezi.

## Activează comenzile doar pentru prizele dorite

După prima citire reușită, verifică fizic dacă priza de test este goală. Valoarea de 0 W nu garantează acest lucru. Dacă priza 6 este liberă, schimbă `writable: []` în `writable: [6]`, verifică configurația și repornește Core. Oprește și repornește priza, apoi verifică starea releului. Folosește doar numere întregi de la 1 la 6. Pentru a dezactiva din nou comenzile prin pachet, revino la `writable: []`, verifică fișierele și repornește Core.

Panoul cere confirmare înainte de fiecare comutare. Pachetul verifică din nou lista și permite comanda doar dacă ultima citire validă are mai puțin de 60 de secunde. Aceste măsuri se aplică în pachet. Prelungitorul poate accepta comenzi și de la alte echipamente din rețeaua locală.

## Entități și depanare

Înlocuiește `N` cu numărul prizei, de la 1 la 6.

| Entitate | Rol |
| --- | --- |
| `sensor.dompower_531006` | Starea conexiunii |
| `input_button.dompower_refresh` | Solicită o nouă citire |
| `binary_sensor.dompower_relay_N` | Starea releului, inclusiv atunci când comenzile sunt dezactivate |
| `switch.dompower_outlet_N` | Comanda unei prize activate explicit |
| `sensor.dompower_power_N`, `sensor.dompower_current_N` | Puterea instantanee (W) și curentul (A) |
| `sensor.dompower_energy_N` | Energia cumulată estimată (kWh) |
| `sensor.dompower_total_power` | Suma puterilor celor șase prize (W) |

- **`unconfigured`** — verifică adresa și includerea pachetului.
- **`offline`** — verifică rezervarea DHCP, accesul din Home Assistant și formatul răspunsului. Izolarea rețelei de oaspeți poate bloca accesul chiar dacă routerul afișează prelungitorul. În mod normal, HA citește datele la 20 de secunde. După o întrerupere prelungită, reîncearcă aproximativ la cinci minute. După restabilirea conexiunii, poți cere imediat o citire.
- **Entitate absentă în panou** — caută eventuale conflicte cu identificatorii existenți. Pachetul are identificatori ficși și gestionează un singur prelungitor.
- **Energie** — Home Assistant [integrează puterea în timp](https://www.home-assistant.io/integrations/integration/) prin metoda trapezelor. Întreruperile și schimbările rapide de consum pot afecta estimarea. Măsurarea începe la instalare.

## Dezinstalare

Elimină panoul opțional și referința la pachet. Mută fișierul în afara directoarelor incluse automat, verifică configurația și repornește Core. Prelungitorul rămâne conectat la Wi-Fi.

## Proiecte înrudite

[MaxSmart pentru Home Assistant](https://github.com/Superkikim/mh-maxsmart-hass) acceptă produse similare bazate pe Revogi. Un [exemplu de pe forumul openHAB](https://community.openhab.org/t/http-get-request-with-json-result/41566) descrie comenzi HTTP similare. Compatibilitatea acestui pachet cu alte dispozitive rămâne neverificată.

## Teste și feedback

Din rădăcina proiectului, într-un mediu virtual Python, rulează testele locale.

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Dacă deschizi un issue, include modelul, versiunea de firmware dacă o cunoști, versiunea Home Assistant Core, starea conexiunii, rezultatul așteptat și rezultatul observat. Menționează ce priză goală ai testat, dacă este cazul. Elimină parolele, numele și adresele de rețea, seriile, adresele de configurare, jurnalele complete și capturile din locuință.

[MIT](../LICENSE) · Proiect independent al comunității.
