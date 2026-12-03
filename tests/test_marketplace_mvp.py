import hashlib
import hmac
import json
import os
import re
import uuid
import time
from pathlib import Path
import unittest
from types import SimpleNamespace

TEST_DATABASE = Path(f"janora-feature-tests-{uuid.uuid4().hex}.db")
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DATABASE.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["ADMIN_EMAILS"] = "moderator@example.eu"
os.environ["STRIPE_SECRET_KEY"] = "sk_test_local"
os.environ["STRIPE_WEBHOOK_SECRET"] = "whsec_local_test"
os.environ["STRIPE_PRICE_PRO"] = "price_pro_test"
os.environ["STRIPE_PRICE_AGENCY"] = "price_agency_test"

import stripe
from fastapi.testclient import TestClient

import app.main as main
from app.database import engine


SENT_EMAILS = []


def capture_account_email(recipient, subject, text_body, html_body):
    SENT_EMAILS.append({"recipient": recipient, "subject": subject, "text": text_body})


main.send_account_email = capture_account_email


def register_verified(client, email, role="agent"):
    response = client.post(
        "/api/accounts/register",
        json={
            "full_name": "Test User",
            "email": email,
            "password": "CorrectHorseBattery!23",
            "role": role,
            "terms_accepted": True,
        },
    )
    if response.status_code != 202:
        raise AssertionError(f"Registration failed: {response.text}")
    token = re.search(r"verify=([A-Za-z0-9_-]+)", SENT_EMAILS[-1]["text"]).group(1)
    response = client.post("/api/accounts/verify-email", json={"token": token})
    if response.status_code != 200:
        raise AssertionError(f"Verification failed: {response.text}")
    if client.post("/api/accounts/verify-email", json={"token": token}).status_code != 400:
        raise AssertionError("A verification token was reusable")
    return response.json()["account"]


def listing_payload(title):
    return {
        "title": title,
        "city": "Lisbon",
        "country": "Portugal",
        "neighborhood": "Alfama",
        "property_type": "Apartment",
        "status": "rent",
        "price": "1400",
        "currency": "EUR",
        "bedrooms": 2,
        "bathrooms": 1,
        "area_sqm": "78",
        "image_url": f"/media/{'a' * 32}.png",
        "description": "A bright and carefully maintained home close to the city centre.",
    }


def sign_stripe_payload(payload, secret):
    timestamp = int(time.time())
    signed_payload = f"{timestamp}.{payload.decode('utf-8')}".encode()
    signature = hmac.new(secret.encode(), signed_payload, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={signature}"


class MarketplaceMvpTests(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        engine.dispose()
        if TEST_DATABASE.exists():
            TEST_DATABASE.unlink()

    def test_account_billing_and_moderation_lifecycle(self):
        SENT_EMAILS.clear()
        with TestClient(main.app) as owner:
            plans = owner.get("/api/billing/plans").json()
            self.assertEqual(
                [(plan["key"], plan["price_eur_monthly"], plan["active_listing_limit"]) for plan in plans],
                [("free", 0, 3), ("pro", 29, 25), ("agency", 79, None)],
            )

            registration = owner.post(
                "/api/accounts/register",
                json={
                    "full_name": "Test User",
                    "email": "owner@example.eu",
                    "password": "CorrectHorseBattery!23",
                    "role": "agent",
                    "terms_accepted": True,
                },
            )
            self.assertEqual(registration.status_code, 202)
            self.assertEqual(owner.get("/api/accounts/me").status_code, 401)
            self.assertEqual(
                owner.post(
                    "/api/accounts/login",
                    json={
                        "email": "owner@example.eu",
                        "password": "CorrectHorseBattery!23",
                    },
                ).status_code,
                403,
            )
            verify_token = re.search(
                r"verify=([A-Za-z0-9_-]+)", SENT_EMAILS[-1]["text"]
            ).group(1)
            verified_owner = owner.post(
                "/api/accounts/verify-email", json={"token": verify_token}
            )
            self.assertEqual(verified_owner.status_code, 200)
            owner_id = verified_owner.json()["account"]["id"]

            listings = []
            for number in range(3):
                response = owner.post(
                    "/api/my/properties",
                    json=listing_payload(f"Lisbon rental home {number}"),
                )
                self.assertEqual(response.status_code, 201, response.text)
                self.assertEqual(response.json()["publication_status"], "pending_review")
                listings.append(response.json())
            self.assertEqual(
                owner.post(
                    "/api/my/properties",
                    json=listing_payload("Fourth Lisbon rental home"),
                ).status_code,
                403,
            )
            self.assertEqual(owner.get("/api/properties").json(), [])
            self.assertEqual(owner.get("/api/admin/properties").status_code, 403)

            with TestClient(main.app) as moderator:
                admin = register_verified(moderator, "moderator@example.eu")
                self.assertTrue(admin["is_admin"])
                queue = moderator.get("/api/admin/properties")
                self.assertEqual(len(queue.json()), 3)
                approved = moderator.post(
                    f"/api/admin/properties/{listings[0]['id']}/moderate",
                    json={"action": "approve", "note": "Reviewed"},
                )
                self.assertEqual(approved.json()["publication_status"], "published")
                self.assertEqual(len(owner.get("/api/properties").json()), 1)
                rejected = moderator.post(
                    f"/api/admin/properties/{listings[1]['id']}/moderate",
                    json={"action": "reject", "note": "Please correct the description."},
                )
                self.assertEqual(rejected.json()["publication_status"], "rejected")
                owner_listing = next(
                    item
                    for item in owner.get("/api/my/properties").json()
                    if item["id"] == listings[1]["id"]
                )
                self.assertEqual(
                    owner_listing["moderation_note"], "Please correct the description."
                )

                with TestClient(main.app) as reporter:
                    register_verified(
                        reporter, "viewer@example.eu", role="landlord"
                    )
                    report_body = {
                        "reason": "misleading",
                        "details": "The stated monthly price appears inconsistent with the listing.",
                    }
                    report_url = f"/api/properties/{listings[0]['id']}/reports"
                    self.assertEqual(
                        reporter.post(report_url, json=report_body).status_code, 201
                    )
                    self.assertEqual(
                        reporter.post(report_url, json=report_body).status_code, 409
                    )
                    reports = moderator.get("/api/admin/reports").json()
                    self.assertEqual(reports[0]["reporter_email"], "viewer@example.eu")
                    self.assertEqual(
                        moderator.post(
                            f"/api/admin/reports/{reports[0]['id']}/review",
                            json={"status": "resolved"},
                        ).status_code,
                        200,
                    )
                    self.assertEqual(
                        moderator.post(
                            f"/api/admin/properties/{listings[0]['id']}/moderate",
                            json={"action": "suspend", "note": "Needs review"},
                        ).json()["publication_status"],
                        "suspended",
                    )
                    self.assertEqual(owner.get("/api/properties").json(), [])

            original_checkout = stripe.checkout.Session.create
            checkout_calls = []
            stripe.checkout.Session.create = lambda **options: (
                checkout_calls.append(options)
                or SimpleNamespace(url="https://checkout.stripe.test/session")
            )
            try:
                checkout = owner.post("/api/billing/checkout", json={"plan": "pro"})
            finally:
                stripe.checkout.Session.create = original_checkout
            self.assertEqual(checkout.status_code, 200, checkout.text)
            self.assertEqual(checkout_calls[0]["mode"], "subscription")
            self.assertEqual(
                checkout_calls[0]["line_items"][0]["price"], "price_pro_test"
            )

            event_body = json.dumps(
                {
                    "id": "evt_test_subscription",
                    "type": "customer.subscription.updated",
                    "data": {
                        "object": {
                            "id": "sub_test",
                            "customer": "cus_test",
                            "status": "active",
                            "metadata": {"account_id": str(owner_id), "plan": "pro"},
                            "items": {
                                "data": [{"price": {"id": "price_pro_test"}}]
                            },
                        }
                    },
                }
            ).encode()
            signature = sign_stripe_payload(event_body, "whsec_local_test")
            headers = {
                "Content-Type": "application/json",
                "Stripe-Signature": signature,
            }
            webhook = owner.post(
                "/api/billing/webhook", content=event_body, headers=headers
            )
            self.assertEqual(webhook.status_code, 200, webhook.text)
            self.assertEqual(owner.get("/api/accounts/me").json()["plan_key"], "pro")
            self.assertEqual(
                owner.post(
                    "/api/billing/webhook", content=event_body, headers=headers
                ).status_code,
                200,
            )
            self.assertEqual(
                owner.post(
                    "/api/billing/webhook",
                    content=event_body,
                    headers={**headers, "Stripe-Signature": "invalid"},
                ).status_code,
                400,
            )
            self.assertEqual(
                owner.post(
                    "/api/my/properties",
                    json=listing_payload("Fourth Lisbon rental home"),
                ).status_code,
                201,
            )
            failed_invoice = json.dumps(
                {
                    "id": "evt_test_invoice_failed",
                    "type": "invoice.payment_failed",
                    "data": {"object": {"customer": "cus_test"}},
                }
            ).encode()
            failed_invoice_signature = sign_stripe_payload(
                failed_invoice, "whsec_local_test"
            )
            self.assertEqual(
                owner.post(
                    "/api/billing/webhook",
                    content=failed_invoice,
                    headers={
                        "Content-Type": "application/json",
                        "Stripe-Signature": failed_invoice_signature,
                    },
                ).status_code,
                200,
            )
            self.assertEqual(owner.get("/api/accounts/me").json()["plan_key"], "free")
            self.assertEqual(
                owner.post(
                    "/api/my/properties",
                    json=listing_payload("Fifth Lisbon rental home"),
                ).status_code,
                403,
            )

            with TestClient(main.app) as stale_session:
                self.assertEqual(
                    stale_session.post(
                        "/api/accounts/login",
                        json={
                            "email": "owner@example.eu",
                            "password": "CorrectHorseBattery!23",
                        },
                    ).status_code,
                    200,
                )
                self.assertEqual(
                    owner.post(
                        "/api/accounts/password-reset",
                        json={"email": "owner@example.eu"},
                    ).status_code,
                    202,
                )
                reset_token = re.search(
                    r"reset=([A-Za-z0-9_-]+)", SENT_EMAILS[-1]["text"]
                ).group(1)
                reset_payload = {
                    "token": reset_token,
                    "password": "AnotherStrongPassword!45",
                }
                self.assertEqual(
                    owner.post(
                        "/api/accounts/password-reset/complete",
                        json=reset_payload,
                    ).status_code,
                    200,
                )
                self.assertEqual(
                    owner.post(
                        "/api/accounts/password-reset/complete",
                        json=reset_payload,
                    ).status_code,
                    400,
                )
                self.assertEqual(stale_session.get("/api/accounts/me").status_code, 401)
                self.assertEqual(
                    stale_session.post(
                        "/api/accounts/login",
                        json={
                            "email": "owner@example.eu",
                            "password": "AnotherStrongPassword!45",
                        },
                    ).status_code,
                    200,
                )

    def test_public_property_search_filters(self):
        properties = [
            main.Property(
                slug="search-lisbon-flat",
                title="Sunny Lisbon apartment",
                city="Lisbon",
                country="Portugal",
                neighborhood="Alfama",
                property_type="Apartment",
                status="sale",
                publication_status="published",
                price="250000",
                currency="EUR",
                bedrooms=2,
                bathrooms=1,
                area_sqm="80",
                image_url="/media/" + "a" * 32 + ".png",
                description="A bright apartment with original stone details.",
                featured=False,
            ),
            main.Property(
                slug="search-berlin-house",
                title="Family home",
                city="Berlin",
                country="Germany",
                neighborhood="Mitte",
                property_type="House",
                status="sale",
                publication_status="published",
                price="450000",
                currency="DKK",
                bedrooms=4,
                bathrooms=2,
                area_sqm="140",
                image_url="/media/" + "b" * 32 + ".png",
                description="A spacious detached home.",
                featured=False,
            ),
        ]
        with main.SessionLocal() as db:
            db.add_all(properties)
            db.commit()

        with TestClient(main.app) as client:
            response = client.get(
                "/api/properties",
                params={
                    "city": "lisbon",
                    "currency": "EUR",
                    "min_price": "200000",
                    "max_price": "300000",
                    "min_bedrooms": "2",
                    "keyword": "stone",
                },
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual([item["slug"] for item in response.json()], ["search-lisbon-flat"])
            self.assertEqual(
                [item["slug"] for item in client.get(
                    "/api/properties",
                    params={"property_ref": "search-berlin-house", "currency": "DKK"},
                ).json()],
                ["search-berlin-house"],
            )
            self.assertEqual(
                client.get(
                    "/api/properties",
                    params={"property_ref": "search-berlin-house", "currency": "EUR"},
                ).json(),
                [],
            )
            self.assertEqual(
                client.get(
                    "/api/properties",
                    params={
                        "currency": "EUR",
                        "min_price": "500000",
                        "max_price": "100000",
                    },
                ).status_code,
                422,
            )
            self.assertEqual(
                client.get(
                    "/api/properties", params={"max_price": "100000"}
                ).status_code,
                422,
            )


if __name__ == "__main__":
    unittest.main()
