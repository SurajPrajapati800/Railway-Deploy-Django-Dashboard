from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from . import analytics, services
from .models import Policy


def index(request):
    return render(request, "dashboard/index.html")


@require_GET
def api_dashboard(request):
    return JsonResponse(analytics.payload(request.GET))


@require_GET
def api_version(request):
    return JsonResponse({"version": analytics.version()})


@require_POST
def api_upload(request):
    f = request.FILES.get("file")
    if not f:
        return JsonResponse({"ok": False, "error": "No file received."}, status=400)
    try:
        n = services.import_file(f, f.name, append=bool(request.POST.get("append")))
    except Exception as exc:  # show a readable message in the UI
        return JsonResponse({"ok": False, "error": f"Could not read file: {exc}"}, status=400)
    return JsonResponse({"ok": True, "rows": n})


@require_POST
def api_sample(request):
    return JsonResponse({"ok": True, "rows": services.load_sample()})


@require_POST
def api_clear(request):
    Policy.objects.all().delete()
    return JsonResponse({"ok": True})
