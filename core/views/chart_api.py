"""
core/views/chart_api.py  –  JSON API Endpoints for Google Charts
Fixed: Decimal → float conversion so JSON sends real numbers, not strings.
Fixed: Scatter chart tooltip removed (incompatible with arrayToDataTable).
"""

from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q
from core.models import Result, Subject, Batch


def _get_filters(request):
    return {
        'semester':   request.GET.get('semester', ''),
        'subject_id': request.GET.get('subject', ''),
        'batch_id':   request.GET.get('batch', ''),
        'start_date': request.GET.get('start_date', ''),
        'end_date':   request.GET.get('end_date', ''),
    }


def _apply_filters(qs, filters, user):
    try:
        role = user.profile.role
    except Exception:
        return qs.none()

    if role == 'student':
        qs = qs.filter(student=user)
    elif role == 'faculty':
        qs = qs.filter(subject__faculty=user)

    if filters.get('semester'):
        qs = qs.filter(subject__semester=filters['semester'])
    if filters.get('subject_id'):
        qs = qs.filter(subject_id=filters['subject_id'])
    if filters.get('batch_id'):
        qs = qs.filter(subject__batch_id=filters['batch_id'])
    if filters.get('start_date'):
        qs = qs.filter(exam_date__gte=filters['start_date'])
    if filters.get('end_date'):
        qs = qs.filter(exam_date__lte=filters['end_date'])
    return qs


def _safe_float(value):
    """Converts Decimal/None to a plain Python float for JSON serialization."""
    if value is None:
        return 0.0
    return round(float(value), 2)


# ── PIE CHART: Pass/Fail ──────────────────────────────────────────────────────
@login_required
def api_pass_fail(request):
    filters = _get_filters(request)
    qs      = _apply_filters(Result.objects.all(), filters, request.user)
    total   = qs.count()
    passed  = qs.filter(grade__in=['O', 'A+', 'A', 'B+', 'B', 'C']).count()
    failed  = total - passed
    data    = [['Status', 'Count'], ['Pass', int(passed)], ['Fail', int(failed)]]
    return JsonResponse({'data': data, 'total': int(total)})


# ── LINE CHART: Semester-wise average marks ───────────────────────────────────
@login_required
def api_semester_trend(request):
    filters = _get_filters(request)
    qs      = _apply_filters(Result.objects.all(), filters, request.user)
    rows    = (
        qs.values('subject__semester')
          .annotate(avg=Avg('marks_obtained'))
          .order_by('subject__semester')
    )
    # First column must be a STRING for Line chart category axis
    # Second column must be a FLOAT (not Decimal) — this was causing the error
    data = [['Semester', 'Average Marks']]
    for row in rows:
        data.append([
            f"Sem {row['subject__semester']}",   # string  ✓
            _safe_float(row['avg'])               # float   ✓
        ])
    return JsonResponse({'data': data})


# ── BAR CHART: Subject-wise average marks ─────────────────────────────────────
@login_required
def api_subject_comparison(request):
    filters = _get_filters(request)
    qs      = _apply_filters(Result.objects.all(), filters, request.user)
    rows    = (
        qs.values('subject__code', 'subject__name')
          .annotate(avg=Avg('marks_obtained'))
          .order_by('-avg')[:15]
    )
    data = [['Subject', 'Average Marks']]
    for row in rows:
        data.append([
            str(row['subject__code']),   # string  ✓
            _safe_float(row['avg'])      # float   ✓
        ])
    return JsonResponse({'data': data})


# ── COLUMN CHART: Grade distribution ─────────────────────────────────────────
@login_required
def api_grade_distribution(request):
    filters    = _get_filters(request)
    qs         = _apply_filters(Result.objects.all(), filters, request.user)
    grade_order = ['O', 'A+', 'A', 'B+', 'B', 'C', 'F']
    grade_data  = {g: 0 for g in grade_order}
    for row in qs.values('grade').annotate(count=Count('id')):
        if row['grade'] in grade_data:
            grade_data[row['grade']] = int(row['count'])
    data = [['Grade', 'Count']] + [[g, grade_data[g]] for g in grade_order]
    return JsonResponse({'data': data})


# ── SCATTER CHART: Student performance ────────────────────────────────────────
@login_required
def api_student_scatter(request):
    filters = _get_filters(request)
    qs      = _apply_filters(Result.objects.all(), filters, request.user)
    rows    = (
        qs.values('student__username')
          .annotate(avg=Avg('marks_obtained'), count=Count('id'))
          .order_by('student__username')[:50]
    )
    # Scatter chart: BOTH columns must be numbers — no strings on axis #0
    # Column 1: student index (1, 2, 3...)  ← number ✓
    # Column 2: average marks               ← float  ✓
    data = [['Student Index', 'Average Marks']]
    labels = []   # Send labels separately so JS can show them in tooltips
    for i, row in enumerate(rows):
        data.append([
            int(i + 1),                         # number ✓
            _safe_float(row['avg'])              # float  ✓
        ])
        labels.append(row['student__username'])
    return JsonResponse({'data': data, 'labels': labels})


# ── CASCADING FILTER: Subjects by semester ────────────────────────────────────
@login_required
def api_subjects_by_semester(request):
    semester = request.GET.get('semester', '')
    batch_id = request.GET.get('batch', '')
    qs       = Subject.objects.all()
    if semester:
        qs = qs.filter(semester=semester)
    if batch_id:
        qs = qs.filter(batch_id=batch_id)
    try:
        if request.user.profile.role == 'faculty':
            qs = qs.filter(faculty=request.user)
    except Exception:
        pass
    subjects = list(qs.values('id', 'code', 'name'))
    return JsonResponse({'subjects': subjects})


# ── BATCH LIST ────────────────────────────────────────────────────────────────
@login_required
def api_batches(request):
    batches = list(Batch.objects.values('id', 'name', 'department'))
    return JsonResponse({'batches': batches})


# ── SUMMARY STATS ─────────────────────────────────────────────────────────────
@login_required
def api_summary_stats(request):
    filters = _get_filters(request)
    qs      = _apply_filters(Result.objects.all(), filters, request.user)
    stats   = qs.aggregate(
        total=Count('id'),
        avg=Avg('marks_obtained'),
        pass_count=Count('id', filter=Q(grade__in=['O', 'A+', 'A', 'B+', 'B', 'C'])),
    )
    total      = int(stats['total'] or 0)
    pass_count = int(stats['pass_count'] or 0)
    return JsonResponse({
        'total':      total,
        'avg_marks':  _safe_float(stats['avg']),
        'pass_count': pass_count,
        'fail_count': total - pass_count,
        'pass_rate':  round((pass_count / total * 100) if total else 0, 1),
    })
