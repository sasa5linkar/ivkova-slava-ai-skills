# Radna dokumentacija za projekat Ivkova slava

Ovaj fajl je bočna radna dokumentacija za beleške iz razgovora: šta projekat radi, koje smo upite već probali, koje fajlove i alate koristimo, šta se pokazalo korisno, a šta treba popraviti. Ideja je da se ovde skupljaju odluke i upotrebe, da ne ostanu samo u četu.

## Šta projekat radi

Repozitorijum pretvara ELTeC Level2 TEI izdanje Sremčeve pripovetke *Ivkova slava* u radni paket za Codex/analitički rad.

Glavni izvor istine je:

- `source/SRP18950_StevanS_IvakovaSlava-L2.xml`

Iz njega su izvedeni čitljiviji i analitički fajlovi:

- `data/index/work-overview.md` - osnovna orijentacija: 5 glava, 3396 rečenica, 55021 token, 2083 pomena entiteta.
- `data/reader/segments.cyr.jsonl` - segmenti teksta na ćirilici, najbolji fajl za odgovore sa dokazima.
- `data/reader/ivkova-slava.cyr.md` i `data/reader/ivkova-slava.lat.md` - čitalačke verzije teksta.
- `data/linguistic/tokens.jsonl` - tokeni, leme, vrste reči, rečenice i stranice.
- `data/linguistic/entities.jsonl` - pomenuti entiteti.
- `data/nel/entity-registry.json` - lokalno grupisanje entiteta.
- `data/nel/entity-segments.json` - segmenti u kojima se javlja dati entitet.
- `data/geo/locations-review.tsv` i `data/geo/map-points.json` - lokacije i mapiranje.

## Pravila rada sa tekstom

- Za proverljive odgovore koristi se `segments.cyr.jsonl`, uz segment ID kao dokaz, npr. `SRP18950_C1_S002`.
- Za leme i vrste reči koristi se `data/linguistic/tokens.jsonl`.
- Za likove i entitete koristi se `entity-segments.json`, a ne nasumična wildcard pretraga, osim ako baš tražimo sirovo pojavljivanje.
- PowerShell često prikaže srpski tekst kao mojibake. To nije dovoljan dokaz da je fajl pokvaren.
- Srpski tekst se proverava preko Python UTF-8 čitanja, JSON/TSV parsiranja i provere da nema `\ufffd` ili neočekivanih `?`.
- Kada se u PowerShell here-string pišu brze provere, bolje je koristiti Unicode escape sekvence umesto direktnih ćiriličkih/lokalnih stringova.

## Dosadašnji upiti iz razgovora

### 1. Orijentacija: šta projekat radi

Korisnički cilj: brzo razumeti čemu služi repo.

Korišćeni fajlovi:

- `README.md`
- `AGENTS.md`
- `data/index/work-overview.md`

Zaključak: projekat je pripremljen kao radni korpus za pitanja o tekstu, likovima, mestima, jeziku, entitetima, mapama i vizuelizacijama.

### 2. Hrana i trpeza

Korisnički cilj: izvući šta se od jela i pića javlja oko slave/trpeze.

Korišćeni fajlovi:

- `data/reader/segments.cyr.jsonl`
- `data/linguistic/tokens.jsonl`

Primeri potvrđenih mesta:

- `SRP18950_C1_S001` - mlada jagnjetina u opisu Đurđevdana.
- `SRP18950_C1_S002` - pečena jagnjetina, vino, jagnje, najbolja rakija, najbolje vino, najbolje slatko, najbolja živina.
- `SRP18950_C1_S022` - posluženje gostiju: žito, vino i ono što gostu sleduje na slavi.
- `SRP18950_C1_S024` - testo, gurabije, kafa, kolači i slatkiši.
- `SRP18950_C3_S065` - dobro vino i rebarca.
- `SRP18950_C3_S066` - rebro, rep i glava kao delovi pečenja.
- `SRP18950_C3_S093` - tavan jagnjetine, tavan vina, tavan kafe.

Kandidati iz lematizovanog brojanja:

- `вино` - 25 pojavljivanja.
- `кафа` - 25 pojavljivanja.
- `цигара` - 23 pojavljivanja, važna za ritual gostoprimstva, ali nije hrana.
- `дуван` - 21 pojavljivanje, takođe ritual/gostoprimstvo.
- `јагње` - 11 pojavljivanja.
- `ракија` - 11 pojavljivanja.
- `колач` - 9 pojavljivanja.
- `слатко` - 7 pojavljivanja.
- `јагњетина` - 4 pojavljivanja.
- `слаткиш` - 4 pojavljivanja.
- `жито`, `печење`, `гурабија`, `мезелук`, `бубрег`, `лој`, `живина`, `тесто`, `ребро` - ređi, ali važni za scenu posluženja.

Napomena: u budućoj verziji treba razdvojiti pravu hranu/piće od ritualnih predmeta i pušenja (`цигара`, `дуван`).

### 3. Pridevi za hranu

Korisnički cilj: videti kojim pridevima se opisuje hrana.

Korišćen metod:

- iz `tokens.jsonl` su tražene leme hrane i obližnji tokeni sa POS oznakom `ADJ`;
- to je korisna heuristika, ali ima šuma jer POS tagovanje nije savršeno.

Najkorisniji pridevi iz dosadašnje heuristike:

- `добар` - najčešći i semantički najstabilniji opis za vino/hranu/služenje.
- `печен` - naročito za jagnjetinu.
- `млад` - u vezi sa jagnjetinom.
- `стар` - javlja se u okolini hrane/pića, ali treba proveravati kontekst jer može opisivati nešto drugo u rečenici.
- `најбољи` - važan oblik u segmentu `SRP18950_C1_S002`: najbolja rakija, vino, slatko, živina.

Otvoreno: napraviti čistiju skriptu koja razlikuje direktni pridev uz imenicu od šireg prozora u rečenici.

### 4. Pridevi za opis ženskih osoba

Korisnički cilj: naći prideve kojima se opisuju ženske osobe i videti odnos prema predstavljenim godinama/starosti.

Korišćen metod:

- lista ženskih imena i uloga: Keva, Marijola, Sika, Stefka, Jola, Caja, domaćica, žena, devojka, devojče, baba, gospoja, ženica itd.;
- traženi su obližnji pridevi u istim rečenicama;
- rezultat je heuristički, nije još ručno očišćen.

Koristan nalaz iz dosadašnjeg rada:

- Za ženske likove najvidljiviji su pridevi tipa `леп`, `млад`, `вредан`, `чисмен`, uz porodično/društvene uloge kao `Ивков`.
- Iz probnog brojanja starosnih prideva: `млад` se javlja češće nego `стар` u okolini ženskih referenci.
- Primer sigurnog mesta: `SRP18950_C1_S003`, gde je Keva opisana kao vredna i čismena domaćica.

Oprez:

- automatski nalaz hvata i šum (`а`, skraćenice, oblike koji nisu pravi opis osobe);
- sledeći korak je ručno ili pravilima očistiti listu prideva.

### 5. Pridevi za opis muških osoba

Korisnički cilj: isto kao za ženske osobe, ali za muške likove.

Korišćen metod:

- lista muških imena i uloga: Ivko, Kalča, Kurjak, Smuk, Čapa, Mirko, Svetislav, Mita, Pera, gospodin, domaćin, čovek, predsednik, gost, momak, muž, pop, šegrt itd.;
- traženi su obližnji pridevi u istim rečenicama.

Koristan nalaz iz dosadašnjeg rada:

- Kod muških referenci češće iskaču pridevi i atributi kao `добар`, `стар`, `нов`, `задовољан`, `непознат`, `љутит`, `луд`, `накрив`, `грешан`, `паметан`, `пијан`.
- Iz probnog brojanja starosnih prideva: `стар` se javlja znatno češće nego `млад` u okolini muških referenci.
- Za muške likove ima više društveno-statusnih i karakteroloških opisa, ali i više šuma jer se reči kao `господин`, `човек`, `гост` često pojavljuju u širim formulama.

Oprez:

- ovo još nije čista interpretacija; treba spojiti automatsko brojanje sa citatima po segmentima.

### 5a. Četiri histograma: mlade/starije ženske i muške osobe

Korisnički cilj: napraviti jednu sliku sa četiri histograma, kao četiri box-a, da se uporede pridevi u okolini:

- mladih ženskih osoba;
- starijih/odraslih ženskih osoba;
- mladih muških osoba;
- starijih/odraslih muških osoba.

Kreirana skripta:

- `scripts/plot_gender_age_adjective_histograms.py`

Izlazi:

- `outputs/gender_age_adjective_histograms.png` - slika sa četiri histograma.
- `outputs/gender_age_adjective_histograms.tsv` - tabela brojanja i primeri rečeničnih konteksta.

Metod:

- koriste se tokeni iz `data/linguistic/tokens.jsonl`;
- svaka grupa ima ručno zadate leksičke okidače, npr. `девојка`, `девојче`, `Маријола`, `Сика` za mlade ženske osobe, `Кева`, `домаћица`, `жена`, `удовица` za starije/odrasle ženske osobe, `момак`, `шегрт`, `Светислав`, `Мирко` za mlade muške osobe, `Ивко`, `Калча`, `Курјак`, `председник`, `удовац`, `старац` za starije/odrasle muške osobe;
- pridevi se broje u prozoru od 4 tokena oko okidača;
- `млад` i `стар` su izostavljeni iz stubaca, jer služe kao oznake kategorije;
- uklonjeni su neki očigledni POS/lemmatization šumovi;
- broj na osi je broj rečeničnih konteksta, ne ukupan broj tokena.

Trenutni najvidljiviji obrasci:

- mlade ženske osobe: `леп`, `кротак`, `љутит`, `накрив`, `малецан`;
- starije/odrasle ženske osobe: `чисмен`, `леп`, `убав`, `вредан`, `уморан`;
- mlade muške osobe: podaci su tanji; najviše se vide `нов`, zatim niz jednokratnih prideva;
- starije/odrasle muške osobe: `добар`, `накрив`, `љутит`, `задовољан`, `непознат`, `грешан`.

Oprez:

- ovo je heuristički histogram za vizuelno istraživanje;
- nije konačna književna interpretacija dok se najvažniji pridevi ne provere u segmentima;
- posebno je tanak uzorak za mlade muške osobe, pa ga treba čitati oprezno.

### 6. Mreža susednih lema

Korisnički cilj: napraviti graf/mrežu između imenica, glagola, prideva i predloga, gde su veze direktna susedstva u tekstu.

Korišćeni fajl:

- `data/linguistic/tokens.jsonl`

Kreirana skripta:

- `scripts/plot_pos_adjacency_network.py`

Izlazi:

- `outputs/pos_adjacency_network_final.png` - finalni graf za gledanje.
- `outputs/pos_adjacency_network_organic.png` - organska verzija iz koje se pravi final.
- `outputs/pos_adjacency_edges_readable.tsv` - tabela ivica.
- `outputs/variants/` - stare/probne varijante, sklonjene da ne zbunjuju.

Trenutna logika grafa:

- uzimaju se samo POS klase `NOUN`, `VERB`, `ADJ`, `ADP`;
- veza nastaje kad su dve zadržane leme direktno jedna pored druge u istoj rečenici;
- težina ivice je broj pojavljivanja tog susednog para;
- finalni graf je organski, ne kolonski;
- boja reči označava vrstu reči;
- veličina slova označava učestalost leme;
- debljina ivice označava učestalost susednog para;
- legenda je izmeštena van mreže;
- DejaVu Sans se koristi zbog srpskih karaktera.

Najčešće ivice u tabeli:

- `на` - `слава`: 22
- `кућа` - `у`: 21
- `велим` - `председник`: 14
- `кућа` - `из`: 13
- `председник` - `господин`: 11
- `авлија` - `по`: 11
- `бог` - `фала`: 11
- `у` - `свет`: 10
- `кућа` - `пред`: 9
- `у` - `други`: 9
- `у` - `лов`: 9

### 7. Vizuelne iteracije grafa

Šta je probano:

- prva organska mreža sa krugovima: korisna za grupacije, ali bilo je preklapanja i previše praznog prostora;
- kolonski prikaz po vrstama reči: čitljiv za veze između POS klasa, ali nije ono što je traženo jer gubi organske grupacije;
- panel/komponentni prikaz: previše izdeljen, slabije pokazuje spontanu mrežu;
- finalna verzija: organska mreža bez krugova, samo obojene reči.

Važna odluka:

- Ne koristiti kolonski/panel prikaz kao finalni izlaz.
- Kolonske i panel varijante mogu postojati samo kao eksplicitne probne varijante preko `--variants`.
- `pos_adjacency_network_final.png` se automatski kopira iz organske verzije, da se ne desi ponovno mešanje.

### 8. Mreža likova po ko-pojavljivanju

Korisnički cilj: napraviti mrežu likova slično POS mreži, ali tako da veza znači da se dva lika pojavljuju:

- a) u istoj rečenici;
- b) u istom paragrafu.

Korišćeni fajlovi:

- `data/nel/entity-registry.json` - grupisanje likova i varijanti imena.
- `data/linguistic/entities.jsonl` - pojedinačni pomeni sa `sentence_id` i `paragraph_id`.

Kreirana skripta:

- `scripts/plot_character_cooccurrence_network.py`

Izlazi:

- `outputs/character_cooccurrence_sentence.png` - mreža likova u istoj rečenici.
- `outputs/character_cooccurrence_paragraph.png` - mreža likova u istom paragrafu.
- `outputs/character_cooccurrence_sentence_edges.tsv` - tabela rečeničnih veza.
- `outputs/character_cooccurrence_paragraph_edges.tsv` - tabela paragrafskih veza.

Metod:

- koriste se entiteti tipa `PERS`;
- dodat je `председник`, jer se u registru vodi kao `ROLE`, ali u tekstu funkcioniše kao lik;
- očigledni duplikati su spojeni, npr. Kalča/Kalac i varijante Svetislava;
- očigledni lažni likovi iz NER šuma su isključeni, npr. svetačka imena ili uzvici koji nisu likovi;
- veza se broji jednom po rečenici/paragrafu u kojem se oba lika pojave;
- veličina imena pokazuje broj pominjanja lika;
- debljina ivice pokazuje broj zajedničkih rečenica/paragrafa;
- boja pokazuje automatsku grupu u mreži.

Najjače rečenične veze:

- `Ивко` - `Калча`: 15
- `Ивко` - `председник`: 14
- `Калча` - `Смук`: 12
- `Калча` - `Сика`: 9
- `Ивко` - `Смук`: 6
- `Калча` - `Чапа`: 6
- `Калча` - `председник`: 6

Najjače paragrafske veze:

- `Ивко` - `председник`: 31
- `Ивко` - `Калча`: 28
- `председник` - `Калча`: 19
- `Калча` - `Чапа`: 19
- `Калча` - `Сика`: 16
- `Калча` - `Смук`: 14
- `Ивко` - `Смук`: 9
- `Калча` - `Светислав`: 9

Tumačenje razlike:

- rečenična mreža je stroža i pokazuje neposredno zajedničko pojavljivanje;
- paragrafska mreža je šira i bolje hvata scenu ili epizodu;
- paragrafska mreža prirodno jače povezuje centralne društvene scene: Ivko, Kalča, predsednik, Sika, Smuk, Čapa, Marijola, Kurjak i Svetislav.

### 9. Broj pomena likova po glavama

Korisnički cilj: napraviti graf koji pokazuje koliko se najvažniji likovi pominju u svakoj glavi.

Kreirana skripta:

- `scripts/plot_character_mentions_by_chapter.py`

Izlazi:

- `outputs/character_mentions_by_chapter_heatmap.png` - heatmap pomena likova po glavama.
- `outputs/character_mentions_by_chapter.tsv` - tabela brojeva po glavama.

Metod:

- koristi se `entity-registry.json` za grupisanje likova i `entities.jsonl` za pojedinačne pomene;
- koriste se entiteti tipa `PERS`, uz dodatak `председник` iz `ROLE`, jer funkcioniše kao lik;
- spajaju se očigledne varijante kao Kalča/Kalac i varijante Svetislava;
- izostavljaju se očigledni lažni likovi iz NER šuma;
- prikazuje se prvih 20 likova po ukupnom broju pomena.

Najvidljiviji nalazi:

- `Калча`: 260 pomena, najviše u 3. glavi (135), zatim 1. glava (65).
- `Ивко`: 258 pomena, najviše u 3. glavi (136), zatim 1. glava (86).
- `председник`: 121 pomen, gotovo sav u 3. glavi (116).
- `Сика`, `Чапа`, `Курјак`, `Смук`, `Светислав` takođe imaju najveću koncentraciju u 3. glavi.
- `Мирко` i `Стефка` su vezani za 1. glavu u ovoj top-listi.

## Alati koji su korišćeni

### Python

Koristi se za:

- UTF-8 čitanje JSONL/TSV fajlova;
- brojanje tokena, lema, prideva i ivica;
- proveru da nema replacement karaktera;
- generisanje grafa.

Primer pokretanja:

```powershell
py -3 scripts\plot_pos_adjacency_network.py
```

Primer provere sintakse:

```powershell
py -3 -m py_compile scripts\plot_pos_adjacency_network.py
```

### NetworkX

Koristi se za:

- izgradnju grafa susednih lema;
- čuvanje težina ivica;
- spring/organic raspored komponenti.

### Matplotlib

Koristi se za:

- crtanje PNG mreže;
- kontrolu fonta, boje, debljine ivica, legende i naslova.

### DejaVu Sans

Koristi se kao font jer pravilno prikazuje:

- latinicu sa dijakriticima: `č ć š đ ž`;
- ćirilicu: `Ђђ Ћћ Љљ Њњ Џџ`.

### PowerShell

Koristi se za:

- pokretanje skripti;
- listanje fajlova;
- proveru hash vrednosti finalne i organske slike;
- pomeranje starih probnih izlaza u `outputs/variants`.

Oprez: PowerShell prikaz nije pouzdan dokaz za srpski tekst. Za sadržaj fajla se koristi Python UTF-8.

### Vizuelna provera slike

Koristi se za:

- proveru da graf nije kolonski;
- proveru preklapanja;
- proveru čitljivosti ivica, legende i srpskih karaktera.

## Trenutni status

- Finalni graf je `outputs/pos_adjacency_network_final.png`.
- Finalni graf je organski, bez kolona.
- Čvorovi su reči, ne krugovi.
- Boja reči označava POS.
- Veličina reči označava učestalost leme.
- Debljina ivice označava učestalost susednog para.
- Legenda je ispod grafa i ne preklapa mrežu.
- Srpski karakteri su provereni.

## Otvoreni sledeći koraci

- Napraviti posebnu skriptu ili notebook za hranu i trpezu, sa segmentima i citatima.
- Očistiti prideve za hranu od POS šuma i razlikovati direktne atribute od šireg konteksta.
- Očistiti liste ženskih i muških referenci i razdvojiti imena, uloge, rodbinske odnose i generičke imenice.
- Za starost posebno pratiti parove `млад`/`стар`, ali i srodne izraze: `малолетан`, `старац`, `баба`, `девојка`, `момак`, `удовац`, `удовица`.
- Dodati tabelu sa primerima po segmentima za muške i ženske opise.
- Po potrebi napraviti poseban graf samo za centralne likove, jer opšta POS mreža pokazuje jezičku strukturu, ali ne i sve interpretativne odnose.
