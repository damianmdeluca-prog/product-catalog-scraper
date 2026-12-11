import scrapy
from scrapy.linkextractors import LinkExtractor
from scrapy.loader import ItemLoader
from scrapingsandbox.items import ScrapingsandboxItem
from scrapy_playwright.page import PageMethod
from scrapy.http import HtmlResponse
from config_loader import load_config


class ProductsSpider(scrapy.Spider):
    name = "products"
    allowed_domains = ["scrapingsandbox.com"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        config = load_config()
        self.target_category = config["scraper"]["category"].strip().lower()

    async def start(self):
        print("Starting extraction...")
        yield scrapy.Request(
            "https://scrapingsandbox.com",
            meta=dict(
                playwright=True,
                playwright_include_page=True,
                playwright_page_methods=[
                    PageMethod("wait_for_selector", "div.mt-6.grid-cols-2.gap-3"),
                ],
            ),
            callback=self.parse_listing,
        )

    async def parse_listing(self, response):
        page = response.meta["playwright_page"]
        try:
            while True:
                hrefs = response.xpath(
                    "//div[contains(@class,'mt-6') and contains(@class,'grid-cols-2') and contains(@class,'gap-3')]//a/@href"
                ).getall()
                for href in hrefs:
                    yield response.follow(href, callback=self.parse_products)

                next_btn = page.locator("button:has(svg.lucide-chevron-right)")
                if await next_btn.count() == 0:
                    break
                if await next_btn.first.is_disabled():
                    break

                prev_first = await page.locator("div.mt-6.grid-cols-2.gap-3 > *").first.inner_text()
                await next_btn.first.click()
                try:
                    await page.wait_for_function(
                        """prev => {
                            const el = document.querySelector('div.mt-6.grid-cols-2.gap-3 > *');
                            return el && el.textContent !== prev;
                        }""",
                        arg=prev_first,
                        timeout=10000,
                    )
                except Exception:
                    break

                new_html = await page.content()
                response = response.replace(body=new_html.encode("utf-8"))
        finally:
            await page.close()

    def parse_products(self, response):
        item = ItemLoader(item=ScrapingsandboxItem(), response=response)
        item.add_xpath("sku", ".//div[contains(@class,'rounded-lg') and contains(@class,'border-border')]/span[contains(@class, 'text-sm')and contains(@class,'text-foreground')]//text()")
        item.add_xpath("name", ".//h1[contains(@class, 'text-2xl')]//text()")
        item.add_xpath("seller", ".//div[contains(@class, 'gap-2')]/span[contains(@class, 'text-xs')]//text()")
        item.add_xpath("category", ".//span[contains(@class, 'inline-flex')]//text()")
        item.add_xpath("price", ".//span[contains(@class, 'text-3xl')]//text()")
        item.add_xpath("original_price", ".//div[contains(@class,'items-baseline') and contains(@class,'gap-3')]/span[contains(@class, 'text-lg') and contains(@class,'text-muted-foreground')]//text()")
        item.add_xpath("rating", ".//div[contains(@class,'items-center') and contains(@class,'gap-1')]/span[contains(@class, 'text-sm')]//text()")
        item.add_xpath("availability", ".//div[contains(@class, 'items-center') and contains(@class,'mt-3')]/span[contains(@class, 'text-xs') and contains(@class,'font-mono')]//text()")
        item.add_value("product_url", response.url)
        
        product = item.load_item()
        
        if self.target_category:
            extracted_category = str(product.get("category", "")).strip().lower()
            if extracted_category != self.target_category:
                return
                
        yield product

    def closed(self, reason):
        print("Extraction finished.")