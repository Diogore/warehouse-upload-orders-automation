from pathlib import Path
from threading import Thread
from tempfile import TemporaryDirectory
import os
import unittest
from automate import new_driver,upload
from gateway import make_server
from orders import validate_rows,to_xml

@unittest.skipUnless(os.getenv("RUN_BROWSER_TESTS")=="1","Browser test is opt-in")
class BrowserTests(unittest.TestCase):
    def test_xml_upload(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            xml=root/"batch.xml"
            xml.write_bytes(to_xml(validate_rows([{"order_id":"ORD-1001","item_code":"SKU-101","quantity":3}])))
            server=make_server(root/"orders.db",0)
            Thread(target=server.serve_forever,daemon=True).start()
            try:
                driver=new_driver()
                try:
                    url=f"http://127.0.0.1:{server.server_port}"
                    self.assertEqual(upload(driver,url,xml)["status"],"IMPORTED")
                    self.assertEqual(upload(driver,url,xml)["status"],"DUPLICATE")
                finally:
                    driver.quit()
            finally:
                server.shutdown()
                server.server_close()
