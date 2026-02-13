import re

TARGET_TITLES = [
    "software engineer",
    "sr software engineer",
    "senior software engineer",
    "founding engineer",
    "forward deployed engineer",
]

US_STATE_ABBR = {
    "AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA","HI","ID","IL","IN","IA","KS","KY","LA",
    "ME","MD","MA","MI","MN","MS","MO","MT","NE","NV","NH","NJ","NM","NY","NC","ND","OH","OK","OR",
    "PA","RI","SC","SD","TN","TX","UT","VT","VA","WA","WV","WI","WY","DC"
}

US_STATE_NAMES = {
    "alabama","alaska","arizona","arkansas","california","colorado","connecticut","delaware","florida","georgia",
    "hawaii","idaho","illinois","indiana","iowa","kansas","kentucky","louisiana","maine","maryland","massachusetts",
    "michigan","minnesota","mississippi","missouri","montana","nebraska","nevada","new hampshire","new jersey",
    "new mexico","new york","north carolina","north dakota","ohio","oklahoma","oregon","pennsylvania","rhode island",
    "south carolina","south dakota","tennessee","texas","utah","vermont","virginia","washington","west virginia",
    "wisconsin","wyoming","district of columbia"
}


def is_target_title(title: str) -> bool:
    if not title:
        return False
    t = title.strip().lower()
    return any(k in t for k in TARGET_TITLES)


def is_us_location(location: str) -> bool:
    if not location:
        return False
    loc = location.strip().lower()

    if "united states" in loc or "u.s." in loc or "usa" in loc or "us-only" in loc:
        return True

    if "remote" in loc and ("us" in loc or "united states" in loc or "usa" in loc):
        return True

    for name in US_STATE_NAMES:
        if name in loc:
            return True

    # City, ST pattern
    m = re.search(r",\s*([A-Z]{2})\b", location)
    if m:
        return m.group(1) in US_STATE_ABBR

    # Standalone state abbreviation
    tokens = re.split(r"[^A-Za-z]", location.upper())
    if any(tok in US_STATE_ABBR for tok in tokens):
        return True

    return False
