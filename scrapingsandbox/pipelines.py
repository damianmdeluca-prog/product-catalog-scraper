import sqlite3
from scrapy.exceptions import DropItem
# Reads the settings from config.yaml
from config_loader import load_config

class ValidationPipeline:
    def process_item(self, item, spider):
        required_fields = ["sku", "name", "seller", "category", "price", "rating", "availability", "product_url"]
        for field in required_fields:
            value = str(item.get(field, "")).strip()
            if not value or value.lower() == "none":
                raise DropItem(f"Incomplete item, missing {field}: {item.get('sku', 'no SKU')}")
        return item

class DuplicatesPipeline:
    def __init__(self):
        self.seen = set()

    def process_item(self, item, spider):
        sku = item["sku"]
        if sku in self.seen:
            raise DropItem(f"Duplicate: {sku}")
        self.seen.add(sku)
        return item


class ProductsPipeline:
    def __init__(self):
        config = load_config()
        self.con = sqlite3.connect(config["output"]["db_path"])
        self.cursor = self.con.cursor()

    def open_spider(self, spider):
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS products(
            availability TEXT,
            category TEXT,
            name TEXT,
            original_price REAL,
            price REAL,
            product_url TEXT,
            rating REAL,
            seller TEXT,
            sku TEXT PRIMARY KEY
            )
        """)
        self.con.commit()

    def process_item(self, item, spider):
        self.cursor.execute(
            "INSERT OR REPLACE INTO products VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                item["availability"],
                item["category"],
                item["name"],
                item.get("original_price"),
                item["price"],
                item["product_url"],
                item["rating"],
                item["seller"],
                item["sku"],
            ),
        )
        self.con.commit()
        return item

    def close_spider(self, spider):
        self.con.close()