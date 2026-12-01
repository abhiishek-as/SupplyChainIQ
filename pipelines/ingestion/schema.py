"""DataCo source schema: columns, mappings and PII exclusions (Phase 3).

Column names match the verified DataCo CSV header exactly. Any whitespace is
normalised when the file is read.
"""

from __future__ import annotations

SOURCE_SYSTEM = "dataco"
SOURCE_FILE_DEFAULT = "data/raw/DataCoSupplyChainDataset.csv"
SOURCE_ENCODING = "latin-1"

# Columns that MUST be present for ingestion to proceed.
REQUIRED_COLUMNS = (
    "Order Id",
    "Order Item Id",
    "order date (DateOrders)",
)

# Every source column the pipeline reads/uses. Columns not listed here (e.g.
# PII) are never loaded into the database.
MAPPED_COLUMNS = {
    # customer
    "Customer Id",
    "Customer Segment",
    "Customer City",
    "Customer State",
    "Customer Country",
    # product
    "Product Card Id",
    "Product Name",
    "Category Id",
    "Category Name",
    "Product Price",
    "Product Image",
    # order
    "Order Id",
    "Order Customer Id",
    "order date (DateOrders)",
    "Order Status",
    "Type",
    "Shipping Mode",
    "Market",
    "Order Region",
    "Order Country",
    "Order State",
    "Order City",
    # order item
    "Order Item Id",
    "Order Item Quantity",
    "Order Item Product Price",
    "Order Item Discount",
    "Order Item Discount Rate",
    "Order Item Profit Ratio",
    "Order Item Total",
    "Sales",
    "Order Item Cardprod Id",
    # shipment
    "Days for shipment (scheduled)",
    "Days for shipping (real)",
    "shipping date (DateOrders)",
    "Delivery Status",
}

# PII-like columns that must never be ingested, exposed via the API or stored.
PII_COLUMNS = {
    "Customer Email",
    "Customer Password",
    "Customer Fname",
    "Customer Lname",
    "Customer Street",
    "Customer Zipcode",
    "Order Zipcode",
}

# Delivery Status -> derived current shipment status for historical records.
# Historical DataCo rows describe completed fulfilment outcomes, so non-canceled
# outcomes are treated as delivered; lateness is preserved via delivery_status.
DELIVERY_STATUS_TO_CURRENT = {
    "Late delivery": "delivered",
    "Shipping on time": "delivered",
    "Advance shipping": "delivered",
    "Shipping canceled": "canceled",
}
