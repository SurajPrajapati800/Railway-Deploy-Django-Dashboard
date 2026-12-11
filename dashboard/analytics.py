"""All filtering, aggregation and 'deep analysis' logic lives here."""
from django.db.models import Count, F, Max, Min, Q, Sum
from django.db.models.functions import TruncWeek
from django.utils.dateparse import parse_date

from .models import Policy

FILTER_KEYS = ["ym", "vehicle_type", "insurer", "agent", "pay_mode", "make"]
AMOUNTS = ["net", "gross", "tp", "od", "payout", "margin", "cb", "inc"]
# annotation names are prefixed because they would clash with model field names
SUMS = dict(
    n=Count("id"), s_net=Sum("net"), s_gross=Sum("gross"), s_tp=Sum("tp"), s_od=Sum("od"),
    s_payout=Sum("payout"), s_margin=Sum("margin"), s_cb=Sum("cb"), s_inc=Sum("incentive"),
)


def pct(a, b):
    return (a / b * 100) if b else 0.0


def inr(v):
    a = abs(v)
    if a >= 1e7:
        s = f"{v / 1e7:.2f} Cr"
    elif a >= 1e5:
        s = f"{v / 1e5:.2f} L"
    elif a >= 1e3:
        s = f"{v / 1e3:.1f} K"
    else:
        s = f"{v:.0f}"
    return "₹" + s


def _fix(d):
    for a in AMOUNTS:
        d[a] = float(d.pop("s_" + a, 0) or 0)
    d["n"] = d.get("n", 0) or 0
    d["gm"] = pct(d["margin"], d["net"])
    d["po"] = pct(d["payout"], d["net"])
    return d


def filtered(params):
    qs = Policy.objects.all()
    for k in FILTER_KEYS:
        vals = params.getlist(k)
        if vals:
            qs = qs.filter(**{k + "__in": vals})
    d1, d2 = parse_date(params.get("date_from") or ""), parse_date(params.get("date_to") or "")
    if d1 or d2:
        q = Q()
        if d1:
            q &= Q(date__gte=d1)
        if d2:
            q &= Q(date__lte=d2)
        qs = qs.filter(q | Q(date__isnull=True))
    return qs


def totals(qs):
    return _fix(qs.aggregate(**SUMS))


def group(qs, field):
    out = []
    for r in qs.values(field).annotate(**SUMS).order_by():
        k = r.pop(field)
        r = _fix(r)
        r["k"] = k
        out.append(r)
    return out


def timeline(qs, gran):
    if gran == "d":
        qs = qs.exclude(date=None).annotate(k=F("date"))
    elif gran == "w":
        qs = qs.exclude(date=None).annotate(k=TruncWeek("date"))
    else:
        qs = qs.annotate(k=F("ym"))
    out = []
    for r in qs.values("k").annotate(**SUMS).order_by("k"):
        key = str(r["k"])
        r = _fix(r)
        r["k"] = key
        out.append(r)
    return out


def options():
    return {k: list(Policy.objects.order_by(k).values_list(k, flat=True).distinct()) for k in FILTER_KEYS}


def insights(qs, T):
    if not T["n"]:
        return ["No data for the current filters."]
    L = []
    by_ins = sorted(group(qs, "insurer"), key=lambda x: -x["net"])
    top3 = sum(x["net"] for x in by_ins[:3])
    L.append(f"Top insurer by premium: **{by_ins[0]['k']}** ({inr(by_ins[0]['net'])}, "
             f"{pct(by_ins[0]['net'], T['net']):.1f}% share); top 3 insurers hold {pct(top3, T['net']):.1f}% — "
             f"{'high concentration risk' if top3 / (T['net'] or 1) > 0.7 else 'reasonably diversified'}.")
    q = [x for x in by_ins if x["n"] >= 3]
    if len(q) > 1:
        s = sorted(q, key=lambda x: -x["gm"])
        L.append(f"Best margin %: **{s[0]['k']}** ({s[0]['gm']:.1f}%); weakest: **{s[-1]['k']}** ({s[-1]['gm']:.1f}%). "
                 f"Payout % ranges from {min(x['po'] for x in q):.1f}% to {max(x['po'] for x in q):.1f}%.")
    mo = sorted(group(qs, "ym"), key=lambda x: x["k"])
    if len(mo) > 1:
        best = max(mo, key=lambda x: x["margin"])
        last, prev = mo[-1], mo[-2]
        g_net = pct(last["net"] - prev["net"], prev["net"])
        g_mar = pct(last["margin"] - prev["margin"], abs(prev["margin"]))
        L.append(f"Best month: **{best['k']}** ({inr(best['margin'])} margin). Latest month {last['k']} vs {prev['k']}: "
                 f"premium {'▲' if g_net >= 0 else '▼'} {g_net:.1f}%, margin {'▲' if g_mar >= 0 else '▼'} {g_mar:.1f}%.")
    ag = sorted(group(qs, "agent"), key=lambda x: -x["margin"])
    L.append(f"{len(ag)} agents active. Top: **{ag[0]['k']}** contributes {pct(ag[0]['margin'], T['margin']):.1f}% of total margin; "
             f"top 3 agents = {pct(sum(x['margin'] for x in ag[:3]), T['margin']):.1f}%.")
    loss = qs.filter(margin__lt=0).aggregate(c=Count("id"), s=Sum("margin"))
    if loss["c"]:
        L.append(f"**{loss['c']} loss-making policies** ({pct(loss['c'], T['n']):.1f}%) with total drag of {inr(loss['s'] or 0)}.")
    else:
        L.append("No loss-making policies in this view.")
    L.append(f"Business mix: TP {pct(T['tp'], T['tp'] + T['od']):.1f}% vs OD {pct(T['od'], T['tp'] + T['od']):.1f}%. "
             "OD-heavy mix usually earns higher payout/margin.")
    md = sorted(group(qs, "pay_mode"), key=lambda x: -x["n"])
    L.append(f"Most used payment mode: **{md[0]['k']}** ({pct(md[0]['n'], T['n']):.1f}% of policies).")
    vt = sorted(group(qs, "vehicle_type"), key=lambda x: -x["gm"])
    L.append(f"Most profitable vehicle type by margin %: **{vt[0]['k']}** ({vt[0]['gm']:.1f}%); "
             f"lowest: **{vt[-1]['k']}** ({vt[-1]['gm']:.1f}%).")
    leak = T["cb"] + T["inc"]
    L.append(f"Cost leakage: CB + incentive = {inr(leak)} ({pct(leak, T['net']):.1f}% of net); "
             f"margin after this is {pct(T['margin'] - leak, T['net']):.1f}%.")
    return L


def version():
    """Changes whenever a record is added / edited / deleted (used by the live refresh)."""
    a = Policy.objects.aggregate(c=Count("id"), i=Max("id"), m=Max("updated_at"))
    return f"{a['c']}-{a['i']}-{a['m'].isoformat() if a['m'] else ''}"


def payload(params):
    total = Policy.objects.count()
    if not total:
        return {"total": 0, "version": version()}
    qs = filtered(params)
    T = totals(qs)
    dim = params.get("dim") if params.get("dim") in FILTER_KEYS else "insurer"
    gran = params.get("gran") if params.get("gran") in ("d", "w", "m") else "m"
    rng = Policy.objects.aggregate(mn=Min("date"), mx=Max("date"))
    insurers = sorted(group(qs, "insurer"), key=lambda x: -x["net"])
    vehicles = sorted(group(qs, "vehicle_type"), key=lambda x: -x["net"])
    agents = sorted(group(qs, "agent"), key=lambda x: -x["margin"])[:10]
    table = group(qs, dim)
    for r in table:
        r["share"] = pct(r["net"], T["net"])
        r["avg"] = r["margin"] / r["n"] if r["n"] else 0
    return {
        "total": total, "count": T["n"], "version": version(),
        "date_min": rng["mn"].isoformat() if rng["mn"] else "",
        "date_max": rng["mx"].isoformat() if rng["mx"] else "",
        "options": options(), "kpis": T, "timeline": timeline(qs, gran),
        "vehicles": vehicles, "insurers": insurers, "agents": agents,
        "table": table[:300], "insights": insights(qs, T),
    }
