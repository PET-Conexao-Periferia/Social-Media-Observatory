import unittest
from unittest.mock import patch

from selenium.common.exceptions import NoSuchElementException, TimeoutException

from Backend.Services.Scraper.metrics_scraper import (
    converter_metrica,
    obter_metricas_post,
)


class FakeElement:
    def __init__(self, text="", attributes=None):
        self.text = text
        self.attributes = attributes or {}

    def get_attribute(self, name):
        return self.attributes.get(name)


class FakeDriver:
    def __init__(self, meta_description="", labels=None, xpath_texts=None):
        self.meta_description = meta_description
        self.labels = labels or []
        self.xpath_texts = xpath_texts or {}

    def find_elements(self, by, selector):
        if selector == "meta[property='og:description']":
            if self.meta_description:
                return [
                    FakeElement(
                        attributes={"content": self.meta_description}
                    )
                ]
            return []
        if selector == "main [aria-label], main button, main span":
            return self.labels
        return []

    def find_element(self, by, selector):
        if selector in self.xpath_texts:
            return FakeElement(text=self.xpath_texts[selector])
        raise NoSuchElementException(selector)


class MetricScraperTests(unittest.TestCase):
    @staticmethod
    def _obter_sem_layout_com_likes(driver):
        with patch(
            "Backend.Services.Scraper.metrics_scraper.WebDriverWait"
        ) as wait:
            wait.return_value.until.side_effect = TimeoutException
            return obter_metricas_post(driver)

    def test_converter_handles_grouping_and_abbreviations(self):
        self.assertEqual(converter_metrica("1,234"), 1234)
        self.assertEqual(converter_metrica("1.234"), 1234)
        self.assertEqual(converter_metrica("1,2 mil"), 1200)
        self.assertEqual(converter_metrica("2.5K"), 2500)

    def test_extracts_counts_from_post_metadata(self):
        driver = FakeDriver("1,234 likes, 18 comments - account: caption")

        self.assertEqual(self._obter_sem_layout_com_likes(driver), (1234, 18, 0))

    def test_extracts_portuguese_accessible_labels(self):
        driver = FakeDriver(
            labels=[
                FakeElement(attributes={"aria-label": "1,2 mil curtidas"}),
                FakeElement(text="Ver todos os 34 comentários"),
            ]
        )

        self.assertEqual(self._obter_sem_layout_com_likes(driver), (1200, 34, 0))

    def test_extracts_reposts_from_layout_with_visible_likes(self):
        base_xpath = (
            "//main/div/div[1]/div/div[2]/div/div[3]"
            "/section[1]/div[1]"
        )
        driver = FakeDriver(
            xpath_texts={
                f"{base_xpath}/span[4]": "18",
                f"{base_xpath}/span[5]": "30",
            }
        )

        with patch(
            "Backend.Services.Scraper.metrics_scraper.WebDriverWait"
        ) as wait:
            wait.return_value.until.return_value = FakeElement(text="1,234")
            self.assertEqual(obter_metricas_post(driver), (1234, 18, 30))

    def test_extracts_reposts_from_layout_without_visible_likes(self):
        base_xpath = (
            "//main/div/div[1]/div/div[2]/div/div[3]"
            "/section[1]/div[1]"
        )
        driver = FakeDriver(
            xpath_texts={
                f"{base_xpath}/span[3]": "18",
                f"{base_xpath}/span[4]": "30",
            }
        )

        self.assertEqual(self._obter_sem_layout_com_likes(driver), (0, 18, 30))


if __name__ == "__main__":
    unittest.main()
