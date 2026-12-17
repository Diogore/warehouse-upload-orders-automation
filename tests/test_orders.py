from pathlib import Path
from threading import Thread
from tempfile import TemporaryDirectory
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import json
import unittest

from orders import read_input,validate_rows,to_xml,parse_xml
from gateway import Registry,make_server
from automate import local_url

ROWS=[{"order_id":"ORD-1001","item_code":"SKU-101","quantity":"12"},
      {"order_id":"ORD-1001","item_code":"SKU-102","quantity":3},
      {"order_id":"ORD-1002","item_code":"SKU-101","quantity":8}]

class OrderTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)
    def test_validation_and_determinism(self):
        items=validate_rows(ROWS)
        self.assertEqual(parse_xml(to_xml(items)),items)
        self.assertEqual(to_xml(list(reversed(items))),to_xml(items))
        with self.assertRaises(ValueError):
            validate_rows(ROWS+[ROWS[0]])
        with self.assertRaises(ValueError):
            validate_rows([{**ROWS[0],"quantity":"-2"}])
        with self.assertRaises(ValueError):
            parse_xml(b'<!DOCTYPE foo><WarehouseOrders version="1.0"/>')
    def test_csv_and_xlsx(self):
        csv=self.path/"orders.csv"
        csv.write_text("order_id,item_code,quantity\nORD-1001,SKU-101,12\n")
        self.assertEqual(len(read_input(csv)),1)
        try:
            from openpyxl import Workbook
        except ImportError:
            self.skipTest("openpyxl not installed")
        workbook=Workbook()
        workbook.active.append(["order_id","item_code","quantity"])
        workbook.active.append(["ORD-1001","SKU-101",12])
        file=self.path/"orders.xlsx"
        workbook.save(file)
        workbook.close()
        self.assertEqual(read_input(csv),read_input(file))
    def test_gateway_duplicate(self):
        db=Registry(self.path/"orders.db")
        data=to_xml(validate_rows(ROWS))
        self.assertEqual(db.accept(data)["status"],"IMPORTED")
        self.assertEqual(db.accept(data.replace(b"\n",b""))["status"],"DUPLICATE")
        with self.assertRaises(ValueError):
            db.accept(b"invalid xml")
    def test_http(self):
        server=make_server(self.path/"http.db",0)
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url=f"http://127.0.0.1:{server.server_port}/api/upload"
        body=to_xml(validate_rows(ROWS))
        def post(data):
            req=Request(url,data=data,headers={"Content-Type":"application/xml"})
            with urlopen(req) as res:
                return json.load(res)
        self.assertEqual(post(body)["status"],"IMPORTED")
        self.assertEqual(post(body)["status"],"DUPLICATE")
        with self.assertRaises(HTTPError) as exc:
            post(b"broken")
        self.assertEqual(exc.exception.code,400)
        with self.assertRaises(ValueError):
            local_url("https://example.org")
