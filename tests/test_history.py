from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quince_loss_leaders.history import (
    display_name,
    export_history,
    export_static_data,
    history_file_path,
    merge_product_detail,
    product_detail,
)
from quince_loss_leaders.parser import parse_html
from quince_loss_leaders.storage import Repository


FIXTURES = Path(__file__).parents[1] / "fixtures"


class HistoryExportTests(unittest.TestCase):
    def test_display_name_removes_color_and_audience_suffix(self) -> None:
        self.assertEqual(
            display_name("Organic Cotton Dress - Kid Girl in Peach Floral"),
            "Organic Cotton Dress",
        )
        self.assertEqual(
            display_name("Organic Cotton Leggings - Baby Girl's in Lilac"),
            "Organic Cotton Leggings",
        )

    def test_export_writes_product_manifest_and_history(self) -> None:
        html = (FIXTURES / "loss-example.html").read_text(encoding="utf-8")
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            database = root / "rankings.sqlite3"
            output = root / "public-data"
            with Repository(database) as repository:
                first = parse_html(
                    html,
                    "loss-example.html",
                    captured_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                )
                second = parse_html(
                    html,
                    "loss-example.html",
                    captured_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
                )
                second.selling_price = second.selling_price + Decimal("10.00")
                second.calculate_metrics()
                repository.save_observation(first)
                repository.save_observation(second)

            summary = export_static_data(database, output)
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            entry = manifest["products"][0]
            detail = json.loads((output / entry["historyPath"]).read_text(encoding="utf-8"))
            rankings = json.loads((output / "rankings.json").read_text(encoding="utf-8"))

            self.assertEqual(summary.product_count, 1)
            self.assertEqual(summary.observation_count, 2)
            self.assertEqual(summary.ranking_count, 1)
            self.assertEqual(entry["name"], "Example Recycled Tote")
            self.assertEqual(entry["observationCount"], 2)
            self.assertEqual(detail["history"][0]["sellingPrice"], "29.99")
            self.assertEqual(detail["history"][1]["sellingPrice"], "39.99")
            self.assertEqual(detail["history"][0]["unitSpread"], "-2.01")
            self.assertEqual(detail["history"][0]["costLines"][0]["label"], "Materials")
            self.assertEqual(detail["history"][0]["costLines"][0]["amount"], "10.00")
            self.assertEqual(detail["current"]["sellingPrice"], "39.99")
            self.assertEqual(rankings["schemaVersion"], 1)
            self.assertEqual(rankings["results"][0]["historyPath"], entry["historyPath"])
            self.assertEqual(rankings["latestCapturedAt"], rankings["results"][0]["capturedAt"])

    def test_export_ranks_every_product_past_the_page_limit(self) -> None:
        html = (FIXTURES / "loss-example.html").read_text(encoding="utf-8")
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            database = root / "rankings.sqlite3"
            output = root / "public-data"
            with Repository(database) as repository:
                for index in range(5):
                    observation = parse_html(html, f"item-{index}.html")
                    observation.product_key = f"sku:ITEM-{index}"
                    observation.variant_key = f"item-{index}"
                    observation.canonical_url = f"https://www.quince.com/bags/item-{index}"
                    repository.save_observation(observation)

            with patch("quince_loss_leaders.api.MAX_RANKING_LIMIT", 2):
                summary = export_static_data(database, output)
            rankings = json.loads((output / "rankings.json").read_text(encoding="utf-8"))

            keys = {result["productKey"] for result in rankings["results"]}
            self.assertEqual(keys, {f"sku:ITEM-{index}" for index in range(5)})
            self.assertEqual(len(rankings["results"]), rankings["total"])
            self.assertFalse(rankings["hasMore"])
            self.assertEqual(summary.ranking_count, 5)

    def test_export_merge_keeps_existing_history_and_deduplicates_reruns(self) -> None:
        html = (FIXTURES / "loss-example.html").read_text(encoding="utf-8")
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            output = root / "public-data"
            first_database = root / "first.sqlite3"
            second_database = root / "second.sqlite3"

            first = parse_html(
                html,
                "loss-example.html",
                captured_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )
            with Repository(first_database) as repository:
                repository.save_observation(first)
            export_history(first_database, output)

            second = parse_html(
                html,
                "loss-example.html",
                captured_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
            )
            second.selling_price = second.selling_price + Decimal("10.00")
            second.calculate_metrics()
            with Repository(second_database) as repository:
                repository.save_observation(second)

            merged = export_history(second_database, output)
            rerun = export_history(second_database, output)
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            detail = json.loads((output / manifest["products"][0]["historyPath"]).read_text(encoding="utf-8"))

            self.assertEqual(merged.observation_count, 2)
            self.assertEqual(rerun.observation_count, 2)
            self.assertEqual(len(detail["history"]), 2)

    def test_merge_keeps_same_totals_when_a_cost_component_changes(self) -> None:
        html = (FIXTURES / "loss-example.html").read_text(encoding="utf-8")
        first = parse_html(
            html,
            "loss-example.html",
            captured_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        second = parse_html(
            html,
            "loss-example.html",
            captured_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        second.cost_lines[0] = replace(second.cost_lines[0], amount=Decimal("11.00"))

        merged = merge_product_detail(product_detail([first]), product_detail([second]))

        self.assertEqual(len(merged["history"]), 2)
        self.assertEqual(
            {point["costLines"][0]["amount"] for point in merged["history"]},
            {"10.00", "11.00"},
        )

    def test_product_detail_exports_image_metadata(self) -> None:
        html = """
        <html><head>
          <link rel="canonical" href="https://www.quince.com/men/image-product">
          <meta property="og:image" content="/images/product.jpg">
        </head><body><h1>Image Product</h1></body></html>
        """
        observation = parse_html(html, "image-product.html")

        detail = product_detail([observation])

        self.assertEqual(detail["product"]["imageUrl"], "https://www.quince.com/images/product.jpg")
        self.assertEqual(detail["product"]["imageUrls"], ["https://www.quince.com/images/product.jpg"])
        self.assertEqual(detail["history"][0]["imageUrls"], ["https://www.quince.com/images/product.jpg"])

    def test_history_file_path_is_stable_for_product_variant(self) -> None:
        first = history_file_path("sku:EXAMPLE", "color:red")
        second = history_file_path("sku:EXAMPLE", "color:red")
        different = history_file_path("sku:EXAMPLE", "color:blue")

        self.assertEqual(first, second)
        self.assertNotEqual(first, different)
        self.assertTrue(first.startswith("history/"))


if __name__ == "__main__":
    unittest.main()
