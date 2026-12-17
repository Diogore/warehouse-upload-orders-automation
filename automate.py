"""Convert a synthetic order spreadsheet to XML and optionally upload via Selenium."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit

from orders import read_input,to_xml

def local_url(url: str) -> str:
    p=urlsplit(url)
    if p.scheme!="http" or p.hostname not in {"127.0.0.1","localhost"} or p.username or p.password:
        raise ValueError("Somente o gateway local via HTTP é aceito.")
    return url.rstrip("/")+"/"

def upload(driver,url: str,xml_file: Path,timeout: float=10):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    driver.get(local_url(url))
    wait=WebDriverWait(driver,timeout)
    file_input=wait.until(EC.presence_of_element_located((By.ID,"xmlFile")))
    file_input.send_keys(str(xml_file.resolve()))
    wait.until(EC.element_to_be_clickable((By.ID,"upload"))).click()
    wait.until(lambda d: d.find_element(By.ID,"result").get_attribute("data-state") in {"IMPORTED","DUPLICATE","ERROR"})
    result=driver.find_element(By.ID,"result")
    return {"status":result.get_attribute("data-state"),"message":result.text}

def new_driver(visible=False):
    from selenium import webdriver
    options=webdriver.ChromeOptions()
    if not visible:
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1280,900")
    options.add_argument("--disable-dev-shm-usage")
    return webdriver.Chrome(options=options)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,default=Path("examples/orders.csv"))
    p.add_argument("--xml",type=Path,default=Path("runtime/orders.xml"))
    p.add_argument("--report",type=Path,default=Path("runtime/report.json"))
    p.add_argument("--url",default="http://127.0.0.1:8766")
    p.add_argument("--upload",action="store_true",help="Upload XML via browser (simulador local).")
    p.add_argument("--visible",action="store_true")
    args=p.parse_args()
    started=perf_counter()
    lines=read_input(args.input)
    args.xml.parent.mkdir(parents=True,exist_ok=True)
    args.xml.write_bytes(to_xml(lines))
    result={"status":"GENERATED","message":"XML gerado localmente."}
    if args.upload:
        url=local_url(args.url)
        driver=new_driver(args.visible)
        try:
            result=upload(driver,url,args.xml)
        finally:
            driver.quit()
    result.update(order_count=len({x.order_id for x in lines}),line_count=len(lines),elapsed_seconds=round(perf_counter()-started,3))
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(1 if result["status"]=="ERROR" else 0)
if __name__=="__main__":
    main()
