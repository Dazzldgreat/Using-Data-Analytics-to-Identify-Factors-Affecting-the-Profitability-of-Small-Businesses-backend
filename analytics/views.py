import json
from functools import wraps

from django.conf import settings
from django.db import transaction
from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from django.views.static import serve

from .models import Business, Organization
from .services import (
    INDUSTRY_CHOICES, MAX_ROWS, MAX_UPLOAD_BYTES, assess_business, build_analytics, clean_business, parse_csv,
    sample_rows,
)

SESSION_KEY = "workspace_id"
MIN_OWN_BENCHMARK = 10


# ---------------------------------------------------------------- helpers

def _error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def _body(request):
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("Request body must be valid JSON.") from None
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")
    return data


def _text(data, key, max_length, required=False, label=None):
    value = str(data.get(key) or "").strip()
    label = label or key.replace("_", " ")
    if required and not value:
        raise ValueError(f"Enter {label}.")
    if len(value) > max_length:
        raise ValueError(f"{label.capitalize()} must be {max_length} characters or fewer.")
    return value


def _get_workspace(request):
    """Return this browser's workspace, creating one on first visit. No account is needed."""
    workspace_id = request.session.get(SESSION_KEY)
    workspace = Organization.objects.filter(id=workspace_id).first() if workspace_id else None
    if workspace is None:
        workspace = Organization.objects.create()
        request.session[SESSION_KEY] = workspace.id
    return workspace


def workspace_view_wrapper(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        request.workspace = _get_workspace(request)
        try:
            return view(request, *args, **kwargs)
        except ValueError as error:
            return _error(str(error))
    return wrapper


def _workspace_payload(workspace):
    return {
        "id": workspace.id,
        "name": workspace.name,
        "sector": workspace.sector,
        "location": workspace.location,
        "created_at": workspace.created_at.isoformat(),
        "businesses": workspace.businesses.count(),
        "industries": INDUSTRY_CHOICES,
    }


def _business_rows(workspace):
    return [
        {
            "id": business.id,
            "name": business.name,
            "industry": business.industry,
            "revenue": float(business.revenue),
            "expenses": float(business.expenses),
            "marketing_spend": float(business.marketing_spend),
            "employees": business.employees,
            "business_age": business.business_age,
        }
        for business in workspace.businesses.all()
    ]


def _analytics_response(workspace, **extra):
    payload = build_analytics(_business_rows(workspace))
    payload.update(extra)
    return JsonResponse(payload)


def _save_rows(workspace, rows, replace):
    with transaction.atomic():
        if replace:
            workspace.businesses.all().delete()
        Business.objects.bulk_create([Business(organization=workspace, **row) for row in rows])


# ---------------------------------------------------------------- workspace

@require_http_methods(["GET", "PATCH"])
@ensure_csrf_cookie
@workspace_view_wrapper
def workspace_view(request):
    workspace = request.workspace
    if request.method == "PATCH":
        data = _body(request)
        workspace.name = _text(data, "name", 120, required=True, label="an organization name")
        workspace.sector = _text(data, "sector", 80)
        workspace.location = _text(data, "location", 120)
        workspace.save()
    return JsonResponse(_workspace_payload(workspace))


# ---------------------------------------------------------------- analysis

@require_POST
@workspace_view_wrapper
def assess_view(request):
    """Analyse one business. Optionally saves it to the workspace dataset."""
    data = _body(request)
    row = clean_business(data, label="Business")
    own_rows = _business_rows(request.workspace)
    if len(own_rows) >= MIN_OWN_BENCHMARK:
        reference = own_rows
        source = f"your saved data ({len(own_rows)} businesses)"
    else:
        reference = sample_rows()
        source = f"the Nigerian SME benchmark ({len(reference)} businesses)"
    result = assess_business(row, reference, source)
    if data.get("save"):
        if len(own_rows) >= MAX_ROWS:
            raise ValueError(f"You can store up to {MAX_ROWS} businesses.")
        business = Business.objects.create(organization=request.workspace, **row)
        result["saved_id"] = business.id
        result["message"] = f"{business} was analysed and saved to your data."
    return JsonResponse(result)


@require_GET
@workspace_view_wrapper
def analytics_data(request):
    return _analytics_response(request.workspace)


@require_POST
@workspace_view_wrapper
def upload_dataset(request):
    uploaded = request.FILES.get("file")
    replace = request.POST.get("mode", "replace") != "append"
    if uploaded is None:
        return _error("Select a CSV file to upload.")
    if uploaded.size > MAX_UPLOAD_BYTES:
        return _error("CSV uploads must be 5 MB or smaller.", status=413)
    if not uploaded.name.lower().endswith(".csv"):
        return _error("Upload a file with the .csv extension.")
    existing = 0 if replace else request.workspace.businesses.count()
    raw = uploaded.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    try:
        rows = parse_csv(text, max_rows=MAX_ROWS - existing)
    except ValueError as error:
        if existing and "no more than" in str(error):
            return _error(f"You can store up to {MAX_ROWS} businesses and {existing} are already saved. "
                          f"Replace the data or upload fewer rows.")
        return _error(str(error))
    _save_rows(request.workspace, rows, replace)
    action = "replaced your data with" if replace else "added"
    return _analytics_response(request.workspace, message=f"{uploaded.name}: {action} {len(rows)} businesses.")


@require_POST
@workspace_view_wrapper
def load_sample_view(request):
    _save_rows(request.workspace, sample_rows(), replace=True)
    return _analytics_response(request.workspace, message="Sample Nigerian SME dataset loaded.")


@require_POST
@workspace_view_wrapper
def clear_businesses_view(request):
    request.workspace.businesses.all().delete()
    return _analytics_response(request.workspace, message="All business records were deleted.")


@require_POST
@workspace_view_wrapper
def create_business_view(request):
    if request.workspace.businesses.count() >= MAX_ROWS:
        return _error(f"You can store up to {MAX_ROWS} businesses.")
    row = clean_business(_body(request), label="Business")
    business = Business.objects.create(organization=request.workspace, **row)
    return _analytics_response(request.workspace, message=f"{business} was added.")


@require_http_methods(["PUT", "DELETE"])
@workspace_view_wrapper
def business_detail_view(request, business_id):
    business = request.workspace.businesses.filter(id=business_id).first()
    if business is None:
        return _error("Business not found.", status=404)
    if request.method == "DELETE":
        label = str(business)
        business.delete()
        return _analytics_response(request.workspace, message=f"{label} was deleted.")
    row = clean_business(_body(request), label="Business")
    for field, value in row.items():
        setattr(business, field, value)
    business.save()
    return _analytics_response(request.workspace, message=f"{business} was updated.")


# ---------------------------------------------------------------- frontend (production build)

def frontend_view(request, path=""):
    """Serve the built React app (frontend/dist) so the whole product runs from Django."""
    dist = settings.FRONTEND_DIST
    if path and (dist / path).is_file():
        return serve(request, path, document_root=dist)
    index = dist / "index.html"
    if not index.is_file():
        if path:
            raise Http404("Not found.")
        # API-only deployment (e.g. Render): a simple health/status response at the root URL.
        return JsonResponse({
            "service": "Profitly API",
            "status": "ok",
            "currency": "NGN",
            "endpoints": ["/api/workspace/", "/api/assess/", "/api/analytics/"],
        })
    return FileResponse(index.open("rb"), content_type="text/html")
