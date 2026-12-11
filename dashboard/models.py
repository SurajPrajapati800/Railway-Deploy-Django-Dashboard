from django.db import models

from .calculations import calculate


def money(label):
    return models.FloatField(label, default=0, blank=True)


class Policy(models.Model):
    NUM_FIELDS = ["agreed", "gross", "tp", "od", "net", "po_net", "po_od", "po_tp",
                  "payout", "after_tds", "margin", "g_margin_pct", "cb", "incentive"]
    uid = models.CharField("Unique ID", max_length=255, blank=True)
    date = models.DateField(null=True, blank=True, db_index=True)
    month = models.CharField(max_length=255, blank=True, editable=False)
    ym = models.CharField("Year-Month", max_length=255, db_index=True, editable=False)
    vehicle_type = models.CharField(max_length=255, db_index=True)
    vehicle_number = models.CharField(max_length=255, blank=True)
    agent = models.CharField("Agent Name", max_length=255, db_index=True)
    client = models.CharField("Client's Name", max_length=255, blank=True)
    make = models.CharField(max_length=255, db_index=True)
    engine = models.CharField("Engine (last 5 digit)", max_length=255, blank=True)
    pay_mode = models.CharField("Mode of Payment", max_length=255, db_index=True)
    agreed = money("Pay Agreed Amount")
    policy_start = models.DateField("Policy Start Date", null=True, blank=True)
    gvw_cc = models.CharField("GVW/CC", max_length=255, blank=True)
    gross = money("Gross Premium")
    tp = money("TP Premium")
    od = money("OD Premium Post Discount")
    net = models.FloatField("Net Premium", default=0, blank=True,
                            help_text="Leave 0 to calculate automatically (TP + OD).")
    insurer = models.CharField("Insurance Company", max_length=255, db_index=True)
    # Percentage fields (ye purane wale hain, hatane nahi hain)
    po_net = models.FloatField("PO on Net %", default=0, blank=True, null=True)
    po_od  = models.FloatField("PO on OD %",  default=0, blank=True, null=True)
    po_tp  = models.FloatField("PO on TP %",  default=0, blank=True, null=True)

    # Extra flat amount fields (ye naye wale hain)
    po_net_extra = models.FloatField("PO on Net Extra (+)", default=0, blank=True, null=True)
    po_od_extra  = models.FloatField("PO on OD Extra (+)",  default=0, blank=True, null=True)
    po_tp_extra  = models.FloatField("PO on TP Extra (+)",  default=0, blank=True, null=True)
    # ---- auto-calculated (see calculations.py) ----
    payout = money("Total Payout")
    after_tds = money("After TDS")
    margin = money("Margin")
    g_margin_pct = money("G Margin %")
    cb = money("CB Amount")
    incentive = money("Incentive")
    updated_at = models.DateTimeField(auto_now=True, null=True, editable=False)

    class Meta:
        ordering = ["-date", "-id"]

    def save(self, *args, **kwargs):
        calculate(self)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.uid or self.pk} · {self.insurer}"
