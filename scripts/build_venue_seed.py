"""Draft dbt_cricket/seeds/venue_aliases.csv from the venues in raw.matches.

Each raw venue name gets a canonical venue (renamed grounds merged), a canonical city and the
cricket country it belongs to (the home board: Caribbean grounds -> West Indies, Wales -> England,
Northern Ireland -> Ireland). Run it again after new venues appear, then review the diff by hand.
Unknown cities are written with country 'UNKNOWN' so the dbt not-null/accepted test flags them.

Run from the repo root:  python scripts/build_venue_seed.py
"""
import collections
import csv
import pathlib

import duckdb

OUT = pathlib.Path("dbt_cricket/seeds/venue_aliases.csv")

CITY_ALIASES = {
    "Bangalore": "Bengaluru", "Chittagong": "Chattogram", "Dharmasala": "Dharamsala",
    "Port Elizabeth": "Gqeberha", "Londonderry": "Bready", "Derry": "Bready",
    "Port  Soif": "Port Soif", "Mirpur": "Dhaka", "Mong Kok": "Hong Kong",
    "Antigua": "North Sound", "Barbados": "Bridgetown", "St Kitts": "Basseterre",
    "Dominica": "Roseau", "Guyana": "Providence", "Jamaica": "Kingston",
    "St Vincent": "Kingstown", "St Lucia": "Gros Islet", "Trinidad": "Port of Spain",
    "Victoria": "Geelong",
}

# Renamed or differently spelled grounds -> one canonical (latest) name
VENUE_MERGES = {
    "National Bank Cricket Arena, Karachi": "National Stadium, Karachi",
    "Sardar Patel Stadium, Motera, Ahmedabad": "Narendra Modi Stadium, Ahmedabad",
    "M Chinnaswamy Stadium, Bangalore": "M Chinnaswamy Stadium, Bengaluru",
    "Zahur Ahmed Chowdhury Stadium, Chittagong": "Zahur Ahmed Chowdhury Stadium, Chattogram",
    "Punjab Cricket Association Stadium, Mohali, Chandigarh":
        "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh",
    "Feroz Shah Kotla, Delhi": "Arun Jaitley Stadium, Delhi",
    "Arun Jaitley Stadium": "Arun Jaitley Stadium, Delhi",
    "St George's Park, Port Elizabeth": "St George's Park, Gqeberha",
    "Metricon Stadium, Carrara": "People First Stadium, Carrara",
    "Simonds Stadium, South Geelong, Victoria": "GMHBA Stadium, South Geelong, Victoria",
    "Westpac Stadium, Wellington": "Sky Stadium, Wellington",
    "Hnry Stadium, Wellington": "Sky Stadium, Wellington",
    "Subrata Roy Sahara Stadium, Pune": "Maharashtra Cricket Association Stadium, Pune",
    "Saurashtra Cricket Association Stadium, Rajkot": "Niranjan Shah Stadium, Rajkot",
    "Sao Fernando Polo and Cricket Club, Campo Sede": "Sao Fernando Polo and Cricket Club",
    "Happy Valley Ground 2": "Happy Valley Ground 2, Episkopi",
}

# Venues whose city is missing or ambiguous in the source
VENUE_CITY = {
    "Mombasa Sports Club Ground": "Mombasa",
    "White Hill Field, Sandys Parish": "Sandys Parish",
    "National Stadium, Hamilton": "Hamilton (Bermuda)",
}

COUNTRY_CITIES = {
    "Pakistan": ["Karachi", "Lahore", "Multan", "Rawalpindi"],
    "United Arab Emirates": ["Abu Dhabi", "Dubai", "Sharjah"],
    "India": ["Ahmedabad", "Bengaluru", "Chandigarh", "New Chandigarh", "Chennai", "Cuttack",
              "Delhi", "Dharamsala", "Guwahati", "Gwalior", "Hyderabad", "Indore", "Jaipur",
              "Kanpur", "Kolkata", "Lucknow", "Mumbai", "Nagpur", "Pune", "Raipur", "Rajkot",
              "Ranchi", "Thiruvananthapuram", "Visakhapatnam"],
    "Sri Lanka": ["Colombo", "Dambulla", "Hambantota", "Kandy"],
    "Bangladesh": ["Chattogram", "Dhaka", "Fatullah", "Khulna", "Sylhet"],
    "Australia": ["Adelaide", "Brisbane", "Cairns", "Canberra", "Carrara", "Darwin", "Geelong",
                  "Hobart", "Melbourne", "Perth", "Sydney", "Townsville"],
    "New Zealand": ["Auckland", "Christchurch", "Dunedin", "Hamilton", "Mount Maunganui",
                    "Napier", "Nelson", "Queenstown", "Wellington"],
    "England": ["Birmingham", "Bristol", "Cardiff", "Chester-le-Street", "Leeds", "London",
                "Manchester", "Nottingham", "Southampton", "Taunton"],
    "South Africa": ["Benoni", "Bloemfontein", "Cape Town", "Centurion", "Durban",
                     "East London", "Gqeberha", "Johannesburg", "Kimberley", "Paarl",
                     "Potchefstroom"],
    "West Indies": ["North Sound", "Coolidge", "Bridgetown", "Basseterre", "Roseau",
                    "Gros Islet", "Providence", "Kingston", "Kingstown", "St George's",
                    "Tarouba", "Port of Spain"],
    "Zimbabwe": ["Bulawayo", "Harare"],
    "Ireland": ["Belfast", "Bready", "Dublin"],
    "Scotland": ["Edinburgh", "Glasgow"],
    "Netherlands": ["Amstelveen", "Deventer", "Rotterdam", "The Hague", "Utrecht"],
    "United States of America": ["Dallas", "Houston", "Lauderhill", "New York"],
    "Canada": ["King City"],
    "Kenya": ["Mombasa", "Nairobi"],
    "Uganda": ["Entebbe", "Jinja", "Kampala"],
    "Tanzania": ["Dar-es-Salaam"],
    "Rwanda": ["Kigali City"],
    "Nigeria": ["Abuja", "Lagos"],
    "Ghana": ["Accra"],
    "Botswana": ["Gaborone"],
    "Namibia": ["Windhoek"],
    "Malawi": ["Blantyre"],
    "Eswatini": ["Malkerns"],
    "Nepal": ["Kathmandu", "Kirtipur"],
    "Oman": ["Al Amarat"],
    "Qatar": ["Doha"],
    "Malaysia": ["Bangi", "Kuala Lumpur"],
    "Singapore": ["Singapore"],
    "Thailand": ["Bangkok"],
    "Indonesia": ["Bali"],
    "Hong Kong": ["Hong Kong"],
    "China": ["Hangzhou"],
    "South Korea": ["Incheon"],
    "Japan": ["Nisshin", "Sano"],
    "Bhutan": ["Gelephu"],
    "Papua New Guinea": ["Port Moresby"],
    "Samoa": ["Apia"],
    "Vanuatu": ["Port Vila"],
    "Bermuda": ["Sandys Parish", "Hamilton (Bermuda)"],
    "Cayman Islands": ["George Town"],
    "Argentina": ["Buenos Aires"],
    "Brazil": ["Seropedica"],
    "Colombia": ["Bogota"],
    "Costa Rica": ["Guacima"],
    "Mexico": ["Naucalpan"],
    "Panama": ["Panama City"],
    "Falkland Islands": ["Stanley"],
    "Guernsey": ["Castel", "Port Soif", "St Peter Port"],
    "Jersey": ["St Saviour"],
    "Gibraltar": ["Gibraltar"],
    "Spain": ["Almeria", "Murcia"],
    "Portugal": ["Albergaria"],
    "France": ["Dreux"],
    "Belgium": ["Ghent", "Waterloo", "Zemst"],
    "Luxembourg": ["Walferdange"],
    "Germany": ["Krefeld"],
    "Austria": ["Graz", "Latschach"],
    "Italy": ["Rome", "Spinaceto"],
    "Malta": ["Marsa"],
    "Cyprus": ["Episkopi"],
    "Czech Republic": ["Prague"],
    "Hungary": ["Szodliget"],
    "Romania": ["Ilfov County"],
    "Bulgaria": ["Sofia"],
    "Serbia": ["Belgrade"],
    "Croatia": ["Zagreb"],
    "Estonia": ["Tallinn"],
    "Finland": ["Kerava", "Vantaa"],
    "Denmark": ["Brondby", "Copenhagen", "Ishoj", "Koge"],
    "Norway": ["Oslo"],
    "Sweden": ["Stockholm"],
}
CITY_COUNTRY = {city: country for country, cities in COUNTRY_CITIES.items() for city in cities}


def main() -> None:
    con = duckdb.connect("data/cricket.duckdb", read_only=True)
    rows = con.execute("select venue_raw, city, count(*) from raw.matches group by all").fetchall()
    con.close()

    cities = collections.defaultdict(collections.Counter)
    for venue, city, n in rows:
        if city:
            cities[venue][CITY_ALIASES.get(city, city)] += n

    out = []
    for venue in sorted({r[0] for r in rows}):
        city = VENUE_CITY.get(venue) or (cities[venue].most_common(1)[0][0] if cities[venue] else None)
        if city is None and "," in venue:
            city = CITY_ALIASES.get(venue.rsplit(",", 1)[1].strip(), venue.rsplit(",", 1)[1].strip())
        canonical = VENUE_MERGES.get(venue, venue)
        out.append({"raw_venue": venue, "venue": canonical, "city": city or "UNKNOWN",
                    "country": CITY_COUNTRY.get(city, "UNKNOWN")})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["raw_venue", "venue", "city", "country"])
        w.writeheader()
        w.writerows(out)
    unknown = [r["raw_venue"] for r in out if "UNKNOWN" in (r["city"], r["country"])]
    print(f"{len(out)} venues -> {OUT} | {len(set(r['venue'] for r in out))} canonical"
          f" | unknown: {unknown or 'none'}")


if __name__ == "__main__":
    main()
