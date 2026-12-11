from itertools import groupby

from django import forms
from django.contrib import admin
from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from .models import Policy

AUTO = ("month", "ym", "payout", "after_tds", "margin", "g_margin_pct", "cb", "incentive")


def num(v):
    return float(v or 0)


def month_key(p):
    return (p.date.year, p.date.month)


def month_groups(queryset):
    """Yield (label, [policies]) for each month, oldest first."""
    rows = list(queryset.order_by("date", "uid"))
    for _, items in groupby(rows, key=month_key):
        items = list(items)
        yield items[0].date.strftime("%B %Y"), items


# ----------------------------------------------------------------------------
# Columns: (header, getter, kind)   kind = text | date | num
# ----------------------------------------------------------------------------
EXCEL_COLS = [
    ("UID",            lambda p: str(p.uid),                 "text"),
    ("Date",           lambda p: p.date,                     "date"),
    ("Vehicle Type",   lambda p: str(p.vehicle_type or ""),  "text"),
    ("Vehicle No.",    lambda p: str(p.vehicle_number or ""), "text"),
    ("Agent",          lambda p: str(p.agent or ""),         "text"),
    ("Client",         lambda p: str(p.client or ""),        "text"),
    ("Insurer",        lambda p: str(p.insurer or ""),       "text"),
    ("Pay Mode",       lambda p: str(p.pay_mode or ""),      "text"),
    ("Gross",          lambda p: num(p.gross),               "num"),
    ("TP",             lambda p: num(p.tp),                  "num"),
    ("OD",             lambda p: num(p.od),                  "num"),
    ("Net",            lambda p: num(p.net),                 "num"),
    ("Agreed",         lambda p: num(p.agreed),              "num"),
    ("Payout",         lambda p: num(p.payout),              "num"),
    ("After TDS",      lambda p: num(p.after_tds),           "num"),
    ("Margin",         lambda p: num(p.margin),              "num"),
    ("G Margin %",     lambda p: num(p.g_margin_pct),        "pct"),
    ("CB",             lambda p: num(p.cb),                  "num"),
    ("Incentive",      lambda p: num(p.incentive),           "num"),
]

PDF_COLS = [
    ("UID",        lambda p: str(p.uid),                                  "text"),
    ("Date",       lambda p: p.date.strftime("%d-%m-%Y"),                 "text"),
    ("Vehicle",    lambda p: str(p.vehicle_type or ""),                   "text"),
    ("Agent",      lambda p: str(p.agent or "")[:18],                     "text"),
    ("Insurer",    lambda p: str(p.insurer or "")[:18],                   "text"),
    ("Net",        lambda p: num(p.net),                                  "num"),
    ("Payout",     lambda p: num(p.payout),                               "num"),
    ("After TDS",  lambda p: num(p.after_tds),                            "num"),
    ("Margin",     lambda p: num(p.margin),                               "num"),
    ("G Margin %", lambda p: num(p.g_margin_pct),                         "pct"),
    ("CB",         lambda p: num(p.cb),                                   "num"),
    ("Incentive",  lambda p: num(p.incentive),                            "num"),
]


# ----------------------------------------------------------------------------
# EXCEL  (one sheet per month + Summary sheet)
# ----------------------------------------------------------------------------
@admin.action(description="Download selected as Excel (month-wise)")
def download_excel(modeladmin, request, queryset):
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"

    head_fill = PatternFill("solid", fgColor="1F3A5F")
    head_font = Font(bold=True, color="FFFFFF")
    total_fill = PatternFill("solid", fgColor="DFE6EE")
    thin = Side(style="thin", color="BBBBBB")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    summary_rows = []

    for label, items in month_groups(queryset):
        ws = wb.create_sheet(title=label[:31])

        # header
        for c, (h, _, _) in enumerate(EXCEL_COLS, start=1):
            cell = ws.cell(row=1, column=c, value=h)
            cell.fill, cell.font, cell.border = head_fill, head_font, border
            cell.alignment = Alignment(horizontal="center")

        # data
        for r, p in enumerate(items, start=2):
            for c, (_, getter, kind) in enumerate(EXCEL_COLS, start=1):
                cell = ws.cell(row=r, column=c, value=getter(p))
                cell.border = border
                if kind == "date":
                    cell.number_format = "DD-MM-YYYY"
                elif kind in ("num", "pct"):
                    cell.number_format = "#,##0.00"

        # totals row (SUM formulas)
        last = len(items) + 1
        tr = last + 1
        ws.cell(row=tr, column=1, value="TOTAL")
        for c, (_, _, kind) in enumerate(EXCEL_COLS, start=1):
            if kind == "num":
                col = get_column_letter(c)
                ws.cell(row=tr, column=c, value=f"=SUM({col}2:{col}{last})").number_format = "#,##0.00"
        for c in range(1, len(EXCEL_COLS) + 1):
            cell = ws.cell(row=tr, column=c)
            cell.font, cell.fill, cell.border = Font(bold=True), total_fill, border

        # widths + freeze header
        for c, (h, _, _) in enumerate(EXCEL_COLS, start=1):
            ws.column_dimensions[get_column_letter(c)].width = max(12, len(h) + 4)
        ws.freeze_panes = "A2"

        summary_rows.append((
            label, len(items),
            sum(num(p.gross) for p in items),
            sum(num(p.net) for p in items),
            sum(num(p.payout) for p in items),
            sum(num(p.after_tds) for p in items),
            sum(num(p.margin) for p in items),
            sum(num(p.cb) for p in items),
            sum(num(p.incentive) for p in items),
        ))

    # Summary sheet
    sh = ["Month", "Policies", "Gross", "Net", "Payout", "After TDS", "Margin", "CB", "Incentive"]
    for c, h in enumerate(sh, start=1):
        cell = summary.cell(row=1, column=c, value=h)
        cell.fill, cell.font, cell.border = head_fill, head_font, border
        cell.alignment = Alignment(horizontal="center")
        summary.column_dimensions[get_column_letter(c)].width = 16
    for r, row in enumerate(summary_rows, start=2):
        for c, v in enumerate(row, start=1):
            cell = summary.cell(row=r, column=c, value=v)
            cell.border = border
            if c > 2:
                cell.number_format = "#,##0.00"
    if summary_rows:
        tr = len(summary_rows) + 2
        summary.cell(row=tr, column=1, value="GRAND TOTAL")
        for c in range(2, len(sh) + 1):
            col = get_column_letter(c)
            fmt = "0" if c == 2 else "#,##0.00"
            summary.cell(row=tr, column=c, value=f"=SUM({col}2:{col}{tr - 1})").number_format = fmt
        for c in range(1, len(sh) + 1):
            cell = summary.cell(row=tr, column=c)
            cell.font, cell.fill, cell.border = Font(bold=True), total_fill, border
    summary.freeze_panes = "A2"

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = 'attachment; filename="policy_records_monthwise.xlsx"'
    wb.save(response)
    return response


# ----------------------------------------------------------------------------
# PDF  (one section per month, page break between months)
# ----------------------------------------------------------------------------
def _fmt(v, kind):
    return f"{v:,.2f}" if kind in ("num", "pct") else v


@admin.action(description="Download selected as PDF (month-wise)")
def download_pdf(modeladmin, request, queryset):
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="policy_records_monthwise.pdf"'

    doc = SimpleDocTemplate(response, pagesize=landscape(A4),
                            leftMargin=15, rightMargin=15, topMargin=20, bottomMargin=20)
    styles = getSampleStyleSheet()
    elements = []
    first = True

    for label, items in month_groups(queryset):
        if not first:
            elements.append(PageBreak())
        first = False

        elements.append(Paragraph(f"Policy Records - {label}", styles["Title"]))
        elements.append(Paragraph(f"Total policies: {len(items)}", styles["Normal"]))
        elements.append(Spacer(1, 8))

        data = [[h for h, _, _ in PDF_COLS]]
        for p in items:
            data.append([_fmt(g(p), k) for _, g, k in PDF_COLS])

        # totals
        total_row = []
        for i, (h, g, k) in enumerate(PDF_COLS):
            if i == 0:
                total_row.append("TOTAL")
            elif k == "num":
                total_row.append(f"{sum(g(p) for p in items):,.2f}")
            else:
                total_row.append("")
        data.append(total_row)

        table = Table(data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3a5f")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("ALIGN", (5, 1), (-1, -1), "RIGHT"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#f2f5f9")]),
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#dfe6ee")),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ]))
        elements.append(table)

    if not elements:
        elements.append(Paragraph("No records selected.", styles["Normal"]))

    doc.build(elements)
    return response


# ----------------------------------------------------------------------------
class PolicyForm(forms.ModelForm):
    class Meta:
        model = Policy
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date"].required = True


@admin.register(Policy)
class PolicyAdmin(admin.ModelAdmin):
    form = PolicyForm
    actions = [download_excel, download_pdf]
    date_hierarchy = "date"
    list_display = ("uid", "date", "vehicle_type", "agent", "insurer", "net",
                    "payout", "after_tds", "margin", "g_margin_pct", "cb", "incentive")
    list_filter = ("insurer", "vehicle_type", "pay_mode", "make")
    search_fields = ("uid", "vehicle_number", "agent", "client")
    list_per_page = 50
    readonly_fields = AUTO
    fieldsets = (
        ("Policy details", {"fields": ("uid", "date", "vehicle_type", "vehicle_number", "agent", "client",
                                       "make", "engine", "gvw_cc", "policy_start")}),
        ("Payment", {"fields": ("pay_mode", "agreed")}),
        ("Premium", {"fields": ("gross", "tp", "od", "net")}),
        ("Insurer & payout rates", {"fields": (
            "insurer",
            ("po_net", "po_net_extra"),
            ("po_od", "po_od_extra"),
            ("po_tp", "po_tp_extra"),
        )}),
        ("Auto-calculated on save", {
            "description": "These fields are filled automatically when you click Save "
                           "(rules are in dashboard/calculations.py).",
            "fields": AUTO}),
    )  