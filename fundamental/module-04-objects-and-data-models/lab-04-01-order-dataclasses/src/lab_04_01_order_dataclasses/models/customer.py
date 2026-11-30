"""Customer identity and contact details."""

from dataclasses import dataclass, field

from ..validators import email_address, text


@dataclass(frozen=True, slots=True)
class Customer:
    """An immutable customer identified by its ID."""

    id: str
    name: str = field(compare=False)
    email: str = field(compare=False, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", text(self.id, "Customer ID"))
        object.__setattr__(self, "name", text(self.name, "Customer name"))
        object.__setattr__(self, "email", email_address(self.email))
