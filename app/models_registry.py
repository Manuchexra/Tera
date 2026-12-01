"""Barcha SQLAlchemy modellarni bir joyda import qilish.

Alembic va testlar uchun barcha modellarni Base.metadata ga ro'yxatdan o'tkazadi.
Yangi modul qo'shganda shu faylga import qo'shing.
"""

from app.core.events import Event, EventLink  # noqa: F401
from app.modules.devices.models import Device  # noqa: F401
from app.modules.raw_materials.models import RawMaterial  # noqa: F401
from app.modules.users.models import (  # noqa: F401
    Permission,
    Role,
    User,
    UserRole,
    UserTask,
)
from app.modules.packaging_materials.models import PackagingMaterial  # noqa: F401
from app.modules.suppliers.models import Supplier, supplier_raw_materials  # noqa: F401
from app.modules.stores.models import Store  # noqa: F401
from app.modules.agent_profiles.models import AgentProfile  # noqa: F401
from app.modules.prices.models import PriceHistory  # noqa: F401
from app.modules.products.models import Product, ProductMaterial  # noqa: F401
from app.modules.purchases.models import Purchase  # noqa: F401
from app.modules.stock.models import (  # noqa: F401
    StockBalance,
    StockCount,
    StockCountItem,
    StockMovement,
)
from app.modules.production.models import (  # noqa: F401
    BatchMaterialUsage,
    ProductionBatch,
    ProductionBatchItem,
)
from app.modules.loadings.models import Loading, LoadingItem  # noqa: F401
from app.modules.sales.models import (  # noqa: F401
    Debt,
    Payment,
    PaymentAllocation,
    Sale,
    SaleItem,
)
from app.modules.returns.models import Return, ReturnItem  # noqa: F401
from app.modules.day_closings.models import DayClosing, DayClosingItem  # noqa: F401
from app.modules.finance.models import (  # noqa: F401
    BankAccount,
    BankTransaction,
    CashHandover,
    CashLedger,
    Expense,
)
from app.modules.telegram.models import (  # noqa: F401
    TelegramLink,
    TelegramMessage,
    TelegramObjection,
)
from app.modules.approvals.models import Approval  # noqa: F401
from app.modules.sync.models import SyncConflict, SyncEvent  # noqa: F401
from app.modules.notifications.models import Notification  # noqa: F401