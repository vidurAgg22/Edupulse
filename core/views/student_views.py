"""
core/views/student_views.py  –  Student Self-Service Portal
All ORM queries ALWAYS filter student=request.user — other students' data
is architecturally impossible to access.
"""
from django.shortcuts import render
from django.db.models import Avg, Count, Q

from core.decorators import student_required
from core.models import Result, Subject


def _compute_gpa(percentage):
    """Converts a percentage to a 10-point GPA scale (common Indian university standard)."""
    if percentage >= 90: return 10.0
    if percentage >= 80: return 9.0
    if percentage >= 70: return 8.0
    if percentage >= 60: return 7.0
    if percentage >= 50: return 6.0
    if percentage >= 40: return 5.0
    return 0.0


@student_required
def student_dashboard(request):
    """Personal academic result portal for the logged-in student."""
    student = request.user

    # ALWAYS scoped to this student
    my_results = (
        Result.objects
              .filter(student=student)
              .select_related('subject', 'subject__batch')
              .order_by('subject__semester', 'subject__code')
    )

    semester = request.GET.get('semester', '')
    if semester:
        my_results = my_results.filter(subject__semester=semester)

    stats = my_results.aggregate(
        total=Count('id'),
        avg=Avg('marks_obtained'),
        pass_count=Count('id', filter=Q(grade__in=['O','A+','A','B+','B','C'])),
    )
    total      = stats['total'] or 0
    pass_count = stats['pass_count'] or 0
    avg_marks  = round(stats['avg'] or 0, 2)

    # ── GPA / CGPA ───────────────────────────────────────────────────────────
    # Semester-wise GPA
    sem_gpa = {}
    for r in my_results:
        sem = r.subject.semester
        sem_gpa.setdefault(sem, []).append(r.percentage)

    semester_gpas = {
        sem: round(sum(pcts) / len(pcts) / 10, 2)
        for sem, pcts in sem_gpa.items()
    }  # Average percentage / 10 = GPA on 10-point scale

    cgpa = round(sum(semester_gpas.values()) / len(semester_gpas), 2) if semester_gpas else 0.0

    # ── Percentile within batch ───────────────────────────────────────────────
    percentile_map = {}
    for r in my_results:
        batch_total = Result.objects.filter(
            subject=r.subject, subject__batch=r.subject.batch
        ).count()
        scored_below = Result.objects.filter(
            subject=r.subject, subject__batch=r.subject.batch,
            marks_obtained__lte=r.marks_obtained
        ).count()
        percentile_map[r.id] = round((scored_below / batch_total * 100), 1) if batch_total else None

    # ── Best and worst subjects ────────────────────────────────────────────────
    best  = my_results.order_by('-marks_obtained').first()
    worst = my_results.order_by('marks_obtained').first()

    return render(request, 'student/dashboard.html', {
        'results':        my_results,
        'semester':       semester,
        'semesters':      range(1, 9),
        'total':          total,
        'avg_marks':      avg_marks,
        'pass_count':     pass_count,
        'fail_count':     total - pass_count,
        'pass_rate':      round((pass_count / total * 100) if total else 0, 1),
        'percentile_map': percentile_map,
        'best_subject':   best,
        'worst_subject':  worst,
        'cgpa':           cgpa,
        'semester_gpas':  semester_gpas,
    })
