# SPDX-License-Identifier: MIT
"""Tests for CSV loading, money parsing, reports and CLI.

Author: Abu Samet Ibna Haque
"""
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from cod_payout_reconciler import (dispute_message, format_bdt, load_parcels,
                                   load_statement, parse_money, reconcile,
                                   render_exceptions_csv, render_json,
                                   render_text)
from cod_payout_reconciler.cli import main

PARCELS = """consignment,courier,status,cod_amount,advance,expected_delivery_charge,delivered_on
DEMO-1,DemoCourier,delivered,"1,850",0,120,2026-12-10
DEMO-2,DemoCourier,rto,990,0,0,
"""
STATEMENT = """tracking_id,collected,delivery_charge
DEMO-1,1850,120
DEMO-2,0,0
"""


class TestMoney(unittest.TestCase):
    def test_parse_variants(self):
        self.assertEqual(parse_money("৳1,850"), Decimal(1850))
        self.assertEqual(parse_money("Tk 1,850.50"), Decimal("1850.50"))
        self.assertEqual(parse_money("১৮৫০"), Decimal(1850))
        self.assertEqual(parse_money(""), Decimal(0))
        self.assertEqual(parse_money(None), Decimal(0))
        self.assertEqual(parse_money(42), Decimal(42))

    def test_parse_garbage_raises(self):
        with self.assertRaises(ValueError):
            parse_money("abc")

    def test_format(self):
        self.assertEqual(format_bdt(Decimal("1850")), "৳1,850.00")
        self.assertEqual(format_bdt(Decimal("-120")), "-৳120.00")


class TestCsv(unittest.TestCase):
    def test_load_with_aliases_and_status_mapping(self):
        parcels = load_parcels(PARCELS)
        self.assertEqual(parcels[0].cod_amount, Decimal(1850))
        self.assertEqual(parcels[1].status, "returned")  # rto alias
        statement = load_statement(STATEMENT)
        self.assertEqual(statement[0].consignment, "DEMO-1")
        self.assertEqual(statement[0].cod_collected, Decimal(1850))

    def test_missing_consignment_raises(self):
        with self.assertRaises(ValueError):
            load_parcels("consignment,cod_amount\n,100\n")

    def test_unknown_status_raises(self):
        with self.assertRaises(ValueError):
            load_parcels("consignment,status,cod_amount\nA1,lost,100\n")

    def test_bom_and_blank_lines(self):
        parcels = load_parcels("\ufeffconsignment,cod_amount\nA1,100\n\n")
        self.assertEqual(len(parcels), 1)


class TestReport(unittest.TestCase):
    def setUp(self):
        self.report = reconcile(load_parcels(PARCELS), load_statement(STATEMENT),
                                received=Decimal(1730))

    def test_text_en_and_bn(self):
        self.assertIn("MATCHED", render_text(self.report))
        self.assertIn("মিলেছে", render_text(self.report, lang="bn"))
        with self.assertRaises(ValueError):
            render_text(self.report, lang="fr")

    def test_json_round_trip(self):
        data = json.loads(render_json(self.report))
        self.assertEqual(data["verdict"], "matched")
        self.assertEqual(data["expected_net_total"], "1730")

    def test_exceptions_csv_header(self):
        self.assertTrue(render_exceptions_csv(self.report)
                        .startswith("kind,consignment"))

    def test_dispute_message_when_clean(self):
        self.assertIn("nothing to dispute", dispute_message(self.report))

    def test_dispute_message_lists_exceptions(self):
        report = reconcile(load_parcels(PARCELS), [])
        msg = dispute_message(report, courier="DemoCourier")
        self.assertIn("DEMO-1", msg)
        self.assertIn("DemoCourier", msg)
        self.assertIn("DEMO-1", dispute_message(report, lang="bn"))


class TestCli(unittest.TestCase):
    def _run(self, parcels_text, statement_text, extra=()):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "p.csv"
            s = Path(tmp) / "s.csv"
            p.write_text(parcels_text, encoding="utf-8")
            s.write_text(statement_text, encoding="utf-8")
            return main(["reconcile", "--parcels", str(p),
                         "--statement", str(s), *extra])

    def test_matched_exit_zero(self):
        self.assertEqual(self._run(PARCELS, STATEMENT,
                                   ["--received", "1730"]), 0)

    def test_exceptions_exit_two(self):
        self.assertEqual(self._run(PARCELS, "consignment,cod_collected\n"), 2)

    def test_missing_file_exit_one(self):
        self.assertEqual(main(["reconcile", "--parcels", "/nope.csv",
                               "--statement", "/nope2.csv"]), 1)


if __name__ == "__main__":
    unittest.main()
