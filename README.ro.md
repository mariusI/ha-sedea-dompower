# SEDEA DOMPOWER 531006 pentru Home Assistant

[English](README.md) · **v0.1.0** · Home Assistant Core **2026.3.0+** · [MIT](LICENSE)

Monitorizezi local toate cele șase prize ale prelungitorului SEDEA DOMPOWER 531006. Vezi starea releelor, puterea, curentul și energia estimată pentru fiecare priză. **Inițial poți doar să monitorizezi.** Alegi separat prizele pentru care activezi comenzile de pornire și oprire.

[**Adaugă proiectul în HACS**](https://my.home-assistant.io/redirect/hacs_repository/?owner=mariusI&repository=ha-sedea-dompower&category=integration) · [**Configurează integrarea instalată**](https://my.home-assistant.io/redirect/config_flow_start/?domain=sedea_dompower)

Această integrare a comunității se instalează prin link, ca **repository personalizat**. Nu este încă listat în catalogul implicit. Interfața de configurare este disponibilă în română, engleză și franceză.

## Instalare

Dacă folosești deja pachetul YAML, [oprește mai întâi citirile vechi](#trecerea-de-la-yaml). În caz contrar, alege una dintre metodele de mai jos.

Adresa proiectului pentru ambele metode

```text
https://github.com/mariusI/ha-sedea-dompower
```

- **[Home Assistant Marketplace](https://www.home-assistant.io/integrations/marketplace/) · de la Core 2026.11.** Deschide **Settings → Marketplace → Add from link**. Conectează contul GitHub dacă ți se cere. Lipește adresa proiectului, alege **Integration** dacă apare opțiunea și apasă **Add**. Deschide proiectul și selectează **Install**. Continuă dacă se deschide configurarea sau repornește Home Assistant Core dacă ți se cere.
- **[HACS](https://www.hacs.xyz/docs/faq/custom_repositories/) · versiunile compatibile anterioare.** Folosește linkul HACS de mai sus sau deschide **HACS → ⋮ → Custom repositories**. Lipește adresa proiectului, alege **Integration** și apasă **Add**. Caută SEDEA DOMPOWER, descarcă integrarea și repornește Home Assistant Core.

## Conectarea prelungitorului

1. Conectează prelungitorul la rețeaua locală și rezervă-i în router o adresă IPv4 privată prin DHCP. Home Assistant trebuie să îl poată accesa prin HTTP necriptat. Permite accesul doar dispozitivelor de încredere și nu expune prelungitorul pe internet.
2. Dacă nu s-a deschis configurarea, [pornește-o aici](https://my.home-assistant.io/redirect/config_flow_start/?domain=sedea_dompower) sau mergi la **Configurare → Dispozitive și servicii → Adaugă integrare → SEDEA DOMPOWER**.
3. Introdu doar adresa IPv4 privată. Ultimul număr trebuie să fie între 1 și 254. Adaugă separat fiecare prelungitor. Integrarea nu detectează automat dispozitivele și nu configurează Wi-Fi.
4. Verifică legătura și citirile înainte să activezi comenzile. Dacă adresa IP se schimbă, folosește **⋮ → Reconfigurează** pentru prelungitorul respectiv. Schimbarea adresei golește lista prizelor pe care le poți comuta.

### Alegerea prizelor pe care le poți comuta

Apasă **Configurează** în dreptul integrării. Lasă lista goală dacă vrei doar monitorizare. Comutatoarele nebifate apar ca indisponibile. Senzorii lor continuă să indice starea releelor. Pentru un test, verifică fizic dacă priza este liberă și selecteaz-o numai pe aceasta. **Valoarea de 0 W nu garantează că priza este goală.** Lasă în afara listei calculatorul pe care rulează Home Assistant, echipamentele de rețea și aparatele a căror alimentare nu trebuie întreruptă.

După fiecare comandă, integrarea recitește starea releului. Dacă lipsește confirmarea, verifică starea fizică înainte să reîncerci.

## Ce apare în Home Assistant

| Nivel | Entități |
| --- | --- |
| Fiecare dintre cele șase prize | Starea releului (senzor binar), puterea (W), curentul (A), energia cumulată estimată (kWh) |
| Întregul prelungitor | Puterea totală (W), starea conexiunii și butonul de actualizare manuală |
| Comenzi opționale | Șase comutatoare, disponibile numai pentru prizele selectate în **Configurează** |

Integrarea citește datele la 20 de secunde. După trei minute de încercări nereușite, integrarea reîncearcă la fiecare cinci minute. Verifică rezervarea DHCP și izolarea rețelei de oaspeți, apoi solicită o nouă citire.

Energia se estimează prin metoda trapezelor între două măsurători consecutive la cel mult 60 de secunde distanță. Perioadele fără conexiune și pauzele mai lungi sunt excluse, deci consumul real poate fi mai mare. În [panoul Energie](https://www.home-assistant.io/docs/energy/individual-devices/), adaugă fiecare consumator o singură dată.

**Panou opțional pentru primul prelungitor.** Creează un [panou gol](https://www.home-assistant.io/dashboards/dashboards/), deschide **Modifică panou → ⋮ → Raw configuration editor**, lipește conținutul din [dashboard-hacs.yaml](dashboard-hacs.yaml) și salvează. Verifică identificatorii entităților dacă ai redenumit dispozitive, ai migrat de la YAML sau ai mai multe prelungitoare.

## Trecerea de la YAML

1. Fă o copie de siguranță a configurației. Notează identificatorii folosiți în automatizări, panouri și monitorizarea energiei.
2. Elimină referința la pachet sau mută `dompower.yaml` în afara directorului inclus automat. Verifică fișierele și repornește Core. Confirmă că pachetul YAML nu mai citește date **înainte să adaugi același prelungitor** în integrare.
3. Configurează integrarea doar pentru monitorizare. Actualizează referințele și înlocuiește sursele vechi din Energie. Identificatorii și istoricul nu se transferă și nu se combină automat.

Dacă păstrezi pachetul YAML, consultă [ghidul în română](docs/YAML.ro.md), [ghidul în engleză](docs/YAML.md) și [panoul versiunii YAML](dashboard.yaml). Folosește o singură variantă pentru fiecare prelungitor.

## Verificări și feedback

Prototipul YAML inițial a citit toate cele șase canale de pe un exemplar fizic 531006, cu Home Assistant Core 2026.12.3. Am confirmat oprirea și repornirea doar pe priza 6, fără aparat conectat. [Testele automate](https://github.com/mariusI/ha-sedea-dompower/actions/workflows/validate.yml) încarcă integrarea Python în Home Assistant Core 2026.3.0 și 2026.12.3 cu un prelungitor simulat. Verifică asocierea, permisiunile, confirmarea comenzilor și reconfigurarea. **Mai trebuie verificată integrarea Python pe un prelungitor fizic.**

Rulează testele din rădăcina proiectului, într-un mediu virtual Python.

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Când raportezi o problemă, include modelul, versiunea de firmware dacă o cunoști, versiunea Home Assistant Core, versiunea integrării, metoda de instalare, rezultatul așteptat și cel observat. Elimină parolele, adresele IP și MAC, numele rețelelor, seriile și adresele de configurare din fragmentele publicate.
