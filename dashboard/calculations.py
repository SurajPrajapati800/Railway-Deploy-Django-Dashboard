"""
AUTO-CALCULATION RULES  (edit this file if your business formula is different)

Run every time a Policy is saved from the Admin panel (Policy.save()).
Records imported from an Excel/CSV file keep the values that are in the file.

Inputs you type in admin : Gross / TP / OD / Net premium, Pay Agreed Amount,
                           PO on Net / PO on OD / PO on TP  (in %)
TDS % and Incentive % are set in config/settings.py (TDS_PERCENT, INCENTIVE_PERCENT)
"""
from django.conf import settings


def calculate(p):
    # --- housekeeping -------------------------------------------------------
    for f in p.NUM_FIELDS:
        setattr(p, f, float(getattr(p, f) or 0))
    d = p.date or p.policy_start
    if d:
        p.ym = d.strftime("%Y-%m")
        p.month = d.strftime("%b")
    elif not p.ym:
        p.ym = "—"
    for f in ("vehicle_type", "agent", "make", "pay_mode", "insurer"):
        if not getattr(p, f):
            setattr(p, f, "—")

    # --- Net premium (if left 0)  = TP + OD ----------------------------------
    if not p.net:
        p.net = p.tp + p.od

    # --- Total Payout ---------------------------------------------------------
    # Jis PO ki value aayegi wahi lagega, teeno ka total jodkar:
    #   Net Premium x PO on Net / 100
    # + OD Premium x PO on OD / 100
    # + TP Premium x PO on TP / 100
     # --- Total Payout ---------------------------------------------------------
    payout = 0.0
    if p.po_net or p.po_net_extra:
        payout += (p.net or 0) * (p.po_net or 0) / 100 + (p.po_net_extra or 0)
    if p.po_od or p.po_od_extra:
        payout += (p.od or 0) * (p.po_od or 0) / 100 + (p.po_od_extra or 0)
    if p.po_tp or p.po_tp_extra:
        payout += (p.tp or 0) * (p.po_tp or 0) / 100 + (p.po_tp_extra or 0)
        
    # --- After TDS = Total Payout - TDS (2%) ----------------------------------
    after_tds = payout - payout * 2 / 100

    # --- Margin = Gross Premium - Pay Agreed Amount (0 if agreed is blank) ----
    margin = p.gross - p.agreed if p.agreed else 0.0

    # --- G Margin % = Margin / Gross Premium x 100 ----------------------------
    g_margin_pct = (margin / p.gross) * 100 if p.gross else 0.0

    # --- CB Amount = After TDS - Margin ---------------------------------------
    cb = after_tds - margin

    # --- Incentive = CB Amount x 10 / 100 -------------------------------------
    incentive = cb * 10 / 100

    # --- Store results rounded to 2 decimals ----------------------------------
    p.payout       = round(payout, 2)
    p.after_tds    = round(after_tds, 2)
    p.margin       = round(margin, 2)
    p.g_margin_pct = round(g_margin_pct, 2)
    p.cb           = round(cb, 2)
    p.incentive    = round(incentive, 2)