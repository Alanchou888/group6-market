"""Register all 19 models for migrations and application startup."""

from app.db.base import Base
from app.modules.accounts.models import AppUser, AuthSession, UserRole
from app.modules.markets.models import EventSession, MarketEvent
from app.modules.operations.models import Equipment, EventEquipment, EventSponsor, Sponsor, StaffAssignment
from app.modules.orders.models import CustomerOrder, Inventory, OrderItem
from app.modules.vendor_booth.models import Booth, BoothApplication, BoothAssignment, Product, ProductCategory, VendorProfile
from app.modules.venues.models import Venue

__all__ = [
    "Base", "AppUser", "AuthSession", "UserRole", "Venue", "MarketEvent", "EventSession",
    "VendorProfile", "Booth", "BoothApplication", "BoothAssignment", "ProductCategory", "Product",
    "Inventory", "CustomerOrder", "OrderItem", "Sponsor", "EventSponsor", "StaffAssignment",
    "Equipment", "EventEquipment",
]
