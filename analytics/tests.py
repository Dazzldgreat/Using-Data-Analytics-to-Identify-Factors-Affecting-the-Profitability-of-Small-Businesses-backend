import json

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase

from analytics.models import Business, Organization
from analytics.services import assess_business, build_analytics, parse_csv, parse_number, sample_rows


def post_json(client, url, data, method="post"):
    return getattr(client, method)(url, json.dumps(data), content_type="application/json")


class ServiceTests(TestCase):
    def test_summary_and_factor_correlations_are_computed(self):
        rows = [
            {"name": "A", "industry": "Retail", "revenue": 100, "expenses": 80, "marketing_spend": 1, "employees": 1, "business_age": 1},
            {"name": "B", "industry": "Retail", "revenue": 200, "expenses": 140, "marketing_spend": 2, "employees": 2, "business_age": 2},
        ]
        result = build_analytics(rows)
        self.assertEqual(result["currency"], "NGN")
        self.assertEqual(result["summary"]["total_profit"], 80)
        self.assertEqual(result["factors"][0]["correlation"], 1.0)

    def test_empty_dataset_is_handled(self):
        result = build_analytics([])
        self.assertEqual(result["summary"]["businesses"], 0)
        self.assertEqual(result["insights"], [])

    def test_naira_values_are_parsed(self):
        self.assertEqual(parse_number("₦1,250,000"), 1250000)
        self.assertEqual(parse_number("N450000"), 450000)
        self.assertEqual(parse_number("NGN 3,000.50"), 3000.5)

    def test_csv_requires_revenue_and_expenses(self):
        with self.assertRaisesMessage(ValueError, "Required columns are missing"):
            parse_csv("industry,marketing_spend\nRetail,5\n")

    def test_csv_accepts_header_aliases(self):
        rows = parse_csv("Business Name,Sector,Turnover,Costs,Staff\nMama Put,Food,₦900000,₦600000,3\n")
        self.assertEqual(rows[0]["name"], "Mama Put")
        self.assertEqual(rows[0]["industry"], "Food")
        self.assertEqual(rows[0]["revenue"], 900000)
        self.assertEqual(rows[0]["employees"], 3)

    def test_assessment_of_loss_making_business(self):
        result = assess_business(
            {"industry": "Retail", "revenue": 10_000_000, "expenses": 12_000_000, "marketing_spend": 0, "employees": 8, "business_age": 1},
            sample_rows(), "benchmark",
        )
        self.assertEqual(result["status"], "Loss-making")
        self.assertEqual(result["compare_label"], "Retail average")
        self.assertEqual(result["recommendations"][0]["title"], "Get back to break-even")

    def test_assessment_of_strong_business(self):
        result = assess_business(
            {"industry": "Technology", "revenue": 40_000_000, "expenses": 20_000_000, "employees": 5, "business_age": 8},
            sample_rows(), "benchmark",
        )
        self.assertEqual(result["status"], "Top performer")
        self.assertGreater(result["percentile"], 75)


class ApiTests(TestCase):
    def test_workspace_is_created_without_signup(self):
        response = self.client.get("/api/workspace/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["businesses"], 0)
        self.assertIn("csrftoken", response.cookies)
        same = self.client.get("/api/workspace/")
        self.assertEqual(same.json()["id"], response.json()["id"])
        self.assertEqual(Organization.objects.count(), 1)

    def test_each_browser_gets_its_own_workspace(self):
        self.client.post("/api/sample/")
        other = Client()
        self.assertEqual(other.get("/api/analytics/").json()["summary"]["businesses"], 0)
        foreign_id = Business.objects.first().id
        self.assertEqual(other.delete(f"/api/businesses/{foreign_id}/").status_code, 404)

    def test_assess_with_csrf_enforced(self):
        client = Client(enforce_csrf_checks=True)
        client.get("/api/workspace/")
        token = client.cookies["csrftoken"].value
        response = client.post("/api/assess/", json.dumps({
            "name": "Iya Basira Foods", "industry": "Food & beverage", "revenue": "₦15,000,000",
            "expenses": "₦12,000,000", "marketing_spend": "200000", "employees": 6, "business_age": 3,
        }), content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result["business"]["profit"], 3_000_000)
        self.assertEqual(result["business"]["profit_margin"], 20.0)
        self.assertIn("Nigerian SME benchmark", result["source"])
        self.assertTrue(result["recommendations"])
        self.assertEqual(Business.objects.count(), 0)

    def test_assess_can_save_business(self):
        response = post_json(self.client, "/api/assess/", {"revenue": "5000000", "expenses": "4000000", "save": True})
        self.assertIn("saved_id", response.json())
        self.assertEqual(self.client.get("/api/analytics/").json()["summary"]["businesses"], 1)

    def test_assess_rejects_invalid_input(self):
        self.assertEqual(post_json(self.client, "/api/assess/", {"revenue": "", "expenses": "5"}).status_code, 400)
        self.assertEqual(post_json(self.client, "/api/assess/", {"revenue": "0", "expenses": "5"}).status_code, 400)

    def test_workspace_details_can_be_updated(self):
        response = post_json(self.client, "/api/workspace/", {"name": "Ada Ventures", "location": "Lagos"}, "patch")
        self.assertEqual(response.json()["name"], "Ada Ventures")

    def test_upload_replace_and_append(self):
        csv_file = SimpleUploadedFile("b.csv", b"name,revenue,expenses,industry\nShop,100,70,Retail\n")
        response = self.client.post("/api/upload/", {"file": csv_file})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["summary"]["total_profit"], 30)
        csv_file = SimpleUploadedFile("c.csv", b"revenue,expenses\n200,100\n")
        response = self.client.post("/api/upload/", {"file": csv_file, "mode": "append"})
        self.assertEqual(response.json()["summary"]["businesses"], 2)

    def test_invalid_upload_keeps_existing_data(self):
        self.client.post("/api/sample/")
        csv_file = SimpleUploadedFile("b.csv", b"revenue,expenses\nnot-a-number,5\n")
        self.assertEqual(self.client.post("/api/upload/", {"file": csv_file}).status_code, 400)
        self.assertEqual(Business.objects.count(), 96)

    def test_business_crud(self):
        payload = {"name": "Iya Basira Foods", "industry": "Food & beverage", "revenue": "₦5,000,000",
                   "expenses": "3500000", "employees": 4}
        created = post_json(self.client, "/api/businesses/", payload)
        business = created.json()["businesses"][0]
        self.assertEqual(business["profit"], 1500000)
        payload["expenses"] = "4000000"
        updated = post_json(self.client, f"/api/businesses/{business['id']}/", payload, "put")
        self.assertEqual(updated.json()["businesses"][0]["profit"], 1000000)
        deleted = self.client.delete(f"/api/businesses/{business['id']}/")
        self.assertEqual(deleted.json()["summary"]["businesses"], 0)

    def test_clear_data(self):
        self.client.post("/api/sample/")
        self.assertEqual(self.client.post("/api/businesses/clear/").json()["summary"]["businesses"], 0)
