"""Read public token sale announcements and on-chain launch records."""

import base64
from datetime import date, datetime, timezone
from decimal import Decimal
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
import struct
from time import sleep
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

USER_AGENT = "CryptoResearchCatalog/1.0 (read-only token sale discovery)"
SOLANA_RPC = "https://api.mainnet-beta.solana.com"
METADATA_PROGRAM = "metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s"
META_PROGRAMS = {
    6: "MooNyh4CBUYEKyXVnjGYQ8mEiJDpGvJMdvrZx1iGeHV",
    7: "moontUzsdepotRGe5xsfip7vLPTJnVuafqdUWexVnPM",
    8: "moonDJUoHteKkGATejA5bdJVwJ6V6Dg74gyqyJTx73n",
}
BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
CURVE_PRIME = 2**255 - 19
CURVE_D = -121665 * pow(121666, -1, CURVE_PRIME) % CURVE_PRIME
LAUNCH = sha256(b"account:Launch").digest()[:8]
OLD_LAUNCH = sha256(b"account:OldLaunch").digest()[:8]
COINLIST_FEEDS = ("https://blog.coinlist.co/tag/adopters/rss/", "https://blog.coinlist.co/rss/")
CAKE_FEED = "https://forum.pancakeswap.finance/tag/cake-pad.rss"


def download(url, payload=None):
    headers = {"User-Agent": USER_AGENT}
    if payload is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(payload).encode()
    with urlopen(Request(url, data=payload, headers=headers), timeout=12) as response:
        data = response.read(8_000_001)
    if len(data) > 8_000_000:
        raise ValueError("public response exceeded the catalog size limit")
    return data


def date_of(value):
    return value.astimezone(timezone.utc).date().isoformat() if value else None


def source_row(source, identifier, name, symbol, network, source_url, opens=None, closes=None,
               stage=None, kind="Token sale", exact_times=False, terms=None, starter=None):
    if opens and closes and closes < opens:
        raise ValueError("sale ends before it opens")
    now = datetime.now(timezone.utc)
    if stage is None:
        stage = "announced"
        if closes and (closes.date() < now.date() or (closes.hour or closes.minute) and closes <= now):
            stage = "closed"
        elif opens and opens > now:
            stage = "scheduled"
        elif opens and closes and opens <= now < closes:
            stage = "open"
    return {"id": identifier, "name": name, "symbol": symbol, "network": network, "type": kind,
            "stage": stage, "opens": date_of(opens), "closes": date_of(closes), "source": source, "sourceUrl": source_url,
            **({"closesAt": closes.isoformat()} if exact_times and closes else {}),
            **({"terms":terms} if terms else {}), **({"starter":starter} if starter else {})}


def https_host(url, hostname):
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.netloc == hostname


class AnnouncementText(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.parts = []
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in {"p", "li", "br", "div", "h2", "h3", "h4", "dt", "dd", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)

    def __str__(self):
        return "".join(self.parts)


def read_rss(data):
    root = ElementTree.fromstring(data)
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise ValueError("expected a public RSS feed")
    return channel.findall("item")


def field_value(text, label):
    match = re.search(r"(?im)^[ \t]*(?:" + label + r")[ \t]*:[ \t]*([^\r\n]+)", text)
    return match[1].strip() if match else ""


MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DATE_WORDS = r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"


def sale_dates(text):
    clock = r"(?:,?\s+(\d{1,2}):?(\d{2})\s+UTC)?"
    day_first = re.compile(rf"\b(\d{{1,2}})\s+({DATE_WORDS})\s+(\d{{4}})\b" + clock, re.I)
    month_first = re.compile(rf"\b({DATE_WORDS})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})\b" + clock, re.I)
    short_range = re.compile(rf"\b({DATE_WORDS})\s+(\d{{1,2}})\s*[-–—]\s*(\d{{1,2}}),?\s+(\d{{4}})\b", re.I)
    found = []
    for pattern, order in [(day_first, (2,1,0)), (month_first, (2,0,1))]:
        for match in pattern.finditer(text):
            year, month, day = [match.groups()[i] for i in order]
            hour, minute = match.groups()[-2:]
            found.append((match.start(),int(year),month,int(day),int(hour or 0),int(minute or 0)))
    for match in short_range.finditer(text):
        month, start, end, year = match.groups()
        found.extend([(match.start(),int(year),month,int(start),0,0), (match.end(),int(year),month,int(end),0,0)])
    dates = []
    for _, year, month, day, hour, minute in sorted(found):
        try:
            date = datetime(year, MONTHS.index(month[:3].title()) + 1, day, hour, minute, tzinfo=timezone.utc)
        except ValueError:
            continue
        if date not in dates:
            dates.append(date)
    return dates[:2]


def reported_amount(value):
    # For lines such as "1 LV = $0.01 USD", use the quote on the right.
    value = re.sub(r"^1\s+\$?[A-Z0-9]+\s*=\s*","",value)
    value = re.sub(r"\s*\(equivalent in [A-Z0-9]+\)$","",value,flags=re.I)
    number = r"((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)"
    currency = r"([A-Z][A-Z0-9]{2,9})"
    patterns = [
        (rf"(?:{currency}\s*)?\$\s*{number}(?:\s+{currency})?", (1,3), 2, "USD"),
        (rf"{currency}\s+{number}", (1,), 2, None),
        (rf"{number}\s+{currency}", (2,), 1, None),
    ]
    for pattern, units, capture, fallback in patterns:
        match = re.fullmatch(pattern,value.strip())
        if not match:
            continue
        quotes = {match[unit] for unit in units if match[unit]}
        if len(quotes) > 1:
            return None
        quote = next(iter(quotes),fallback)
        if fallback == "USD" and quote != "USD":
            return None
        amount = Decimal(match[capture].replace(",",""))
        if 0 < amount < Decimal("1e21"):
            return quote,float(amount)
    return None


def announcement_terms(content):
    values = {}
    labels = {
        "price": r"Public offer price|Public sale price|Sale price per token|Token price|Price per token",
        "publicCap": r"Public sale hard cap|Hard cap|Maximum raise",
        "raiseTarget": r"Target raise amount|Amount to be raised|Raise target",
    }
    for key, label in labels.items():
        value = field_value(content,label)
        if key == "raiseTarget":
            value = re.sub(r"\s+in [A-Z0-9]+(?: tokens)?$","",value)
        amount = reported_amount(value)
        if amount is None:
            continue
        quote, number = amount
        if values.setdefault("currency",quote) == quote:
            values[key] = number
    return values


def published_token_quantity(value, symbol):
    if not symbol:
        return None
    match = re.fullmatch(r"([\d,]+(?:\.\d+)?)\s+\$?" + re.escape(symbol) + r"(?:[ ]*\([^)]*\))?",value,re.I)
    if not match:
        return None
    try:
        amount = Decimal(match[1].replace(",",""))
    except ArithmeticError:
        return None
    return float(amount) if 0 < amount < Decimal("1e24") else None


def published_unlocks(content, symbol):
    heading = re.compile(r"(?:Token )?(?:Unlock schedule|Vesting schedule|Vesting)(?:\s*:\s*(.*))?", re.I)
    quantity = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\s+\$?" + re.escape(symbol)
    calendar_date = rf"(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}} (?:{DATE_WORDS}) \d{{4}}|(?:{DATE_WORDS}) \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}})"
    amount_first = re.compile(rf"(?P<amount>{quantity})\s+(?:unlocks? on|on)\s+(?P<date>{calendar_date})(?: UTC)?\.?$", re.I)
    date_first = re.compile(rf"(?P<date>{calendar_date})(?: UTC)?\s*(?:[:–—]|\s-\s)\s*(?P<amount>{quantity})(?: unlocks?)?\.?$", re.I)
    note = ""
    events = {}
    in_schedule = False
    for raw in content.splitlines():
        line = raw.strip()
        if not line:
            continue
        label = heading.fullmatch(line)
        if label:
            in_schedule = True
            line = label[1] or ""
            if line and not note:
                note = line[:200]
        if not in_schedule or not line:
            continue
        found = False
        for part in line.split(";"):
            match = amount_first.fullmatch(part.strip()) or date_first.fullmatch(part.strip())
            if not symbol or not match:
                continue
            raw_date = match["date"]
            try:
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}",raw_date):
                    day = date.fromisoformat(raw_date).isoformat()
                else:
                    dates = sale_dates(raw_date)
                    day = date_of(dates[0]) if dates else None
            except ValueError:
                continue
            amount = published_token_quantity(match["amount"],symbol)
            if day and amount:
                events[day,amount] = {"date":day,"amount":amount}
                found = True
        if not label and not found:
            in_schedule = False
    return note, sorted(events.values(),key=lambda row: (row["date"],row["amount"]))[:24]


def announcement_starter(content, symbol):
    starter = {}
    for key,label in (
        ("maximum",r"Maximum token supply|Maximum supply|Max token supply|Max supply"),
        ("total",r"Total token supply|Total supply"),
        ("offered",r"Allocated supply|Tokens for sale|CAKE\.PAD tokens|IFO tokens|Public sale allocation"),
    ):
        value = field_value(content,label)
        amount = published_token_quantity(value,symbol)
        if amount:
            starter[key] = amount
    website = field_value(content,r"Website|Official website")
    if re.fullmatch(r"https://[^\s<>]+",website) and urlsplit(website).hostname:
        starter["website"] = website
    contract = field_value(content,r"(?:[A-Z0-9]+ )?(?:official )?token contract(?: address)?")
    if re.fullmatch(r"0x[a-fA-F0-9]{40}|[1-9A-HJ-NP-Za-km-z]{32,44}",contract):
        starter["contract"] = contract
    note, unlocks = published_unlocks(content,symbol)
    if note:
        starter["unlockNote"] = note
    if unlocks:
        starter["unlocks"] = unlocks
    return starter


def collect_cake():
    return parse_cake_feed(download(CAKE_FEED))


def parse_cake_feed(data):
    sales = []
    for item in read_rss(data):
        title = item.findtext("title", "")
        link = item.findtext("link", "")
        match = re.fullmatch(r"(.+?)\s+CAKE\.PAD(?:\s+Discussion Thread)?", title, re.I)
        if not match or not https_host(link, "forum.pancakeswap.finance") or not any(category.text == "Governance" for category in item.findall("category")):
            continue
        content = str(AnnouncementText(item.findtext("description", "")))
        token = field_value(content, r"Token Name\s*(?:and|&)\s*Ticker")
        name, _, symbol = token.partition(",")
        symbol = symbol.strip().lstrip("$")
        if not symbol:
            quantity = field_value(content, r"CAKE\.PAD tokens|IFO tokens")
            ticker = re.match(r"[\d,.]+\s+\$?([A-Z][A-Z0-9]{0,19})\b", quantity)
            symbol = ticker[1] if ticker else ""
        if not re.fullmatch(r"[A-Z0-9]{1,20}", symbol):
            symbol = ""
        network = field_value(content, r"Chain|Network")
        period = field_value(content, r"Event Period|Sale Period|CAKE\.PAD Event Period|IFO period")
        if period:
            dates = sale_dates(period)
        else:
            dates = sale_dates(field_value(content, "Start date") + " - " + field_value(content, "End date"))
        sales.append(source_row("PancakeSwap CAKE.PAD", link, name.strip() or match[1], symbol, network, link,
                                *(dates + [None] * (2-len(dates))),terms=announcement_terms(content),
                                starter=announcement_starter(content,symbol)))
    return sales


def collect_coinlist():
    sales = {}
    errors = []
    for url in COINLIST_FEEDS:
        try:
            for row in parse_coinlist_feed(download(url)):
                sales[row["id"]] = row
        except (OSError, ValueError, ElementTree.ParseError) as error:
            errors.append(error)
    if len(errors) == len(COINLIST_FEEDS):
        raise ValueError("CoinList announcement feeds unavailable") from errors[0]
    return list(sales.values())


def parse_coinlist_feed(data):
    sales = []
    content_tag = "{http://purl.org/rss/1.0/modules/content/}encoded"
    title_pattern = re.compile(r"^Announcing (?:the )?(.+?) (?:Token Sale|Public Sale|Community Sale|Token Auction) on CoinList[!.]?$", re.I)
    for item in read_rss(data):
        match = title_pattern.fullmatch(item.findtext("title", "").strip())
        link = item.findtext("link", "")
        if not match or not https_host(link, "blog.coinlist.co"):
            continue
        content = str(AnnouncementText(item.findtext(content_tag) or item.findtext("description", "")))
        symbol = field_value(content, r"Token|Token ticker|Ticker").lstrip("$")
        if not symbol:
            allocation = field_value(content, r"Allocated supply|Tokens for sale")
            ticker = re.match(r"[\d,.]+\s+\$?([A-Z][A-Z0-9]{0,19})\b", allocation)
            symbol = ticker[1] if ticker else ""
        if not re.fullmatch(r"[A-Z0-9]{1,20}", symbol):
            symbol = ""
        network = field_value(content, r"Token network|Token chain|Blockchain")
        period = field_value(content, r"Purchase period|Sale period|Sale window|Sale dates|Token sale dates")
        if not period:
            inline = re.search(r"(?i)(?:purchase period|sale window)[, ]+([^\n.]+)", content)
            period = inline[1] if inline else ""
        dates = sale_dates(period)
        sales.append(source_row("CoinList", link, match[1], symbol, network, link,
                                *(dates + [None] * (2-len(dates))),terms=announcement_terms(content),
                                starter=announcement_starter(content,symbol)))
    return sales


def base58_encode(data):
    number = int.from_bytes(data, "big")
    encoded = ""
    while number:
        number, digit = divmod(number, 58)
        encoded = BASE58[digit] + encoded
    return "1" * (len(data) - len(data.lstrip(b"\0"))) + encoded


def base58_decode(encoded):
    number = 0
    for char in encoded:
        number = number * 58 + BASE58.index(char)
    return b"\0" * (len(encoded) - len(encoded.lstrip("1"))) + number.to_bytes((number.bit_length()+7)//8, "big")


def metadata_address(mint):
    program = base58_decode(METADATA_PROGRAM)
    for bump in range(255, -1, -1):
        address = sha256(b"metadata" + program + mint + bytes([bump]) + program + b"ProgramDerivedAddress").digest()
        y = int.from_bytes(address, "little") & (2**255 - 1)
        denominator = (CURVE_D * y*y + 1) % CURVE_PRIME
        if y >= CURVE_PRIME or not denominator:
            return base58_encode(address)
        square = (y*y - 1) * pow(denominator, -1, CURVE_PRIME) % CURVE_PRIME
        if pow(square, (CURVE_PRIME-1)//2, CURVE_PRIME) == CURVE_PRIME-1:
            return base58_encode(address)
    raise ValueError("unable to derive Solana metadata address")


def solana(method, params):
    result = json.loads(download(SOLANA_RPC, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}))
    if "result" not in result:
        raise ValueError(f"public Solana node declined {method}")
    return result["result"]


class Borsh:
    def __init__(self, data, offset):
        self.data = data
        self.offset = offset

    def read(self, size):
        if self.offset + size > len(self.data):
            raise ValueError("truncated Solana account")
        start = self.offset
        self.offset += size
        return self.data[start:self.offset]

    def integer(self, layout):
        return struct.unpack(layout, self.read(struct.calcsize(layout)))[0]

    def option(self, layout):
        present = self.integer("<B")
        if present not in (0,1):
            raise ValueError("invalid Solana account option")
        return self.integer(layout) if present else None

    def string(self):
        return self.read(self.integer("<I")).decode("utf-8").strip("\x00 ")


def decode_meta_launch(data, version):
    if data[:8] not in (LAUNCH, OLD_LAUNCH):
        raise ValueError("unexpected MetaDAO account")
    borsh = Borsh(data, 9)
    minimum = borsh.integer("<Q")
    borsh.read(8)  # Monthly spending limit.
    members = borsh.integer("<I")
    if members > 10:
        raise ValueError("invalid MetaDAO team size")
    borsh.read(32*members + 32*4 + 1)
    mint = borsh.read(32)
    quote = borsh.read(32)
    start = borsh.option("<q")
    end = borsh.option("<q")
    borsh.read(8)
    if version == 6:
        borsh.option("<Q")
    status = borsh.integer("<B")
    borsh.read(8)
    seconds = borsh.integer("<I")
    if status > 4:
        raise ValueError("invalid MetaDAO launch state")
    opens = datetime.fromtimestamp(start, timezone.utc) if start else None
    closes = datetime.fromtimestamp(end or start + seconds, timezone.utc) if start else None
    stage = ["announced", "open", "closed", "closed", "closed"][status]
    if stage == "open" and closes and closes <= datetime.now(timezone.utc):
        stage = "closed"
    terms = {"pricing":"variable","capType":"discretionary"}
    if base58_encode(quote) == "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v" and minimum:
        terms.update(currency="USDC",minimumRaise=minimum / 10**6)
    return mint, opens, closes, stage, terms


def collect_metadao():
    launches = []
    for version, program in META_PROGRAMS.items():
        filters = [{"memcmp": {"offset": 0, "bytes": base58_encode(LAUNCH)}}]
        accounts = solana("getProgramAccounts", [program, {"encoding": "base64", "filters": filters}])
        for account in accounts:
            launch = decode_meta_launch(base64.b64decode(account["account"]["data"][0]), version)
            launches.append((account["pubkey"], launch))
    results = []
    unique_mints = list(dict.fromkeys(launch[0] for _, launch in launches))
    identities = {}
    for offset in range(0, len(unique_mints), 100):
        mints = unique_mints[offset:offset+100]
        metadata = solana("getMultipleAccounts", [[metadata_address(mint) for mint in mints], {"encoding": "base64"}])
        if len(metadata["value"]) != len(mints):
            raise ValueError("incomplete Solana metadata response")
        for mint, account in zip(mints, metadata["value"]):
            if account is None or account.get("owner") != METADATA_PROGRAM:
                continue
            data = base64.b64decode(account["data"][0])
            if data[33:65] == mint:
                reader = Borsh(data, 65)
                identities[mint] = (reader.string(), reader.string())
    for address, (mint, opens, closes, stage, terms) in launches:
        name, symbol = identities.get(mint, ("",""))
        if name:
            results.append(source_row("MetaDAO", f"solana:{address}", name, symbol, "Solana",
                                      f"https://explorer.solana.com/address/{address}", opens, closes, stage,
                                      exact_times=True,terms=terms,starter={"contract":base58_encode(mint)}))
    return results


FJORD_SITEMAP = "https://v4.fjordfoundry.com/sitemap.xml"
FJORD_CHAINS = {
    "1": ("Ethereum", "https://ethereum-rpc.publicnode.com"),
    "56": ("BNB Chain", "https://bsc-dataseed.bnbchain.org"),
    "137": ("Polygon", "https://polygon-bor-rpc.publicnode.com"),
    "146": ("Sonic", "https://rpc.soniclabs.com"),
    "8453": ("Base", "https://mainnet.base.org"),
}
FJORD_ROUTE = re.compile(r"/sales/(price-discovery|fixed-price|tiered-price)/(\d+)/(0x[a-fA-F0-9]{40})/?")
FJORD_SELECTORS = {
    "start": "ab0bcc41",  # saleStart()
    "end": "c10b9358",  # saleEnd()
    "share": "a8d5fd65",  # share()
    "shareToken": "6c9fa59e",  # shareToken()
    "cancelled": "9a82a09a",  # cancelled()
    "asset": "38d52e0f",  # asset()
    "maxAssets": "21971300",  # maxTotalAssetsIn()
    "collateral": "b2016bd4",  # collateralToken()
    "price": "3257ff91",  # collateralPerShare()
    "quantity": "42c22ff1",  # sharesForSale()
    "decimals": "313ce567",  # decimals()
    "name": "06fdde03",  # name()
    "symbol": "95d89b41",  # symbol()
}


def fjord_listings(data):
    root = ElementTree.fromstring(data)
    namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    if root.tag != namespace + "urlset":
        raise ValueError("expected the Fjord sale sitemap")
    for item in root:
        url = item.findtext(namespace + "loc", "")
        if not https_host(url,"v4.fjordfoundry.com"):
            continue
        match = FJORD_ROUTE.fullmatch(urlsplit(url).path)
        if match:
            mode, chain, pool = match.groups()
            yield item.findtext(namespace + "lastmod", ""), chain, pool.lower(), mode, url


def eth_batch(endpoint, calls):
    values = {}
    for offset in range(0,len(calls),8):
        values.update(eth_call_chunk(endpoint,calls[offset:offset+8]))
    return values


def eth_call_chunk(endpoint, calls):
    requests = [{"jsonrpc": "2.0", "id": i, "method": "eth_call",
                 "params": [{"to": address, "data": "0x" + FJORD_SELECTORS[method]}, "latest"]}
                for i, (address, method) in enumerate(calls)]
    response = json.loads(download(endpoint,requests))
    if not isinstance(response,list) or len(response) != len(requests):
        raise ValueError("public node returned an incomplete EVM response")
    values = {}
    for row in response:
        if "error" in row and "revert" not in row["error"].get("message","").lower():
            raise ValueError("public node declined a contract read: " + row["error"].get("message","unknown reason")[:120])
        value = row.get("result","0x")
        values[row["id"]] = bytes.fromhex(value[2:]) if isinstance(value,str) and value.startswith("0x") else b""
    return {call:values[i] for i, call in enumerate(calls)}


def evm_text(data):
    if len(data) == 32:
        return data.rstrip(b"\0").decode("utf-8",errors="replace").strip()
    if len(data) < 64 or int.from_bytes(data[:32],"big") != 32:
        return ""
    length = int.from_bytes(data[32:64],"big")
    if not 0 < length <= min(160,len(data)-64):
        return ""
    return data[64:64+length].decode("utf-8",errors="replace").strip()


FJORD_TERMS = {
    "price-discovery": ("share","asset","maxAssets"),
    "fixed-price": ("shareToken","collateral","price","quantity"),
    "tiered-price": ("shareToken",),
}


def fjord_amounts(mode, values, quote, precision, token_precision):
    terms = {"pricing":"variable"} if mode != "fixed-price" else {}
    if mode == "price-discovery" and values.get("maxAssets") == 0:
        terms["capType"] = "uncapped"
    if not re.fullmatch(r"[A-Z][A-Z0-9]{2,9}",quote) or precision is None or precision > 36:
        return terms
    if mode == "price-discovery" and values.get("maxAssets"):
        terms.update(currency=quote,publicCap=values["maxAssets"] / 10**precision)
    if mode == "fixed-price" and values.get("price"):
        price = Decimal(values["price"]) / Decimal(10)**precision
        terms.update(currency=quote,price=float(price))
        if values.get("quantity") and token_precision is not None and token_precision <= 36:
            terms["publicCap"] = float(price * Decimal(values["quantity"]) / Decimal(10)**token_precision)
    return terms


def fjord_rows(chain, listings):
    network, endpoint = FJORD_CHAINS[chain]
    entries = sorted(set(listings),reverse=True)[:12]
    sales = []
    batch_size = 2 if chain == "8453" else 4
    for offset in range(0,len(entries),batch_size):
        if chain == "8453" and offset:
            sleep(1.1)  # The public Base node allows 25 calls per second, including batch entries.
        batch = entries[offset:offset+batch_size]
        fields = [(pool,method) for _,_,pool,mode,_ in batch for method in
                  ("start","end","cancelled",*FJORD_TERMS[mode])]
        response = eth_batch(endpoint,fields)
        pools = []
        for _,_,pool,mode,url in batch:
            start = response[pool,"start"]
            end = response[pool,"end"]
            token = response[pool,FJORD_TERMS[mode][0]]
            if any(len(item) != 32 for item in (start,end,token)) or not any(token):
                continue
            start, end = (int.from_bytes(value,"big") for value in (start,end))
            if not 1500000000 < start < end < 4102444800:
                continue
            cancelled = response[pool,"cancelled"]
            phase = "canceled" if cancelled and int.from_bytes(cancelled,"big") else None
            quote = response.get((pool,"asset" if mode == "price-discovery" else "collateral"),b"")
            collateral = "0x" + quote[-20:].hex() if len(quote) == 32 and any(quote) else None
            pools.append((pool,mode,url,"0x" + token[-20:].hex(),start,end,phase,collateral))
        token_calls = {}
        for _,mode,_,token,_,_,_,collateral in pools:
            token_calls.update(dict.fromkeys((token,method) for method in ("name","symbol")))
            if collateral:
                token_calls.update(dict.fromkeys((collateral,method) for method in ("symbol","decimals")))
                if mode == "fixed-price":
                    token_calls[token,"decimals"] = None
        if not token_calls:
            continue
        token_data = eth_batch(endpoint,list(token_calls))
        for pool,mode,url,token,start,end,phase,collateral in pools:
            name = evm_text(token_data[token,"name"])
            symbol = evm_text(token_data[token,"symbol"])
            if name:
                kind = {"price-discovery":"Price discovery","fixed-price":"Fixed-price sale","tiered-price":"Tiered sale"}[mode]
                amounts = {key:int.from_bytes(response[pool,key],"big") for key in ("maxAssets","price","quantity")
                           if len(response.get((pool,key),b"")) == 32}
                quote = evm_text(token_data[collateral,"symbol"]).upper() if collateral else ""
                decimals = token_data.get((collateral,"decimals"),b"")
                token_decimals = token_data.get((token,"decimals"),b"")
                terms = fjord_amounts(mode,amounts,quote,
                                      int.from_bytes(decimals,"big") if len(decimals) == 32 else None,
                                      int.from_bytes(token_decimals,"big") if len(token_decimals) == 32 else None)
                sales.append(source_row("Fjord Foundry",f"eip155:{chain}:{pool}",name,symbol,network,url,
                                        datetime.fromtimestamp(start,timezone.utc),datetime.fromtimestamp(end,timezone.utc),
                                        phase,kind,exact_times=True,terms=terms,starter={"contract":token}))
    if entries and not sales:
        raise ValueError("no compatible sale contracts returned data")
    return sales


def sources():
    # Load the sitemap once and share it across the chain collectors. Feed
    # and RPC failures are handled separately by the catalog refresher.
    from functools import lru_cache
    from threading import Lock

    @lru_cache(maxsize=1)
    def get_listings():
        return tuple(fjord_listings(download(FJORD_SITEMAP)))

    lock = Lock()

    def collect_fjord(chain):
        with lock:
            listings = get_listings()
        return fjord_rows(chain,(item for item in listings if item[1] == chain))

    return {
        "metadao": collect_metadao,
        "cakepad": collect_cake,
        "coinlist": collect_coinlist,
        **{f"fjord:{chain}": (lambda chain=chain: collect_fjord(chain)) for chain in FJORD_CHAINS},
    }
