"""Only structural field metadata crosses the signed-in tab boundary."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, UUID4, model_validator


class BrowserField(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=400)

    tag: Literal["input", "textarea", "select"]
    type: Literal["text", "email", "tel", "url", "file", "number", "date",
                  "checkbox", "radio"] | None = None
    id: str = ""
    name: str = ""
    label: str = ""
    placeholder: str = ""
    required: bool = False


class BrowserCapture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    capture_id: UUID4
    origin: HttpUrl
    fields: list[BrowserField] = Field(min_length=1, max_length=120)

    @model_validator(mode="after")
    def check_origin(self):
        u = self.origin
        if (u.scheme != "https" or u.path != "/" or u.username or u.password
                or u.query is not None or u.fragment is not None or u.port != 443):
            raise ValueError("Use an HTTPS origin without credentials or a path.")
        return self
