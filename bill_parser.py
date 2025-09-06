import re
import requests
import pdfplumber
from dataclasses import dataclass
from typing import List

month_text_to_number = {
    "Jan": "01",
    "Feb": "02",
    "Mar": "03",
    "Apr": "04",
    "May": "05",
    "Jun": "06",
    "Jul": "07",
    "Aug": "08",
    "Sep": "09",
    "Oct": "10",
    "Nov": "11",
    "Dec": "12",
}
@dataclass
class Item:
    name: str
    unit_price: float
    quantity: float
    total_price: float

@dataclass
class Receipt:
    date: str
    time: str
    terminal_id: str
    total_amount: float
    tax_total: float
    shop_name: str
    items: List[Item]

def download_pdf(url: str, filename: str = "receipt.pdf") -> str:
    r = requests.get(url)
    r.raise_for_status()
    with open(filename, "wb") as f:
        f.write(r.content)
    return filename

def parse_receipt(pdf_path: str) -> Receipt:
    with pdfplumber.open(pdf_path) as pdf:
        text = "".join((page.extract_text() or "") + "\n" for page in pdf.pages)

    # Дата и время
    dt_match = re.search(r'DATUM\s+(\d{2})(\d{2})(\d{2})\s+VREME\s+(\d{2})(\d{2})(\d{2})', text)
    if dt_match:
        dd, mm, yy, HH, MM, SS = dt_match.groups()
        date = f"20{yy}-{mm}-{dd}"
        time = f"{HH}:{MM}:{SS}"
    else:
        dt_match = re.search(r"ПФР време:\s+(\d{2})-([A-Za-z]{3})-(\d{2})\s+(\d{2}):(\d{2}):(\d{2})", text)
        if dt_match:
            print("Date and time found in the receipt 2nd try")
            dd, mm, yy, HH, MM, SS = dt_match.groups()
            if mm in month_text_to_number:
                mm = month_text_to_number[mm]
            date = f"20{yy}-{mm}-{dd}"
            time = f"{HH}:{MM}:{SS}"
        else:
            date = time = None
            print(f"Date and time not found in the receipt {pdf_path}")
            print(text)

    # Terminal ID
    term_match = re.search(r'TERMINAL ID\s+(\S+)', text)
    terminal_id = term_match.group(1) if term_match else None

    # Sum
    total_match = re.search(r'Укупан износ[: ]+([\d\.,]+)', text)
    total_amount = float(total_match.group(1).replace('.', '').replace(",",".")) if total_match else None

    # Taxes sum
    tax_match = re.search(r'Укупан износ пореза[: ]+([\d\.,]+)', text)
    tax_total = float(tax_match.group(1).replace('.', '').replace(",",".")) if tax_match else None
    # Items
    items = []
    items_block = re.search(r'Артикли([\s\S]+?)Укупан износ', text)
    if items_block:
        cleared_items_block = items_block.group(1).splitlines()[3:-1]
        cleared_items_block = list(zip(cleared_items_block[0::2], cleared_items_block[1::2]))
        for name, prices in cleared_items_block:
            name = name.strip()
            prices = prices.strip()
            
            unit_price, quantity, total_price = prices.split()
            unit_price = float(unit_price.replace('.', '').replace(",","."))
            quantity = float(quantity)
            total_price = float(total_price.replace('.', '').replace(",","."))
            items.append(Item(name, unit_price, quantity, total_price))
            if abs(unit_price * quantity - total_price) > 1:
                print(f"Unit price * quantity != total price: {unit_price} * {quantity} ({unit_price * quantity}) != {total_price}")
    shop = re.search(r'============ ФИСКАЛНИ РАЧУН ============([\s\S]+?)Касир:', text)
    if shop:
        shop_name = " ".join(shop.group(1).split("\n")[2:4])
    else:
        shop_name = ""

    return Receipt(
        date=date,
        time=time,
        terminal_id=terminal_id,
        total_amount=total_amount,
        tax_total=tax_total,
        shop_name=shop_name,
        items=items
    )
def print_receipt(receipt: Receipt):
    print(f"Shop: {receipt.shop_name}")
    print(f"Date: {receipt.date}")
    print(f"Time: {receipt.time}")
    print(f"Terminal ID: {receipt.terminal_id}")
    print(f"Total sum: {receipt.total_amount} RSD")
    print(f"Tax sum: {receipt.tax_total} RSD")
    print("Items:")
    for item in receipt.items:
        print(f" - {item.name:<50} {item.quantity:>5} × {item.unit_price:>10} = {item.total_price:>10}")
