#!/usr/bin/env python3
"""
Export Magento 2 products (id, name, description) to CSV for AI embedding pipeline.
Reads DB credentials from environment variables or .env file.
"""

import csv
import os
import re
import sys

import mysql.connector

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv is optional


# Magento DB settings — override via environment variables or .env file
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "user": os.getenv("DB_USER", "magento2"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "magento2"),
}

OUTPUT_FILE = os.getenv("PRODUCTS_CSV", "products.csv")

QUERY = """
SELECT
    cpe.entity_id AS id,
    COALESCE(name_store.value, name_default.value, '') AS name,
    COALESCE(desc_store.value, desc_default.value, '') AS description
FROM catalog_product_entity AS cpe
-- product name (attribute_id for 'name')
LEFT JOIN eav_attribute AS ea_name
    ON ea_name.attribute_code = 'name'
    AND ea_name.entity_type_id = (
        SELECT entity_type_id FROM eav_entity_type WHERE entity_type_code = 'catalog_product'
    )
LEFT JOIN catalog_product_entity_varchar AS name_default
    ON name_default.entity_id = cpe.entity_id
    AND name_default.attribute_id = ea_name.attribute_id
    AND name_default.store_id = 0
LEFT JOIN catalog_product_entity_varchar AS name_store
    ON name_store.entity_id = cpe.entity_id
    AND name_store.attribute_id = ea_name.attribute_id
    AND name_store.store_id = 1
-- product description (attribute_id for 'description')
LEFT JOIN eav_attribute AS ea_desc
    ON ea_desc.attribute_code = 'description'
    AND ea_desc.entity_type_id = (
        SELECT entity_type_id FROM eav_entity_type WHERE entity_type_code = 'catalog_product'
    )
LEFT JOIN catalog_product_entity_text AS desc_default
    ON desc_default.entity_id = cpe.entity_id
    AND desc_default.attribute_id = ea_desc.attribute_id
    AND desc_default.store_id = 0
LEFT JOIN catalog_product_entity_text AS desc_store
    ON desc_store.entity_id = cpe.entity_id
    AND desc_store.attribute_id = ea_desc.attribute_id
    AND desc_store.store_id = 1
ORDER BY cpe.entity_id
"""


def main():
    if not DB_CONFIG["password"]:
        print("ERROR: DB_PASSWORD is not set. Copy .env.example to .env and fill in your credentials.")
        sys.exit(1)

    print("Connecting to Magento database...")
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
    except mysql.connector.Error as e:
        print(f"ERROR: Cannot connect to database: {e}")
        sys.exit(1)

    cursor = conn.cursor(dictionary=True)
    cursor.execute(QUERY)
    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    print(f"Fetched {len(rows)} products.")

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "name", "description"])
        writer.writeheader()
        for row in rows:
            # Strip HTML tags from description for cleaner embeddings
            desc = row["description"] or ""
            desc = re.sub(r"<[^>]+>", " ", desc)
            desc = re.sub(r"\s+", " ", desc).strip()
            writer.writerow({
                "id": row["id"],
                "name": row["name"] or "",
                "description": desc,
            })

    print(f"Exported {len(rows)} products to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
