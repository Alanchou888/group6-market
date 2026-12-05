from enum import StrEnum


class Role(StrEnum):
    CUSTOMER = "Customer"
    VENDOR = "Vendor"
    STAFF = "Staff"
    ORGANIZER = "Organizer"


class ActiveStatus(StrEnum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"


class MarketStatus(StrEnum):
    PLANNING = "Planning"
    APPLYING = "Applying"
    READY = "Ready"
    ONGOING = "Ongoing"
    FINISHED = "Finished"
    CANCELLED = "Cancelled"
