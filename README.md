# Magyar hangasszisztens Home Assistanthoz (Google Gemini)

Magyarul beszélő hangasszisztens a Home Assistanthoz, egyetlen Google AI Studio API-kulccsal. A beszédfelismerést, a ház vezérlését, a webkeresést és a felolvasást mind a Google Gemini végzi, ezért gyenge gépen (például Home Assistant Greenen) is jól működik: a számítás a felhőben fut.

Az asszisztens alapneve Jarvis, ez telepítéskor átírható.

## Mit tud

- **Házvezérlés magyarul:** lámpák, redőnyök, klíma, kapcsolók, zene, kapu, minden, amit a Home Assistantban kitettél a hangasszisztensnek. Vezérlés után csak annyit mond: „Kész.”
- **Állapotok:** „Hány fok van a nappaliban?”, „Ég a lámpa a konyhában?”. Ha valamit nem lát a kitett eszközök között, rákeres az összes többi között is (ezeket csak olvassa, nem vezérli).
- **Webkeresés Google-lel:** árfolyam, hírek, sporteredmények, nyitvatartás, máshol az időjárás.
- **Emlékek:** „Jegyezd meg, hogy Kati születésnapja március 5-én van.” Később: „Mikor van Kati születésnapja?” Hangon javíttathatod („nem 5-én, hanem 6-án van”) vagy töröltetheted („Felejtsd el, hogy…”). Részletek lent, az [Emlékek](#emlékek) részben.
- **Múltbeli értékek:** „Mennyi volt tegnap este a hőmérséklet a hálóban?”, „Mikor nyílt ki utoljára a bejárati ajtó?”
- **Automatizmusok:** „Milyen automatizmusaink vannak?”, „Kapcsold ki az esti locsolást.”, „Futtasd le a reggeli rutint.”
- **Kamerák:** „Itthon áll az autó?”, „Nyitva maradt a kapu?” Ilyenkor a Gemini megnézi a kamera mostani képét.
- **Bemondás:** „Mondd be a nappaliban, hogy kész a vacsora.” Hangszórón, hangasszisztens-eszközön (például Home Assistant Voice) vagy androidos telefonon, a Home Assistant alkalmazással.
- **Streamelt felolvasás:** a válasz hangja már akkor elindul, amikor a szöveg még készül.

## Mi kell hozzá

1. **Home Assistant 2026.12 vagy újabb.** A telepítés a beépített **Marketplace**-szel megy (2026.11 óta ez váltotta a HACS-t), külön semmit nem kell hozzá feltenni.
2. **Google AI Studio API-kulcs, bekapcsolt fizetős (prepaid) csomaggal.** Az ingyenes keretben a Gemini 3-as modellekhez nincs Google-keresés, és a felolvasó modell percenként csak 3 kérést enged, ami egy hangasszisztenshez kevés.
3. **Telefon a Home Assistant alkalmazással** (vagy bármilyen Home Assistant hangeszköz).

### API-kulcs és prepaid csomag

1. Nyisd meg: https://aistudio.google.com/app/apikey, és jelentkezz be a Google-fiókoddal.
2. Hozz létre egy API-kulcsot (Create API key). Ehhez a Google létrehoz egy projektet is.
3. Kapcsold be a fizetést ennél a projektnél: az AI Studióban a kulcs mellett a „Set up billing” (vagy a Projects / Billing oldalon). A prepaid változatnál előre feltöltött összegből fogy, így nem érhet meglepetés.

## Telepítés

1. **Repó hozzáadása a Marketplace-hez** (egy kattintás, a Home Assistantod nyílik meg):
   https://my.home-assistant.io/redirect/marketplace_repository/?owner=zoli211&repository=ha-magyar-hangasszisztens&category=integration
   Erősítsd meg az egyéni repó felvételét, majd: Telepítés (Install).
   Kézzel is megy: Marketplace, jobb felső menü, Egyéni repók (Custom repositories), ide beírva: `https://github.com/zoli211/ha-magyar-hangasszisztens`, típus: integráció.
2. **Ha a Home Assistant újraindítást kér, indítsd újra** (Beállítások, jobb felső menü, Újraindítás).
3. **Az integráció felvétele:**
   https://my.home-assistant.io/redirect/config_flow_start/?domain=magyar_hangasszisztens
   Add meg az API-kulcsot, az asszisztens nevét és a hangot. A beállítóablakban mind a 16 hang meghallgatható (ugyanazt a két mondatot mondják); az alapértelmezett hang Orus.

Ennyi. A háttérben magától:

- felveszi a Home Assistant beépített **Google Gemini** integrációját ugyanezzel a kulccsal;
- beállít benne egy magyar beszélgető ügynököt (Jarvis) és egy magyar beszédfelismerőt;
- létrehoz egy **Jarvis** nevű hangasszisztenst (Beállítások → Hangasszisztensek), és alapértelmezetté teszi.

## Telefonról

Androidon a Home Assistant alkalmazás lehet a telefon alapértelmezett asszisztense. Ilyenkor a bekapcsológomb vagy a kezdőlap-gomb hosszú nyomására Jarvis figyel.

1. Telefon beállításai → Alkalmazások → Alapértelmezett alkalmazások → Digitális asszisztens alkalmazás → Home Assistant. A pontos menünév telefononként kicsit eltérhet.
2. A Home Assistant alkalmazásban az Assist ablakban válaszd a Jarvis asszisztenst, ha nem az jelenik meg.

Az alkalmazás Assist gombjával (mikrofon ikon) is lehet beszélni hozzá, és gépelni is.

A telefonos bemondás („szólj Kati telefonján, hogy…”) androidos telefonon működik, a Home Assistant alkalmazással: az üzenetet hangosan felolvassa.

## Mit lát az asszisztens

Az asszisztens azokat az eszközöket vezérli, amelyek ki vannak téve a hangasszisztensnek: Beállítások → Hangasszisztensek → Kitett entitások (Expose). Lámpák, kapcsolók, redőnyök, klímák alapból ki vannak téve.

Tippek a jó működéshez:

- Adj az eszközöknek érthető magyar nevet („Nappali mennyezeti lámpa”), és rendeld őket területhez (Nappali, Konyha, Hálószoba). Így működik a „kapcsold le a lámpát a konyhában”.
- Egy eszköznek több nevet (alias) is adhatsz: az entitás beállításainál, a hangasszisztensnél.
- Amit csak lekérdezni kell, nem vezérelni, azt nem kötelező kitenni: azt is megtalálja, csak lassabban.

## Emlékek

Amit az asszisztens megjegyez, az egy listába kerül, amelyet a Home Assistantban meg is nézhetsz:

1. Nyisd meg a Home Assistant alkalmazást (vagy a böngészős felületet).
2. A bal felső menügombbal nyisd ki az oldalsávot, és válaszd a **Teendők listája** pontot.
3. Válaszd a **Jarvis emlékei** listát (ha más nevet adtál az asszisztensnek, akkor azzal a névvel).

Itt:

- egy emlékre koppintva átírhatod a szövegét, vagy törölheted;
- a kipipálás is törli az emléket;
- új emléket is felvehetsz kézzel.

Az asszisztens a változást azonnal tudja. Hangon is megy: „Mit jegyeztél meg rólunk?”, „Hol látom, amit megjegyeztél?”, „Kati születésnapja nem 5-én, hanem 6-án van”, „Felejtsd el, hogy…”.

Az emlékek az integráció törlése és újbóli felvétele után is megmaradnak.

## Beállítások később

Beállítások → Eszközök és szolgáltatások → Magyar hangasszisztens → Beállítás (fogaskerék):

- az asszisztens neve és hangja (a hangminták itt is meghallgathatók);
- a beszédstílus (a felolvasónak szóló utasítás, például „lassabban, nyugodtan”);
- az utasítások (prompt) visszaállítása az alapra.

Az asszisztens utasításai (a prompt) szabadon szerkeszthetők: Beállítások → Eszközök és szolgáltatások → Google Gemini → Jarvis → fogaskerék. Ide írhatsz házspecifikus szabályokat is, például: „A »tévé« mindig a nappali tévét jelenti.”

## Felolvasási keret és tartalékok

A Google fizetős alapszintjén (Tier 1) a felolvasó modellek naponta **100-100 kérést** engednek. A keret csendes-óceáni éjfélkor, magyar idő szerint 9 órakor újul meg. Hogy ez minél tovább tartson:

- egy válasz legfeljebb két felolvasási kérés (az első mondat és a többi);
- két Gemini-felolvasó modell van: ha az egyik kerete elfogy, a másik szól (együtt kb. 200 válasz naponta);
- ha mindkettő elfogyott, a Home Assistant ingyenes Google Fordító-hangja olvas fel. Ez gépiesebb, de működik.

Ha ez kevés, a Google magasabb szintre (Tier 2) emeli a projektet, ha összesen legalább 100 dollárt fizettél, és az első fizetés óta eltelt 3 nap. Ott napi 10 000 felolvasás jár.

## Költség

Fizetős csomagnál egy hangparancs nagyjából 0,3–0,5 dollárcent (felismerés, válasz és felolvasás együtt). Napi 30 parancsnál ez havonta néhány dollár. A webkeresésből havonta 5 000 ingyenes, utána 1 000 keresés 14 dollár.

Fizetős csomagnál a Google a beszélgetéseket nem használja a modelljei tanítására.

## Hibaelhárítás

- **„Nem sikerült a beállítás” értesítés:** indítsd újra a Home Assistantot. Ha megmarad, töröld az integrációt, és vedd fel újra.
- **Nem találja az eszközt:** nézd meg, ki van-e téve a hangasszisztensnek, és jó-e a neve meg a területe.
- **„Most nem tudsz a neten keresni”:** nincs bekapcsolva a fizetős csomag, vagy elfogyott az egyenleg.
- **Robothangon szól:** elfogyott a napi Gemini-felolvasási keret, a tartalék hang beszél. Reggel 9 után visszaáll.
- **„Sorry, I had a problem getting a response from Google Generative AI. Reason: FinishReason.SAFETY”:** a Google biztonsági szűrője tévesen blokkolta a választ (magyar szövegnél, főleg családtagokról, emlékekről szóló válaszoknál fordult elő). A 0.2.1-es verzió óta az integráció a szűrőket megengedőbbre állítja; frissítés után indítsd újra a Home Assistantot.
- **Naplók:** Beállítások → Rendszer → Naplók, keresés: „magyar_hangasszisztens”.

## Eltávolítás

Az integráció törlésekor a Jarvis hangasszisztens és az általa felvett Google Gemini integráció is törlődik. Ha a Gemini integráció már korábban megvolt, abból csak a Jarvis-ügynök és a beszédfelismerő kerül ki. Végül a Marketplace-ben eltávolíthatod (Uninstall).

## Hogyan működik

- A beszédfelismerés és a beszélgető ügynök a Home Assistant beépített Google Gemini integrációja. Ezt a Home Assistant csapata tartja karban, a modellfrissítések vele jönnek.
- A felolvasó, az emléklista és az asszisztens saját eszközei (webkeresés, emlékek, keresés a ki nem tett entitások között, előzmények, automatizmusok, kamerák, bemondás) ebben az integrációban vannak. Az eszközök a Home Assistant LLM API-ján keresztül kerülnek az ügynök mellé.

Licenc: MIT.
