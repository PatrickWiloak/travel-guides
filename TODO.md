# TODO

Working task list for **travel-guides**. Read this at the start of a work session and keep it current as work completes - check items off with a date, add follow-ups as they surface. Stale TODOs are worse than none.

---

## Launch (2026-12-06)
- [x] 2026-12-06 Site generator + Rome Top 50 (fees checked: Pantheon €7 since 2026-07, Trevi basin €2 since 2026-02). Local only.
- [x] 2026-12-06 gitGood look; a licensed photo per item (50, credited); address, hours, price, booking for all 50 from official sources (research/rome/)
- [x] 2026-12-26 Rome page: compact phone list, combinable filters kept in the URL (free, book ahead, open Mondays, area, category), sun/moon icon, "Report a mistake" links (email to admin@noblerworks.com), RECHECK list for dated facts. Not deployed yet.
- [x] 2026-12-26 Rome #2 Vatican Museums: 2027 prices (€22 door, €27 online) and January closing days from the official site
- [ ] 2027-03-01 Rome: winter hours end (Colosseum/Forum 28 Feb, St. Peter's 28 Mar); re-check hours and bump `checked`
- [ ] Rome low-confidence row to confirm on the official site: Santa Maria del Popolo hours (marked "unconfirmed" on the page)
- [x] 2026-12-07 Address: travel.noblerworks.com to start (Pat); "Nobler Travel" kept as the brand, own domain maybe later
- [x] 2026-12-07 Live at https://travel.noblerworks.com (gh-pages, HTTPS enforced, Route 53 CNAME in NW); IndexNow + Search Console notified
- [x] ✅ 2026-12-10 LICENSE: all rights reserved for text, data and code (Pat); photos keep their own licenses
- [x] 2026-12-26 Florence, Paris and London Top 50, each with itinerary and book-ahead pages; same pages for Rome. Facts from official pages via search summaries, not page reads
- [x] 2026-12-26 Barcelona, Lisbon, New York, Tokyo
- [ ] **Goal: 100 destinations** 50 checked places each: paused on 2026-12-27 with 56 finished and all 100 written (55 in the app: Marrakech has 37 map pins there and needs 40). A guide with `"draft": true` still needs its photos. Order of work:
  - To resume: finish photos for Granada, Nice, Lyon, Dubrovnik and Salzburg (many `image` picks are already in `content/<slug>.json`), then go down the list from Hamburg.
  - Dubai: written, kept a draft: the US rates the UAE "Reconsider travel" (29 Aug 2026). Patrick decides when to publish.
  - 1: Prague, Budapest, Istanbul, Copenhagen, Bangkok, Singapore, Sydney, Toronto, Mexico City, Dubai
  - 2: Milan, Naples, Porto, Brussels, Stockholm, Krakow, Las Vegas, Seattle, Miami, Seoul
  - 3: Hong Kong, Marrakech, Cape Town, Reykjavik, Montreal, Vancouver, San Diego, Philadelphia, Melbourne, Rio de Janeiro
  - 4: Granada, Valencia, Nice, Lyon, Dubrovnik, Salzburg, Hamburg, Helsinki, Zurich, Oslo
  - 5: Bruges, Santorini, Bologna, Malaga, Tallinn, Bath, York, Glasgow, Warsaw, Cologne
  - 6: Buenos Aires, Lima, Cusco, Cartagena, Cairo, Hanoi, Ho Chi Minh City, Taipei, Bali, Delhi
  - 7: Nashville, Austin, Savannah, Charleston, Honolulu, Denver, Portland, Auckland, Queenstown, Quebec City
  - 8: Riga, Ljubljana, Valletta, Split
- [ ] Prices marked "(2026 price)" in Florence, Paris and London: re-check once 2027 prices are out
- [ ] Florence: Bargello and Medici Chapels, €15 from 1 Jan 2027 is press only; confirm on the museum site
- [ ] London: confirm Dennis Severs' House opening days, Hampton Court closed weekdays, Stonehenge price
- [ ] Rome low confidence: Santa Maria della Vittoria hours (old leaflet)
- [ ] Rome: `book_how` for the 11 "Recommended" places that have none; official links for the 12 without one
- [ ] OG image per guide (1200x630; today og:image is item 1's photo)
- [ ] Ads: only after ~10 guides and real traffic; decide network then (AdSense needs a consent banner for EU visitors)
- [ ] 2027-02-06 Judge: Search Console impressions for the first guides, 60 days after launch. Near zero? Rethink before writing more.

## Tests (2026-12-14)
- [x] 2026-12-14 pytest suite for scripts/*.py (`scripts/test.sh`, 67 tests), 100% line+branch floor in pyproject.toml, runs in the pre-push gate
- [x] 2026-12-14 Bug: merge_research.py:24 reorder guard never ran. ✅ 2026-12-20 guard reads `name` too; 4 research names in rome/31-40.json aligned to item names; xfail removed (other 4 files carry no name, guard skips them)
- [x] 2026-12-14 Bug: build.py:204 JSON-LD could be closed by `</script>` in item text. ✅ 2026-12-20 `<` escaped as `\u003c`; xfail removed (no `<` in Rome content, so no live change)
- [x] 2026-12-26 New York, Barcelona, Lisbon, Tokyo: 200 photos fetched and checked by eye, out of draft (not deployed yet)
- [ ] New York: confirm Katz's and Joe's hours, Village Vanguard price, Statue of Liberty crown price, SUMMIT price; Apollo reopening and Breakneck Ridge in 2027
- [ ] Barcelona: official pages conflict on Santa Maria del Mar price, Casa Batlló last entry, MACBA free Saturday start, Maritime Museum winter hours; El Xampanyet, Quimet & Quimet, La Cova Fumada hours are third-party
- [ ] Lisbon: confirm Rua Augusta Arch is open and its price, Tile Museum reopening, 2027 Sintra prices, Oceanário opening time, Estufa Fria price
- [ ] Tokyo: confirm Shibuya Sky price and closures, Ghibli Museum 2027 closures, Sengakuji hours, Kanda Matsuya prices

## Twelve new guides (2026-12-27)
- [x] 2026-12-27 Amsterdam, Athens, Berlin, Chicago, Dublin, Edinburgh, Kyoto, Madrid, San Francisco, Venice, Vienna, Washington DC: 600 places, each claim in the text checked against Wikipedia or an official source, each photo looked at. Prices and hours come from search summaries of official pages, not page reads
- [ ] Merge the branch and deploy (`ship travel-guides -- scripts/deploy-pages.sh`)

Confirm on the official sites (the pages say "unconfirmed" or "check the site" where it matters):
- [ ] Amsterdam: Zaanse Schans visitor fee, Keukenhof closing day (9 or 10 May 2027), Our Lord in the Attic Sunday hours, Portuguese Synagogue hours, Royal Palace 2027 closing days, Tuschinski, Oude Kerk and Frans Hals prices
- [ ] Athens: National Gallery Wednesday opening time, Lake Vouliagmeni price, Lycabettus funicular, Temple of Olympian Zeus winter hours
- [ ] Berlin: Charlottenburg summer hours, Sanssouci ticket, New Synagogue hours, Mustafa's hours; Pergamonmuseum reopens in part on 4 June 2027
- [ ] Chicago: CTA fare ($2.50 or $2.75), Chicago History Museum hours, Botanic Garden price, Farnsworth House 2027 season, ISAC Museum (free or $15), Griffin MSI price
- [ ] Dublin: Book of Kells price and hours, Glasnevin, Jameson, Joyce Tower, MoLI Mondays, Newgrange price, Dublinia (EUR 18 or 20)
- [ ] Edinburgh: Scott Monument closing time, Jupiter Artland 2027 season, Cafe Royal hours, visitor levy rules
- [ ] Kyoto: Kiyomizu-dera price, Okochi Sanso, Funaoka Onsen closing day, Saiho-ji winter closure, Sagano railway from 1 March, Railway Museum price from 1 March
- [ ] Madrid: Cibeles viewpoint price, Teatro Real, Botanical Garden, Liria Palace hours, Royal Palace Sunday hours; Temple of Debod upper rooms shut 25 Jan to 22 Feb 2027
- [ ] San Francisco: Fort Point days, Japanese Tea Garden and Botanical Garden prices, Asian Art Museum Thursday hours, Legion of Honor price
- [ ] Venice: 2027 access fee dates and rules, Naval Museum closing day, Campanile last entry, San Lazzaro tour, Ca' d'Oro reopening
- [ ] Vienna: Cafe Central hours after reopening, Belvedere closing time and price, State Hall winter hours, zoo price, Military History Museum halls, Bratislava ticket
- [ ] Washington DC: White House tour request window, Air and Space completion, cherry blossom dates, Ben's Chili Bowl reopening, Naval Academy ID rule, Holocaust Museum after the redesign starts

## Next batch: facts to confirm on official sites (from 2026-12-27)
Every row with `"confidence": "low"` in `research/<slug>/` belongs on this list too. The build's `RECHECK:` lines cover facts with a date.
- [ ] Boston: Bunker Hill climb days, Mike's and Regina hours, Gibson House, 2027 Provincetown and Harbor Islands ferries, Old North in Jan-Feb, Museum of Science closing time, Parker's hours
- [ ] Osaka: Kaiyukan and Tempozan prices, 2027 sumo prices, Housing Museum after 5 Jan 2027, Yamazaki tours, Weathercock House, Mizuno closing day
- [ ] Seville: Caridad reopening, Santa Ana, La Campana, Casa Morales on Sundays, cruise pier, Fair entry, Ronda visitor center, Jerez show price, Isla Magica 2027, stadium tours
- [ ] Los Angeles: Getty Center closes 15 Mar 2027 until spring 2028; Natural History Museum, El Matador, Bradbury, Hollywood Forever
- [ ] Munich: item 7 drops from EUR 12 to 9 on 6 Apr 2027, Olympic Tower, Lenbachhaus
- [ ] Prague: Sedlec price. Krakow: museum prices from 1 Mar 2027. Mexico City: INAH fees from Jan 2027. Istanbul: 24 low rows
- [ ] Las Vegas: Seven Magic Mountains end date, Hoover Dam prices (from 2024), KA show days in 2027, low rows (O, Eiffel, SkyPod, Absinthe, Allegiant, Shark Reef, Adventuredome)
- [ ] Miami: hours of 34, 35, 37; tram and boat prices. Seoul: DMZ price, Bukhansan hours, N Seoul Tower closed Jan-Mar 2027
- [ ] Hong Kong: M+ price (HKD 240 or 190), Star Ferry fares from 25 Jan 2027, Ngong Ping closed 12-15 Jan 2027
- [ ] Cape Town: Robben Island price, Cableway 2027 closure, Groot Constantia, Mount Nelson, Boulders, Kirstenbosch, West Coast fee, Lion's Head, Minstrel Carnival
- [ ] Marrakech: Agdal hours, YSL and Majorelle prices, La Mamounia access. Reykjavik: volcano and Blue Lagoon status, Golden Circle fee, Snaefellsnes parking
- [ ] Montreal: Olympic tower, Jazz Festival dates, Redpath. Vancouver: Chinese garden Tuesdays, Maritime Museum Mondays, Bloedel, Kitsilano Pool
- [ ] San Diego: Torrey Pines closure, zoo closing times, Petco tour. Philadelphia: Eastern State Tuesdays, Franklin Museum, Mutter, Zoo, Independence Hall tickets after 28 Feb 2027
- [ ] Rio de Janeiro: AquaRio price (2023), Colombo hours. Granada: Alhambra earthquake closures and 2027 price, castle hours. Valencia: 2027 City of Arts prices. Nice: Carnival stand prices
- [ ] Melbourne: Twelve Apostles fee from 12 Apr 2027, Puffing Billy fare, dome tour price. Lyon: Metro C and funicular closures, macLYON, Lights Festival dates
- [ ] Hamburg: Elbphilharmonie Plaza fee. Salzburg: funicular 11 Jan-14 Mar. Dubrovnik: 2027 walls price and booking. Helsinki: National Museum price, Amos Rex closure. Bruges: beer prices, BRUSK. Zurich: Grossmunster tower days, Jungfraujoch fare. Oslo: Drobak fare, Holocaust Center price, City Hall Sundays. Santorini: Red Beach ban, tomato museum in winter
- [ ] Bologna: Asinelli Tower reopening, opera house 14 Feb 2027, Ferrara castle. Malaga: Menga dolmen, Gibraltar cable car. Tallinn: Patarei 14 June, Kiek in de Kok closure year, Hotel Viru price. Bath: Lacock ticket, Abbey Sunday hours, Parade Gardens fee. York: Castle Howard 2027 price, Clifford's Tower winter days. Glasgow: Tower, Govan Stones, George Square. Warsaw: Rising Museum free day, St. Anne's tower, Polish History Museum. Cologne: cathedral Sunday hours, Falkenlust price
- [ ] Buenos Aires: Manzana de las Luces tunnels, Palacio Libertad reopening, Bombonera price. Lima: MALI and MAC prices, state of emergency. Cusco: 2027 tourist ticket price, Inti Raymi prices, Machu Picchu bus dispute. Cartagena: cathedral hours, Playa Blanca rules, Gold Museum hours. Cairo: price inside the Great Pyramid (EGP 1,000 or 1,500), Serapeum, NMEC from 1 Apr 2027, whether the UK advice covers Wadi El Natrun
- [ ] Hanoi: new heritage fees from Jan 2027, Perfume Pagoda cable car, mausoleum closure. Ho Chi Minh City: Museum of History Mondays, cathedral works, Long Thanh airport. Taipei: 2027 Palace Museum price, 10 "Free" places with no source saying so, Pingxi dates. Bali: 18 low rows, Tirta Empul price, Kerta Gosa weekends, 2027 prices
- [ ] Charleston: Kahal Kadosh adult tour price, Bowens Island prices, IAAM hours, Powder Magazine hours. Savannah: Leopold's, O'Connor home and Crystal Beer Parlor prices, Bananas 2027 dates, Botanical Gardens days, ferry cuts
- [ ] Nashville: Opry show price, Hermitage hours, entry at Radnor Lake and Natchez Trace, bridge reopening (May 2027). Austin: Veracruz Mon-Tue hours, Broken Spoke Mondays, Franklin and Wildflower Center prices
- [ ] Delhi: Biennale pass until 21 Mar 2027, Red Fort January closure, Amrit Udyan 2027 dates, foreign prices at Rashtrapati Bhavan, Hauz Khas and Pradhanmantri Sangrahalaya
- [ ] Denver: 2027 timed entry (Rocky Mountain, Pikes Peak), Mount Blue Sky, Georgetown Loop timetable, Kirkland days, Molly Brown Tuesdays. Portland: 2027 Multnomah Falls permits, Pittock January closure, Lan Su and aerospace museum hours
- [ ] Honolulu: Missouri price, Pali Lookout parking, Kaena Point access. Auckland: Waiheke fare (inferred) and Tiritiri fares and sailing days, Fish Market, Depot, Stardome, Galbraith's prices
- [ ] Queenstown: gondola-only fare, 2027 ski dates, Routeburn and Kepler hut fees, Milford Sound access charge. Quebec City: MNBAQ, funicular, Ursulines and Aquarium prices (official pages disagree), Observatoire hours, Wendake and Relais des Pins prices
- [ ] Riga: St. Peter's tower price, War Museum reopening (January 2027), Central Market halls, restaurant prices
- [ ] Split: cathedral ticket prices, 2027 Krka prices and Biokovo season, 11 low rows. Ljubljana: Plecnik House price, National Museum Mondays, 2027 Open Kitchen dates, Vintgar reopening
- [ ] Valletta: Gozo ferry fare and Comino charge from January 2027, Carnival and Notte Bianca dates, Multisite Pass price, hours of 6, 14, 21, 33, 48
