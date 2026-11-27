import unittest
from calculator import divide, add


class TestCalculator(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(2, 5), 7)

    def test_division(self):
        self.assertEqual(divide(8, 2), 4)

    def test_explicit_zero_guard(self):
        with self.assertRaisesRegex(ValueError, "denominator cannot be zero"):
            divide(2, 0)


if __name__ == "__main__":
    unittest.main()
