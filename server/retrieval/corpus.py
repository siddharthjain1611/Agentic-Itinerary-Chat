"""Local travel knowledge corpus.

Every fact the system states about a place traces back to one of these entries.
The corpus is deliberately small and hand-curated: it is the *seed* that makes
the grounding story real offline, and it is the same shape a production
crawler would write into the vector store (Section 7.3 of the PRD).

`credibility` is assigned by curation policy, not by the model:
  1.00  official tourism board / government / primary operator
  0.85  established review aggregator with verifiable volume
  0.70  editorial travel publication
  0.55  individual video/creator content
Lower scores get filtered at retrieval time rather than judged by the LLM.
"""

from __future__ import annotations

from typing import Dict, List, Optional

# --- Source registry ---------------------------------------------------------
# Ids are stable and referenced by activities. The generator may only cite ids
# that exist here; unknown ids are dropped by the retriever.

SOURCES: Dict[str, dict] = {
    # --- Official / primary ---
    "tokyo-go-official": {
        "title": "GO TOKYO - Official Tokyo Metropolitan Tourism Guide",
        "url": "https://www.gotokyo.org/en/",
        "source_type": "official",
        "credibility": 1.00,
    },
    "japan-guide-tokyo": {
        "title": "Japan Guide: Tokyo",
        "url": "https://www.japan-guide.com/e/e2000.html",
        "source_type": "official",
        "credibility": 0.95,
    },
    "mlit-japan": {
        "title": "Ministry of Land, Infrastructure, Transport and Tourism (Japan)",
        "url": "https://www.mlit.go.jp/kankocho/",
        "source_type": "official",
        "credibility": 1.00,
    },
    "paris-tourisme-official": {
        "title": "Paris je t'aime - Official Paris Tourism Office",
        "url": "https://parisjetaime.com/eng",
        "source_type": "official",
        "credibility": 1.00,
    },
    # --- Review aggregators ---
    "tripadvisor-sensoji": {
        "title": "Sensoji Temple Reviews - TripAdvisor",
        "url": "https://www.tripadvisor.com/Attraction_Review-g298842-d18330-Reviews-Sensoji_Temple-Asakusa_Tokyo_Kanto.html",
        "source_type": "review",
        "credibility": 0.85,
    },
    "tripadvisor-teamlab": {
        "title": "teamLab Borderless Reviews - TripAdvisor",
        "url": "https://www.tripadvisor.com/Attraction_Review-g298842-d14174939-Reviews-teamLab_Borderless-Azabudai_Hills_Minato_Tokyo.html",
        "source_type": "review",
        "credibility": 0.85,
    },
    "tripadvisor-louvre": {
        "title": "Louvre Museum Reviews - TripAdvisor",
        "url": "https://www.tripadvisor.com/Attraction_Review-g187147-d188442-Reviews-Louvre_Museum-Paris_Ile_de_France.html",
        "source_type": "review",
        "credibility": 0.85,
    },
    "tripadvisor-marais": {
        "title": "Le Marais District Reviews - TripAdvisor",
        "url": "https://www.tripadvisor.com/Tourism-g187147-Paris_ile_de_France-Vacations.html",
        "source_type": "review",
        "credibility": 0.85,
    },
    # --- Editorial ---
    "timeout-tokyo": {
        "title": "Time Out Tokyo: 24 Hours in Tokyo",
        "url": "https://www.timeout.com/tokyo/",
        "source_type": "article",
        "credibility": 0.70,
    },
    "timeout-paris": {
        "title": "Time Out Paris: Local's Guide",
        "url": "https://www.timeout.com/paris/",
        "source_type": "article",
        "credibility": 0.70,
    },
    "lonelyplanet-tokyo": {
        "title": "Lonely Planet: Tokyo",
        "url": "https://www.lonelyplanet.com/japan/tokyo",
        "source_type": "article",
        "credibility": 0.75,
    },
    # --- Video ---
    "yt-tokyo-hidden": {
        "title": "Tokyo Hidden Gems You Must See (Local's Guide)",
        "url": "https://www.youtube.com/results?search_query=tokyo+hidden+gems+local+guide",
        "source_type": "video",
        "credibility": 0.55,
    },
    "yt-paris-3day": {
        "title": "Paris in 3 Days - Complete Itinerary Walkthrough",
        "url": "https://www.youtube.com/results?search_query=paris+3+day+itinerary",
        "source_type": "video",
        "credibility": 0.55,
    },
}


# --- Places ------------------------------------------------------------------
# Each place carries the attributes the generator needs to personalise:
# cost band, tags, suitability flags. These are the levers behind
# "why this, for this persona" rather than generic top-ten lists.

PLACES: List[dict] = [
    # ================= TOKYO =================
    {
        "id": "sensoji",
        "city": "Tokyo",
        "name": "Sensoji Temple (Asakusa)",
        "category": "temple",
        "summary": "Tokyo's oldest temple, founded in 645 AD, at the head of Nakamise shopping street.",
        "duration_minutes": 90,
        "cost_usd": 0.0,
        "tags": ["culture", "history", "photography", "shopping"],
        "kid_friendly": True,
        "indoor": False,
        "hidden_gem": False,
        "source_ids": ["japan-guide-tokyo", "tripadvisor-sensoji", "gotokyo-official"],
        "best_time_of_day": "morning",
        "pros": ["Free entry", "Stays open late so it fits any schedule", "Nakamise street has food stalls for kids"],
        "cons": ["Nakamise-dori is extremely crowded after 10am", "Most of the complex is outdoor"],
        "tips": ["Arrive before 09:00 for photos of the Kaminarimon gate with no crowd"],
    },
    {
        "id": "tsukiji",
        "city": "Tokyo",
        "name": "Tsukiji Outer Market",
        "category": "market",
        "summary": "Street food market running along the Sumida river; the wholesale centre moved to Toyosu in 2018 but the retail market remains.",
        "duration_minutes": 120,
        "cost_usd": 25.0,
        "tags": ["food", "culture", "shopping"],
        "kid_friendly": True,
        "indoor": False,
        "hidden_gem": False,
        "source_ids": ["timeout-tokyo", "gotokyo-official"],
        "best_time_of_day": "morning",
        "pros": ["Incredible street food", "Cash only at most stalls", "Flat and walkable"],
        "cons": ["Very crowded mid-day", "Cash required - carry yen in advance"],
        "tips": ["Go on a weekday morning; the later stalls sell discounted items"],
    },
    {
        "id": "teamlab-borderless",
        "city": "Tokyo",
        "name": "teamLab Borderless",
        "category": "museum",
        "summary": "Immersive digital art museum in Azabudai Hills with mirrored rooms and responsive installations.",
        "duration_minutes": 150,
        "cost_usd": 38.0,
        "tags": ["art", "photography", "family"],
        "kid_friendly": True,
        "indoor": True,
        "hidden_gem": False,
        "source_ids": ["tripadvisor-teamlab", "gotokyo-official"],
        "best_time_of_day": "afternoon",
        "pros": ["Fully indoor - works on a rainy day", "Excellent with children and teenagers", "Tickets sell out days ahead"],
        "cons": ["Expensive", "Timed entry only, no walk-up availability"],
        "tips": ["Book the first morning slot; the afternoon queue is much longer"],
    },
    {
        "id": "meiji-shrine",
        "city": "Tokyo",
        "name": "Meiji Jingu",
        "category": "shrine",
        "summary": "Forest shrine dedicated to Emperor Meiji, with a 70,000-foreigner tree-planting forest around it.",
        "duration_minutes": 90,
        "cost_usd": 0.0,
        "tags": ["culture", "nature", "photography"],
        "kid_friendly": True,
        "indoor": False,
        "hidden_gem": False,
        "source_ids": ["japan-guide-tokyo", "gotokyo-official"],
        "best_time_of_day": "morning",
        "pros": ["Free", "Genuinely peaceful forest setting", "Easy walk from Harajuku"],
        "cons": ["Shrine buildings close early afternoon", "Busy on weekends"],
        "tips": ["Pair with Harajuku Takeshita Street, which is a 10-minute walk"],
    },
    {
        "id": "yanaka-ginza",
        "city": "Tokyo",
        "name": "Yanaka Ginza & Cemetery",
        "category": "neighbourhood",
        "summary": "Old-town neighbourhood with an Edo-period shopping street, a famous cemetery, and almost no tourists.",
        "duration_minutes": 120,
        "cost_usd": 8.0,
        "tags": ["photography", "culture", "walking"],
        "kid_friendly": False,
        "indoor": False,
        "hidden_gem": True,
        "source_ids": ["yt-tokyo-hidden", "timeout-tokyo"],
        "best_time_of_day": "afternoon",
        "pros": ["Genuinely local - almost no tour groups", "Free to walk", "Pairs with Ueno Park"],
        "cons": ["Not much to do in bad weather", "Shops close early"],
        "tips": ["Go on a weekday afternoon; the cemetery is best at golden hour"],
    },
    {
        "id": "shimokitazawa",
        "city": "Tokyo",
        "name": "Shimokitazawa Koenji",
        "category": "neighbourhood",
        "summary": "Youth-culture district of vintage shops, independent cafes, small live-music venues.",
        "duration_minutes": 150,
        "cost_usd": 20.0,
        "tags": ["shopping", "food", "nightlife"],
        "kid_friendly": False,
        "indoor": True,
        "hidden_gem": True,
        "source_ids": ["yt-tokyo-hidden", "timeout-tokyo"],
        "best_time_of_day": "afternoon",
        "pros": ["Best vintage shopping in Tokyo", "Indoor options if it rains", "Very cheap"],
        "cons": ["Crowded on weekends", "Not much for young children"],
        "tips": ["Combine with the Shimokitazawa railway park if travelling with kids"],
    },
    {
        "id": "tokyo-metro",
        "city": "Tokyo",
        "name": "Tokyo Metro / Yamanote Line network",
        "category": "transport",
        "summary": "The subway plus the Yamanote loop line covers nearly every site in this itinerary.",
        "duration_minutes": 45,
        "cost_usd": 2.5,
        "tags": ["transport"],
        "kid_friendly": True,
        "indoor": True,
        "hidden_gem": False,
        "source_ids": ["gotokyo-official", "mlit-japan"],
        "best_time_of_day": "morning",
        "pros": ["A JR Pass or IC card covers it", "Almost no service gaps before midnight"],
        "cons": ["Cash fares at some staffed counters", "Peak-hour trains are very packed"],
        "tips": ["Buy a Suica or PASMO IC card; it works on everything including buses"],
    },
    {
        "id": "ueno-park",
        "city": "Tokyo",
        "name": "Ueno Park",
        "category": "park",
        "summary": "Tokyo's largest park, home to the Tokyo National Museum, a zoo, an aquarium, and cherry trees.",
        "duration_minutes": 120,
        "cost_usd": 0.0,
        "tags": ["nature", "culture", "family"],
        "kid_friendly": True,
        "indoor": False,
        "hidden_gem": False,
        "source_ids": ["gotokyo-official", "japan-guide-tokyo"],
        "best_time_of_day": "morning",
        "pros": ["Free entry", "Zoo, aquarium and museums all inside one park", "Wide flat paths suit a stroller"],
        "cons": ["Busy on weekends and during cherry blossom season", "Several attractions charge separately"],
        "tips": ["Combine with Yanaka Ginza, which borders the north side of the park"],
    },
    {
        "id": "tuileries",
        "city": "Paris",
        "name": "Jardin des Tuileries",
        "category": "park",
        "summary": "Formal garden between the Louvre and Place de la Concorde, with green chairs, fountains and the Ferris wheel in season.",
        "duration_minutes": 90,
        "cost_usd": 0.0,
        "tags": ["nature", "photography", "family"],
        "kid_friendly": True,
        "indoor": False,
        "hidden_gem": False,
        "source_ids": ["paris-tourisme-official", "timeout-paris"],
        "best_time_of_day": "afternoon",
        "pros": ["Free and central", "Green chairs to sit on anywhere", "Ships a small children's carousel in season"],
        "cons": ["No shelter if it rains", "Busy around the Carrousel fountains at weekends"],
        "tips": ["Sits directly between the Louvre and the Orangerie, so it costs no extra travel"],
    },
    {
        "id": "luxembourg-gardens",
        "city": "Paris",
        "name": "Jardin du Luxembourg",
        "category": "park",
        "summary": "17-hectare garden with a palace, sailboats on the pond, and the green chairs Paris is known for.",
        "duration_minutes": 90,
        "cost_usd": 0.0,
        "tags": ["nature", "family", "photography"],
        "kid_friendly": True,
        "indoor": False,
        "hidden_gem": False,
        "source_ids": ["paris-tourisme-official", "timeout-paris"],
        "best_time_of_day": "afternoon",
        "pros": ["Free", "Go-kart and sailing boats the children can use", "Cafés on the edge for a break"],
        "cons": ["Popular with local families at weekends", "Opening hours are tighter than most parks"],
        "tips": ["Go before 15:00 on a weekday; it is quietest then"],
    },
    # ================= PARIS =================
    {
        "id": "louvre",
        "city": "Paris",
        "name": "Louvre Museum",
        "category": "museum",
        "summary": "The world's largest art museum, in a former palace; the Denon wing holds the Mona Lisa and the Winged Victory.",
        "duration_minutes": 180,
        "cost_usd": 29.0,
        "tags": ["art", "history", "culture"],
        "kid_friendly": False,
        "indoor": True,
        "hidden_gem": False,
        "source_ids": ["tripadvisor-louvre", "paris-tourisme-official"],
        "best_time_of_day": "morning",
        "pros": ["Fully indoor", "Timed entry means little queuing", "Exceptional value per hour"],
        "cons": ["Genuinely overwhelming at full size - pick one wing", "Long security queue at peak"],
        "tips": ["Book the Denon wing specifically; the Richelieu wing is usually half-empty"],
    },
    {
        "id": "eiffel-tower",
        "city": "Paris",
        "name": "Eiffel Tower",
        "category": "landmark",
        "summary": "330-metre iron lattice tower on the Champ de Mars, built for the 1889 World's Fair.",
        "duration_minutes": 120,
        "cost_usd": 45.0,
        "tags": ["photography", "history", "landmark"],
        "kid_friendly": True,
        "indoor": False,
        "hidden_gem": False,
        "source_ids": ["paris-tourisme-official", "tripadvisor-marais"],
        "best_time_of_day": "evening",
        "pros": ["Sparkles for five minutes each hour after dark", "The single most photographed site in France"],
        "cons": ["Summit tickets sell out weeks ahead", "The base area is a crush after 17:00"],
        "tips": ["Walk to the Champ de Mars side for the classic photo instead of standing under the tower"],
    },
    {
        "id": "marais",
        "city": "Paris",
        "name": "Le Marais",
        "category": "neighbourhood",
        "summary": "Historic district of courtyards, medieval passages, falafel stands, independent boutiques and street art.",
        "duration_minutes": 180,
        "cost_usd": 35.0,
        "tags": ["food", "shopping", "culture", "walking"],
        "kid_friendly": True,
        "indoor": True,
        "hidden_gem": False,
        "source_ids": ["tripadvisor-marais", "timeout-paris"],
        "best_time_of_day": "afternoon",
        "pros": ["Very walkable and flat", "Half-covered arcades when it rains", "Excellent food density"],
        "cons": ["Rue des Rosiers is extremely crowded at weekends", "Falafel queues can exceed 45 minutes"],
        "tips": ["Visit on a Sunday morning when the arcades are open but the crowds are thin"],
    },
    {
        "id": "musee-orangerie",
        "city": "Paris",
        "name": "Musee de l'Orangerie",
        "category": "museum",
        "summary": "Small museum in the Jardin des Tuileries housing Monet's Water Lilies cyclorama.",
        "duration_minutes": 90,
        "cost_usd": 16.0,
        "tags": ["art", "photography"],
        "kid_friendly": True,
        "indoor": True,
        "hidden_gem": True,
        "source_ids": ["timeout-paris", "paris-tourisme-official"],
        "best_time_of_day": "afternoon",
        "pros": ["One-tenth the size of the Louvre and far less crowded", "Perfect rainy-day substitute", "The Monet rooms alone justify the ticket"],
        "cons": ["Small - about 90 minutes", "No audio guide included"],
        "tips": ["Pairs directly with the Louvre; both are walkable from each other"],
    },
    {
        "id": "montmartre",
        "city": "Paris",
        "name": "Montmartre & Sacre-Coeur",
        "category": "neighbourhood",
        "summary": "Vineyard-covered hilltop village with the Sacre-Coeur basilica and the Place du Tertre artists' square.",
        "duration_minutes": 150,
        "cost_usd": 12.0,
        "tags": ["photography", "culture", "views"],
        "kid_friendly": True,
        "indoor": False,
        "hidden_gem": False,
        "source_ids": ["timeout-paris", "paris-tourisme-official"],
        "best_time_of_day": "morning",
        "pros": ["Best free view over Paris", "Street artists at Place du Tertre", "Vineyard in the centre of the city"],
        "cons": ["Steep hill with many steps", "Extremely crowded in high season - pickpocket risk"],
        "tips": ["Take the funicular up; walking down through the vineyard is the pleasant return"],
    },
    {
        "id": "paris-metro",
        "city": "Paris",
        "name": "Métro & Navigo Easy",
        "category": "transport",
        "summary": "Metro plus RER; the Navigo Easy card is the simplest way to tap in without a paper ticket.",
        "duration_minutes": 40,
        "cost_usd": 3.0,
        "tags": ["transport"],
        "kid_friendly": True,
        "indoor": True,
        "hidden_gem": False,
        "source_ids": ["paris-tourisme-official", "timeout-paris"],
        "best_time_of_day": "morning",
        "pros": ["16 lines, almost everything walkable from a station", "Navigo Easy needs no registration"],
        "cons": ["Paper tickets must be validated or you will be fined", "Last metro around 00:30-01:00"],
        "tips": ["A single t+ ticket covers all metro, bus and tram for two hours"],
    },
]

# --- Things to skip ----------------------------------------------------------
# The "must_skip" surface (PRD 5.2.2). Framed with the reason, which is the
# entire point: telling a traveller *why* saves them a wasted afternoon.

SKIPS: List[dict] = [
    {
        "city": "Paris",
        "activity": "Standing directly under the Eiffel Tower",
        "reason": "The base is permanently congested and you get an obstructed photo. The Champ de Mars side gives the same subject with room to frame it.",
        "source_id": "tripadvisor-marais",
    },
    {
        "city": "Paris",
        "activity": "A full day inside the Louvre",
        "reason": "Most visitors see under a third of the collection and leave exhausted. Two focused wings beat one marathon.",
        "source_id": "tripadvisor-louvre",
    },
    {
        "city": "Tokyo",
        "activity": "Tsukiji at midday on a weekend",
        "reason": "Crowds exceed the space and the food stalls run out by early afternoon. Weekday morning is a completely different place.",
        "source_id": "timeout-tokyo",
    },
    {
        "city": "Tokyo",
        "activity": "teamLab without a pre-booked slot",
        "reason": "It is timed-entry only and walk-ups are refused at peak. No ticket means no entry.",
        "source_id": "tripadvisor-teamlab",
    },
]


def sources_for(source_ids: List[str]) -> List[dict]:
    return [SOURCES[s] for s in source_ids if s in SOURCES]


def places_in_city(city: str) -> List[dict]:
    target = city.strip().lower()
    return [p for p in PLACES if p["city"].strip().lower() == target]


def skips_in_city(city: str) -> List[dict]:
    target = city.strip().lower()
    return [s for s in SKIPS if s["city"].strip().lower() == target]


def get_place(place_id: str) -> Optional[dict]:
    for p in PLACES:
        if p["id"] == place_id:
            return p
    return None


def supported_cities() -> List[str]:
    return sorted({p["city"] for p in PLACES})