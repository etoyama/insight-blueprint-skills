"""Values shared by the models: the timezone, the theme id pattern and the number types."""

import re
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import Field, StrictInt

JST = ZoneInfo("Asia/Tokyo")

# Used with fullmatch. A theme id prefixes design ids and names the tree file.
THEME_ID_PATTERN = re.compile(r"[A-Z][A-Z0-9]*")

# A number a rule or a material holds: a real one (no bool, NaN or inf).
FiniteNumber = Annotated[float, Field(strict=True, allow_inf_nan=False)]
# A count of rows: a whole number, 0 or more (no bool, no float).
Count = Annotated[StrictInt, Field(ge=0)]


def now_jst() -> datetime:
    """Return current datetime in JST timezone."""
    return datetime.now(tz=JST)
