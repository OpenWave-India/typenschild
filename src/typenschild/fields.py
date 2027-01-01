"""The values we look for in an inductive proximity sensor datasheet.

Adding a product type means writing another list like this one.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    id: str
    group: str  # identity | sensing | electrical | mechanical
    en: str
    de: str
    kind: str  # text | number | range | choice
    hint: str  # tells the model what to look for
    labels: tuple[str, ...] = ()  # lower-case words that name this value in a datasheet
    avoid: tuple[str, ...] = ()  # words that make a label mean something else
    pattern: str = ""  # for text: keep only the parts that match
    unit: str = ""
    limits: tuple[float, float] = (0, 0)  # plausible values, in `unit`


FIELDS = [
    Field("manufacturer", "identity", "Manufacturer", "Hersteller", "text",
          "company that makes the sensor; often only in the page header, footer or web address",
          ("brand", "www.", "hersteller", "manufacturer", "gmbh", " ag", " inc")),
    Field("type_code", "identity", "Type code", "Typbezeichnung", "text",
          "full type designation of the sensor", ("type", "typ", "item")),
    Field("article_number", "identity", "Article number", "Artikelnummer", "text",
          "order code, part number or ID of the sensor",
          ("part no", "id ", "order code", "ordering code", "teilenummer", "artikelnummer", "part number", "ident")),
    Field("sensing_distance", "sensing", "Rated sensing distance", "Bemessungsschaltabstand", "number",
          "rated or nominal operating distance Sn, not the assured or safe distance",
          ("rated operating distance", "rated switching distance", "sensing range s", "sensing distance", "sn =",
           "bemessungsschaltabstand", "schaltabstand", "rated sensing distance"),
          avoid=("safe", "assured", "secured", "gesichert", "real", "marking"), unit="mm", limits=(0.3, 120)),
    Field("mounting", "sensing", "Mounting", "Einbau", "choice",
          "flush, non-flush or quasi-flush installation",
          ("mounting", "installation", "einbau", "inductive sensor")),
    Field("switching_frequency", "sensing", "Switching frequency", "Schaltfrequenz", "number",
          "maximum switching frequency", ("switching frequency", "switching freq", "schaltfrequenz"),
          unit="Hz", limits=(1, 20000)),
    Field("supply_voltage", "electrical", "Supply voltage", "Betriebsspannung", "range",
          "operating voltage range, lowest and highest",
          ("supply voltage", "operating voltage", "betriebsspannung", "voltage range"), unit="V", limits=(3, 300)),
    Field("output_type", "electrical", "Output", "Ausgang", "choice",
          "transistor output: PNP, NPN or push-pull",
          ("output", "ausgang", "polarity", "ordering code")),
    Field("switching_function", "electrical", "Switching function", "Schaltfunktion", "choice",
          "normally open NO, normally closed NC, or both (complementary)",
          ("switching function", "output function", "operation mode", "switching output", "schaltfunktion",
           "schaltelementfunktion", "ordering code")),
    Field("load_current", "electrical", "Load current", "Laststrom", "number",
          "maximum rated operating or output current",
          ("operating current", "continuous current", "output current", "ausgangsstrom", "betriebsstrom",
           "load current"),
          avoid=("no-load", "no load", "minimum", "min.", "residual", "off-state", "kleinster"), unit="mA", limits=(5, 3000)),
    Field("no_load_current", "electrical", "No-load current", "Leerlaufstrom", "number",
          "current drawn without a load",
          ("no-load", "no load", "leerlaufstrom"), unit="mA", limits=(0.1, 100)),
    Field("voltage_drop", "electrical", "Voltage drop", "Spannungsfall", "number",
          "maximum voltage drop at the output",
          ("voltage drop", "spannungsfall", "spannungsabfall"), unit="V", limits=(0.1, 15)),
    Field("thread", "mechanical", "Thread size", "Gewinde", "text",
          "thread or diameter of the sensor housing such as M12x1, not of the connector",
          ("thread", "size", "design", "baugröße", "dimension", "gewinde", "diameter"),
          pattern=r"M\s?\d+(?:\s?[x×]\s?\d+(?:[.,]\d+)?)?\b|Ø\s?\d+(?:[.,]\d+)?"),
    Field("housing_length", "mechanical", "Housing length", "Gehäuselänge", "number",
          "total length of the sensor housing, not the thread length",
          ("housing length", "overall length", "dimension", "housing size", "gehäuselänge", "baulänge"), avoid=("thread", "drawing", "dimensions in"),
          unit="mm", limits=(8, 300)),
    Field("housing_material", "mechanical", "Housing material", "Gehäusematerial", "text",
          "material of the housing, not of the sensing face",
          ("housing material", "material housing", "gehäusematerial", "werkstoff gehäuse")),
    Field("connection", "mechanical", "Connection", "Anschluss", "text",
          "electrical connection: connector or cable",
          ("connection", "anschluss")),
    Field("ambient_temperature", "mechanical", "Ambient temperature", "Umgebungstemperatur", "range",
          "operating temperature range in degrees Celsius",
          ("ambient", "operating temperature", "umgebungstemperatur"), avoid=("storage", "lager"), unit="°C", limits=(-60, 250)),
    Field("protection", "mechanical", "Protection rating", "Schutzart", "text",
          "IP rating such as IP67",
          ("protection", "enclosure rating", "ip rating", "schutzart"),
          pattern=r"IP\s?\d[\dX]K?"),
]
BY_ID = {f.id: f for f in FIELDS}

# Checked top to bottom, so "non-flush" wins over "flush" and "NO + NC" over "NO".
CHOICES = {
    "mounting": [
        ("quasi-flush", r"quasi[- ]?(flush|bündig)"),
        ("non-flush", r"non[- ]?flush|not flush|unshielded|nicht bündig|non[- ]?embeddable"),
        ("flush", r"flush|shielded|bündig|embeddable"),
    ],
    "output_type": [
        ("push-pull", r"push[- ]?pull|gegentakt"),
        ("PNP/NPN", r"pnp\W{1,3}(and |und )?npn|npn\W{1,3}(and |und )?pnp"),
        ("PNP", r"pnp"),
        ("NPN", r"npn"),
    ],
    "switching_function": [
        ("NO+NC", r"complementary|changeover|antivalent|wechsler|\bn\.?o\.?\b\W{1,3}(and |und )?\bn\.?c\b"),
        ("NC", r"normally closed|öffner|\bn\.?c\b"),
        ("NO", r"normally open|schlie(ß|ss)er|\bn\.?o\b"),
    ],
}
