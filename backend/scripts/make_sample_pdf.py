"""Generate a sample company knowledge-base PDF for demos and benchmarks."""
import argparse

import pymupdf

PRODUCTS = [
    ("CloudCRM Starter", "INR 999 / USD 15 per user per month", "contact management, email tracking and a sales pipeline for up to 5 users"),
    ("CloudCRM Pro", "INR 2,499 / USD 35 per user per month", "workflow automation, AI lead scoring, forecasting and WhatsApp integration"),
    ("CloudCRM Enterprise", "custom pricing, starting at USD 25,000 per year", "dedicated success manager, SSO, audit logs, data residency in India, USA or UK"),
    ("Analytics Add-on", "USD 10 per user per month", "custom dashboards, cohort analysis and revenue attribution"),
]
POLICIES = [
    "Refund policy: monthly plans can be cancelled anytime; annual plans are refundable within 30 days of purchase.",
    "Free trial: every plan includes a 14-day free trial with no credit card required.",
    "Support hours: 24/7 chat support for Pro and Enterprise; Starter has email support within one business day.",
    "Discounts: 20% off for annual billing, 50% off for registered non-profits and education institutions.",
    "Security: data is encrypted at rest (AES-256) and in transit (TLS 1.2+); SOC 2 Type II and ISO 27001 certified.",
    "Offices: Bengaluru (India), Austin (USA) and London (UK).",
]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="sample_company.pdf")
    p.add_argument("--pages", type=int, default=12)
    a = p.parse_args()
    doc = pymupdf.open()
    for i in range(a.pages):
        page = doc.new_page()
        name, price, feats = PRODUCTS[i % len(PRODUCTS)]
        text = (
            f"Acme Cloud Solutions - Sales Handbook (page {i + 1})\n\n"
            f"Product: {name}. Price: {price}. Features: {feats}.\n\n"
            + "\n".join(POLICIES[(i + k) % len(POLICIES)] for k in range(3))
            + "\n\nFAQ: Customers in India, the USA and the UK can buy online or through a sales representative. "
            "Onboarding takes 3 to 5 business days and includes data migration from spreadsheets or other CRMs. " * 3
        )
        page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), text, fontsize=10)
    doc.save(a.out)
    print(f"wrote {a.out} ({a.pages} pages)")


if __name__ == "__main__":
    main()
