"""Regression tests for simulation, validation CLI and uploaded data boundaries."""
import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from src import dashboard_utils as uploads
from src import generate_simulated_annotations as sim
from src import validate_dataset as validator

HEADER = "record_id,text,intent,sentiment,urgency,review_required\n"
VALID = HEADER + "001,Receipt please,billing,neutral,low,no_review\n"


class TemporaryFiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)


class SimulationTests(TemporaryFiles):
    def test_rules(self):
        cases = [
            ("CHARGED TWICE", "billing", "negative", "high"),
            ("Great package, late delivery", "shipping", "mixed", "medium"),
            ("Reset my password", "account_access", "neutral", "low"),
            ("App crashes every time", "technical_support", "negative", "high"),
            ("Love this layout", "product_feedback", "positive", "low"),
            ("Cannot log in after an error", "account_access", "negative", "high"),
        ]
        for text, intent, sentiment, urgency in cases:
            with self.subTest(text=text):
                self.assertEqual(sim.classify(text), dict(
                    intent=intent, sentiment=sentiment, urgency=urgency,
                    review_required="human_review" if urgency == "high" else "no_review"))

    def generate(self, rows):
        source = self.folder / "source.csv"
        source.write_text("record_id,text\n" + rows, encoding="utf-8-sig")
        a, b = self.folder / "a.csv", self.folder / "b.csv"
        with patch.multiple(sim, ROOT=self.folder, SOURCE=source, OUTPUT_A=a, OUTPUT_B=b):
            with redirect_stdout(io.StringIO()):
                sim.main()
        return [list(csv.DictReader(p.read_text(encoding="utf-8").splitlines())) for p in (a,b)]

    def test_controlled_variations(self):
        rows = ('LF003,Late delivery\nLF004,App crashes every time\n'
                'LF008,Great but broken\nLF012,Settings help\nLF018,Receipt please\n'
                'LF025,Account settings\nZZ001,"Thanks, café!"\n')
        a,b = self.generate(rows)
        self.assertEqual(len(a), 7)
        self.assertEqual(len(b), 7)
        self.assertEqual(list(a[0]), sim.FIELDS)
        self.assertEqual(a[-1], b[-1])
        self.assertEqual(a[-1]["text"], "Thanks, café!")
        diffs = [(x["record_id"], k, y[k]) for x,y in zip(a,b) for k in sim.FIELDS if x[k]!=y[k]]
        self.assertEqual(diffs, [
            ("LF003","urgency","low"), ("LF004","review_required","no_review"),
            ("LF008","sentiment","positive"), ("LF012","intent","technical_support"),
            ("LF018","urgency","medium"), ("LF025","review_required","human_review")])
        self.assertEqual(self.generate(rows), [a,b])

    def test_invalid_source_never_exports(self):
        for rows, message in [("", "no records"), (",hello\n","missing"),
                              ("A,\n","missing"), ("A,x\nA,y\n","Duplicate")]:
            with self.subTest(rows=rows):
                with self.assertRaisesRegex(ValueError, message):
                    self.generate(rows)
                self.assertFalse((self.folder/"a.csv").exists())
                self.assertFalse((self.folder/"b.csv").exists())


class ValidationCliTests(TemporaryFiles):
    def invoke(self, text, expected, schema=None):
        data = self.folder/"input.csv"
        report = self.folder/"reports"/"result.json"
        if text is not None:
            data.write_text(text, encoding="utf-8")
        args = ["validate_dataset", "--input", str(data), "--report", str(report)]
        if schema is not None:
            config = self.folder/"schema.json"
            config.write_text(schema, encoding="utf-8")
            args.extend(["--schema", str(config)])
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", args), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(validator.main(), expected)
        if expected == 2:
            self.assertFalse(report.exists())
            self.assertIn("ERROR",err.getvalue())
            return err.getvalue()
        result = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(out.getvalue()), result)
        self.assertEqual(result["status"], "PASS" if expected == 0 else "FAIL")
        return result

    def test_success(self):
        self.assertEqual(self.invoke(VALID,0)["row_count"],1)

    def test_custom(self):
        r = self.invoke("record_id,text,grade\n1,Hello,good\n",0,'{"grade":["good","bad"]}')
        self.assertEqual(r["label_distributions"]["grade"], {"good":1})

    def test_invalid_label(self):
        r = self.invoke(VALID.replace("billing","wrong"),1)
        self.assertEqual(r["invalid_label_details"]["intent"]["invalid_values"], ["wrong"])

    def test_missing_columns(self):
        self.assertEqual(len(self.invoke("record_id,text\n1,x\n",1)["missing_columns"]),4)

    def test_no_rows(self):
        self.assertIn("empty_dataset",[e["type"] for e in self.invoke(HEADER,1)["errors"]])

    def test_missing_file(self):
        self.assertIn("not found",self.invoke(None,2))

    def test_unreadable_csv(self):
        self.assertIn("read CSV",self.invoke("",2))

    def test_bad_schema(self):
        self.assertIn("invalid schema",self.invoke(VALID,2,"{"))


class UploadBoundaryTests(unittest.TestCase):
    def test_csv_roundtrip(self):
        frame = uploads.read_uploaded_dataset("SAMPLE.CSV",
            'record_id,text\n\n001,"Hello, café"\n002,NA\n'.encode("utf-8-sig"))
        self.assertEqual(frame.to_dict("list"),dict(record_id=["001","002"],text=["Hello, café","NA"]))

    def test_invalid_csv(self):
        for raw, detail in [(b"\xff","UTF-8"), (b"\n","no columns"), (b"a, \n","unnamed"),
                            (b"a,b\nx\n","column count"), (b'a\n"open',"CSV structure")]:
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError,detail):
                uploads.read_uploaded_dataset("a.csv",raw)

    def test_size_limits(self):
        with patch.multiple(uploads, MAX_FILE_SIZE=10, MAX_SCHEMA_SIZE=1, MAX_COLUMNS=1, MAX_ROWS=1):
            for name, payload in [("a.csv",b"x"*11),("a.csv",b"a,b\n"),("a.csv",b"a\n1\n2\n")]:
                with self.subTest(payload=payload), self.assertRaises(ValueError):
                    uploads.read_uploaded_dataset(name,payload)
            with self.assertRaisesRegex(ValueError,"exceeds"):
                uploads.read_uploaded_schema(b"{}")

    def test_schema_decoding(self):
        for content in (b"", b"\xff", b"{", b"[]"):
            with self.subTest(content=content), self.assertRaises(ValueError):
                uploads.read_uploaded_schema(content)
        self.assertEqual(uploads.read_uploaded_schema('{"grade":["ok"]}'.encode("utf-8-sig")),
                         {"grade":{"ok"}})

    def workbook(self):
        buf=io.BytesIO()
        with pd.ExcelWriter(buf,engine="openpyxl") as writer:
            pd.DataFrame({"x":["001","002"]}).to_excel(writer,index=False,sheet_name="first")
            pd.DataFrame({"other":["unused"]}).to_excel(writer,index=False,sheet_name="second")
        return buf.getvalue()

    def test_excel_first_sheet(self):
        df=uploads.read_uploaded_dataset("a.xlsx",self.workbook())
        self.assertEqual(df.to_dict("list"),{"x":["001","002"]})

    def test_excel_limits(self):
        payload=self.workbook()
        for limit, msg in [("MAX_ROWS","Maximum supported rows"),("MAX_EXCEL_EXPANDED_SIZE","too large")]:
            with self.subTest(limit=limit),patch.object(uploads,limit,1),self.assertRaisesRegex(ValueError,msg):
                uploads.read_uploaded_dataset("a.xlsx",payload)

    def test_damaged_excel(self):
        with self.assertRaisesRegex(ValueError,"corrupted"):
            uploads.read_uploaded_dataset("a.xlsx",b"invalid")
        buf=io.BytesIO()
        pd.DataFrame().to_excel(buf,index=False,engine="openpyxl")
        with self.assertRaisesRegex(ValueError,"empty"):
            uploads.read_uploaded_dataset("a.xlsx",buf.getvalue())

    def test_partial_data_quality(self):
        frame=pd.DataFrame({"intent":["billing","wrong"," "]})
        result=uploads.calculate_quality_metrics(frame)
        self.assertEqual([result[k] for k in ("valid_labels","invalid_labels","missing_labels")],[1,1,10])
        self.assertEqual(result["total_labels"],12)
