"""Reading the uploaded Excel/CSV file and saving it to the database."""
import random
import re
from datetime import date, timedelta

import pandas as pd
from django.db import transaction

from .models import Policy

# model field -> normalised header (lower-case, only a-z and 0-9)
COLS = {
    "uid": "uniqueid", "date": "date", "month": "month",
    "vehicle_type": "vehicletype", "vehicle_number": "vehiclenumber",
    "agent": "agentname", "client": "clientsname", "make": "make",
    "engine": "enginelast5digit", "pay_mode": "modeofpayment",
    "agreed": "payagreedamount", "policy_start": "policystartdate",
    "gvw_cc": "gvwcc", "gross": "grosspremium", "tp": "tppremium",
    "od": "odpremiumpostdiscount", "net": "netpremium",
    "insurer": "insurancecompanyname", "po_net": "poonnet", "po_od": "poonod",
    "po_tp": "poontp", "payout": "totalpayout", "after_tds": "aftertds",
    "margin": "margin", "g_margin_pct": "gmargin", "cb": "cbamount",
    "incentive": "incentive",
}
NUMS = ["agreed", "gross", "tp", "od", "net", "po_net", "po_od", "po_tp",
        "payout", "after_tds", "margin", "g_margin_pct", "cb", "incentive"]
DATES = ["date", "policy_start"]
CATS = ["vehicle_type", "agent", "make", "pay_mode", "insurer"]       # default "—"
TEXTS = ["uid", "month", "vehicle_number", "client", "engine", "gvw_cc"]  # default ""


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _num(s):
    s = s.astype(str).str.replace(r"[₹,%\s]", "", regex=True)
    return pd.to_numeric(s, errors="coerce").fillna(0.0)


def _text(s, default=""):
    s = s.fillna("").astype(str).str.strip()
    s = s.where(~s.isin(["nan", "NaT", "None"]), "")
    s = s.str.slice(0, 250)
    return s.where(s != "", default) if default else s


def read_dataframe(file_obj, filename):
    name = filename.lower()
    if name.endswith(".csv"):
        return pd.read_csv(file_obj, encoding_errors="replace")
    if name.endswith(".xlsx"):
        return pd.read_excel(file_obj, engine="openpyxl")
    if name.endswith(".xls"):
        return pd.read_excel(file_obj, engine="xlrd")
    raise ValueError("Unsupported file type. Please upload .xlsx, .xls or .csv")


def prepare(df):
    cols = {_norm(c): c for c in df.columns}
    if not any(COLS[k] in cols for k in ("net", "tp", "od", "gross", "margin")):
        raise ValueError("Could not find premium/margin columns. Headers found: "
                         + ", ".join(map(str, df.columns[:15])))

    def get(key):
        c = cols.get(COLS[key])
        return df[c] if c is not None else pd.Series([None] * len(df), index=df.index)

    out = pd.DataFrame(index=df.index)
    for k in NUMS:
        out[k] = _num(get(k))
    for k in DATES:
        out[k] = pd.to_datetime(get(k), dayfirst=True, errors="coerce")
    for k in CATS:
        out[k] = _text(get(k), "—")
    for k in TEXTS:
        out[k] = _text(get(k))

    out["date"] = out["date"].fillna(out["policy_start"])
    out.loc[out["net"] == 0, "net"] = out["tp"] + out["od"]
    out = out[~(out["date"].isna() & (out["net"] == 0) & (out["margin"] == 0))]
    out["ym"] = out["date"].dt.strftime("%Y-%m").fillna(out["month"].replace("", "—"))
    return out


@transaction.atomic
def import_file(file_obj, filename, append=False):
    out = prepare(read_dataframe(file_obj, filename))
    if not append:
        Policy.objects.all().delete()
    objs = []
    for r in out.to_dict("records"):
        for k in DATES:
            r[k] = None if pd.isna(r[k]) else r[k].date()
        for k in NUMS:
            r[k] = float(r[k])
        objs.append(Policy(**r))
    Policy.objects.bulk_create(objs, batch_size=500)
    return len(objs)


@transaction.atomic
def load_sample(n=450, seed=7):
    rnd = random.Random(seed)
    insurers = ["ICICI Lombard", "HDFC Ergo", "Bajaj Allianz", "Tata AIG", "New India", "Reliance General", "Digit"]
    vtypes = ["Private Car", "Two Wheeler", "GCV", "PCV", "Misc-D"]
    agents = ["Rohit S", "Anita K", "Vikram P", "Neha G", "Sandeep M", "Pooja R", "Imran A"]
    modes = ["Online", "Cash", "Cheque", "UPI"]
    makes = ["Maruti", "Hyundai", "Tata", "Honda", "Mahindra", "Hero", "Eicher"]
    Policy.objects.all().delete()
    objs = []
    for i in range(n):
        d = date(2026, 4, 1) + timedelta(days=rnd.randrange(246))
        od = 2000 + rnd.random() * 18000
        tp = 1000 + rnd.random() * 9000
        net = od + tp
        ins = rnd.choice(insurers)
        po = 8 + rnd.random() * 14
        margin = net * ((insurers.index(ins) % 3) * 0.02 + rnd.random() * 0.12 - 0.02)
        payout = net * po / 100
        objs.append(Policy(
            uid=f"P{1000 + i}", date=d, month=d.strftime("%b"), ym=d.strftime("%Y-%m"),
            vehicle_type=rnd.choice(vtypes), vehicle_number=f"HR26{rnd.randrange(1000, 9999)}",
            agent=rnd.choice(agents), client=f"Client {i}", make=rnd.choice(makes),
            pay_mode=rnd.choice(modes), gross=net * 1.18, tp=tp, od=od, net=net,
            insurer=ins, po_net=po, po_od=po + 2, po_tp=po - 2, payout=payout,
            after_tds=payout * 0.95, margin=margin, g_margin_pct=margin / net * 100,
            cb=net * 0.03 if rnd.random() < 0.3 else 0,
            incentive=net * 0.01 if rnd.random() < 0.4 else 0,
        ))
    Policy.objects.bulk_create(objs, batch_size=500)
    return len(objs)
