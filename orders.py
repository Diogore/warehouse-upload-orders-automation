"""Validate fictional order lines and generate deterministic XML for the local lab."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
import re
from xml.etree import ElementTree as ET

ORDER = re.compile(r"ORD-\d{4}",re.ASCII)
ITEM = re.compile(r"SKU-\d{3}",re.ASCII)
FIELDS = ["order_id","item_code","quantity"]
MAX_LINES=1000

@dataclass(frozen=True,order=True)
class OrderLine:
    order_id: str
    item_code: str
    quantity: int

def validate_rows(rows) -> list[OrderLine]:
    output=[]
    seen=set()
    for index,row in enumerate(rows,2):
        if len(output)>=MAX_LINES:
            raise ValueError(f"Limite de {MAX_LINES} linhas excedido.")
        order=str(row.get("order_id") or "").strip().upper()
        item=str(row.get("item_code") or "").strip().upper()
        qty=str(row.get("quantity") or "").strip()
        if not ORDER.fullmatch(order) or not ITEM.fullmatch(item):
            raise ValueError(f"Linha {index}: identificador de ordem ou item inválido.")
        if not re.fullmatch(r"[0-9]{1,5}",qty) or not 1<=int(qty)<=99999:
            raise ValueError(f"Linha {index}: quantidade deve ser inteira entre 1 e 99999.")
        key=(order,item)
        if key in seen:
            raise ValueError(f"Linha {index}: combinação ordem/item duplicada.")
        seen.add(key)
        output.append(OrderLine(order,item,int(qty)))
    if not output:
        raise ValueError("Nenhuma linha válida.")
    return sorted(output)

def read_input(path: Path) -> list[OrderLine]:
    if path.suffix.lower()==".csv":
        with path.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f)
            if not reader.fieldnames or not set(FIELDS).issubset(reader.fieldnames):
                raise ValueError("Colunas obrigatórias: "+", ".join(FIELDS))
            return validate_rows(reader)
    elif path.suffix.lower()==".xlsx":
        from openpyxl import load_workbook
        workbook=load_workbook(path,read_only=True,data_only=True)
        try:
            rows=workbook.active.iter_rows(values_only=True)
            header=next(rows,())
            if not set(FIELDS).issubset(header):
                raise ValueError("Colunas obrigatórias: "+", ".join(FIELDS))
            return validate_rows(dict(zip(header,row)) for row in rows if any(v is not None for v in row))
        finally:
            workbook.close()
    raise ValueError("Formato aceito: CSV ou XLSX.")

def to_xml(lines: list[OrderLine]) -> bytes:
    root=ET.Element("WarehouseOrders",{"version":"1.0"})
    grouped={}
    for line in validate_rows(dict(order_id=x.order_id,item_code=x.item_code,quantity=x.quantity) for x in lines):
        node=grouped.get(line.order_id)
        if node is None:
            node=ET.SubElement(root,"Order",{"id":line.order_id})
            grouped[line.order_id]=node
        ET.SubElement(node,"Line",{"item":line.item_code,"quantity":str(line.quantity)})
    ET.indent(root,space="  ")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)

def parse_xml(payload: bytes) -> list[OrderLine]:
    if not 0<len(payload)<=256_000:
        raise ValueError("Arquivo XML vazio ou acima do limite permitido.")
    if b"<!DOCTYPE" in payload.upper() or b"<!ENTITY" in payload.upper():
        raise ValueError("Declarações DTD e entidades não são aceitas.")
    try:
        root=ET.fromstring(payload)
    except ET.ParseError as exc:
        raise ValueError("XML inválido.") from exc
    if root.tag!="WarehouseOrders" or root.attrib!={"version":"1.0"}:
        raise ValueError("Esquema de demonstração inválido.")
    rows=[]
    order_ids=set()
    for order in root:
        if order.tag!="Order" or set(order.attrib)!={"id"} or not len(order):
            raise ValueError("Estrutura de ordem inválida.")
        if order.attrib["id"] in order_ids:
            raise ValueError("Ordem duplicada no XML.")
        order_ids.add(order.attrib["id"])
        for line in order:
            if line.tag!="Line" or set(line.attrib)!={"item","quantity"} or len(line):
                raise ValueError("Estrutura de linha inválida.")
            rows.append({"order_id":order.attrib.get("id"),"item_code":line.attrib.get("item"),"quantity":line.attrib.get("quantity")})
    return validate_rows(rows)

