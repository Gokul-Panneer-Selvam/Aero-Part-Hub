"""Database table models (SQLAlchemy). Importing the package registers every table on `Base.metadata`."""
from schemas import base_schema  # noqa: F401
from schemas import catalogue_schema  # noqa: F401
from schemas import auth_schema  # noqa: F401
from schemas import commerce_schema  # noqa: F401
from schemas import order_schema  # noqa: F401
from schemas import payment_schema  # noqa: F401
from schemas import support_schema  # noqa: F401
from schemas import inventory_schema  # noqa: F401
from schemas import notification_schema  # noqa: F401
from schemas import b2b_schema  # noqa: F401
from schemas import compliance_schema  # noqa: F401
