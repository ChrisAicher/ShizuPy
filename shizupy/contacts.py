"""Local contacts, source records and vCard interchange."""
import re
from pathlib import Path


def _client(client):
    if client is None:
        from . import ShizuPy
        return ShizuPy()
    return client


def get_contacts(client=None):
    return _client(client).contacts()


def get_sources(client=None):
    """Return local raw contact sources and their data MIME types."""
    return _client(client)._get("/contacts/sources")


def add_contact(name, phone_numbers, client=None):
    return _client(client)._post("/contacts", {"name": name, "phone_numbers": phone_numbers})


def escape(value):
    return (value.replace("\\", "\\\\").replace("\r\n", "\n").replace("\r", "\n")
            .replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,"))


def unescape(value):
    return re.sub(r"\\([\\,;nN])", lambda m: "\n" if m[1] in "nN" else m[1], value)


def fold(line):
    parts = []
    part = ""
    size = 0
    for char in line:
        width = len(char.encode("utf-8"))
        if size + width > 75:
            parts.append(part)
            part, size = " ", 1
        part += char
        size += width
    return "\r\n".join([*parts, part])


def export_vcard(destination, contacts=None, client=None, *, overwrite=False):
    """Export names and phone numbers to UTF-8 vCard 3.0."""
    if contacts is None:
        contacts = get_contacts(client)
    grouped = {}
    for contact in contacts:
        key = contact["contact_id"]
        name, numbers = grouped.setdefault(key, (contact["display_name"], set()))
        numbers.add(contact["phone_number"])
    path = Path(destination)
    with path.open("w" if overwrite else "x", encoding="utf-8", newline="") as file:
        for name, numbers in grouped.values():
            lines = ["BEGIN:VCARD", "VERSION:3.0", "N:;" + escape(name) + ";;;",
                     "FN:" + escape(name)]
            lines.extend("TEL;TYPE=VOICE:" + escape(number) for number in sorted(numbers))
            lines.append("END:VCARD")
            file.write("\r\n".join(map(fold, lines)) + "\r\n")
    return path


def parse_vcards(text):
    """Read FN and TEL from UTF-8 vCard 3.0/4.0 records."""
    text = re.sub(r"\r?\n[ \t]", "", text.lstrip("\ufeff"))
    cards = []
    card = None
    for line in text.splitlines():
        if line.upper() == "BEGIN:VCARD":
            card = {"name": None, "numbers": []}
        elif line.upper() == "END:VCARD":
            if card and card["name"] and card["numbers"]:
                cards.append(card)
            card = None
        elif card is not None and ":" in line:
            key, value = line.split(":", 1)
            key = key.split(";", 1)[0].rsplit(".", 1)[-1].upper()
            if key == "FN":
                card["name"] = unescape(value)
            elif key == "N" and not card["name"]:
                parts = re.split(r"(?<!\\);", value)
                parts += [""] * (5 - len(parts))
                card["name"] = " ".join(unescape(parts[i]) for i in (3, 1, 2, 0, 4)
                                        if parts[i])
            elif key == "TEL":
                number = value.removeprefix("tel:").removeprefix("TEL:")
                if number:
                    card["numbers"].append(unescape(number))
    return cards


def import_vcard(source, client=None):
    """Create one local contact per card, using its name and phone numbers."""
    cards = parse_vcards(Path(source).read_text(encoding="utf-8-sig"))
    result = []
    for card in cards:
        try:
            result.append(add_contact(card["name"], card["numbers"], client))
        except RuntimeError as exc:
            raise RuntimeError(f"Import stopped after {len(result)} contacts: {exc}") from exc
    return result
