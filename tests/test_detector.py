
import unittest
import tempfile
from pathlib import Path

from detector import (
    extract_emails,
    extract_urls,
    analyze_url,
    detect_warning_signs,
    calculate_risk
)

from database import (
    initialize_database,
    save_analysis,
    get_history,
    clear_history
)

from report_generator import generate_report


class TestJobShield(unittest.TestCase):

    def test_email_extraction(self):

        text = "Contact hr@example.com"

        self.assertEqual(

            extract_emails(text),

            ["hr@example.com"]

        )

    def test_duplicate_emails(self):

        text = (
            "hr@example.com hr@example.com"
        )

        self.assertEqual(

            len(extract_emails(text)),

            1

        )

    def test_url_extraction(self):

        text = "Apply at https://jobs.example.com."

        self.assertEqual(

            extract_urls(text),

            ["https://jobs.example.com"]

        )

    def test_suspicious_http_url(self):

        result = analyze_url(
            "http://192.0.2.1"
        )

        self.assertIn(

            "Unencrypted HTTP URL",

            result

        )

    def test_shortened_url(self):

        result = analyze_url(
            "https://bit.ly/test"
        )

        self.assertIn(

            "Shortened URL detected",

            result

        )

    def test_normal_url(self):

        result = analyze_url(
            "https://jobs.example.com"
        )

        self.assertEqual(result, [])

    def test_registration_fee(self):

        warnings = detect_warning_signs(

            "Pay registration fee of Rs. 999."

        )

        self.assertTrue(

            any(
                item["critical"]
                for item in warnings
            )

        )

    def test_negated_payment(self):

        warnings = detect_warning_signs(

            "Do not pay a registration fee."

        )

        self.assertEqual(warnings, [])

    def test_otp_request(self):

        warnings = detect_warning_signs(

            "Please share your OTP."

        )

        self.assertTrue(

            any(
                item["critical"]
                for item in warnings
            )

        )

    def test_genuine_style_offer(self):

        warnings = detect_warning_signs(

            "Attend a technical assessment "
            "followed by an HR interview."

        )

        self.assertEqual(warnings, [])

    def test_critical_warning_override(self):

        warnings = [{

            "message": "Upfront fee",

            "weight": 40,

            "critical": True

        }]

        result = calculate_risk(

            10,

            warnings

        )

        self.assertGreaterEqual(

            result["score"],

            80

        )

    def test_score_limits(self):

        result = calculate_risk(

            100,

            [{

                "message": "Warning",

                "weight": 200,

                "critical": True

            }]

        )

        self.assertLessEqual(

            result["score"],

            100

        )

    def test_database(self):

        with tempfile.TemporaryDirectory() as temp:

            path = Path(temp) / "test.db"

            initialize_database(path)

            result = {

                "ml_score": 90,

                "hybrid_score": 85,

                "risk_level": "HIGH CONCERN",

                "warnings": []

            }

            save_analysis(

                "Test",

                result,

                path

            )

            self.assertEqual(

                len(get_history(path)),

                1

            )

            clear_history(path)

            self.assertEqual(

                len(get_history(path)),

                0

            )

    def test_pdf_report(self):

        result = {

            "ml_score": 90,

            "hybrid_score": 85,

            "risk_level": "HIGH CONCERN",

            "warnings": []

        }

        pdf = generate_report(

            result,

            "Test"

        )

        self.assertTrue(

            pdf.startswith(b"%PDF")

        )


if __name__ == "__main__":

    unittest.main()
