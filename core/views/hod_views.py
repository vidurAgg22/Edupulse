"""
core/views/hod_views.py  –  HOD / Management Dashboard & Subject Drill-Down
"""
from django.shortcuts import render, get_object_or_404
from django.db.models import Avg, Count, Q, Max, Min

from core.decorators import hod_required
from core.models import Result, Subject, Batch


@hod_required
def hod_dashboard(request):
    """Institution-wide performance overview with batch comparison."""
    batches  = Batch.objects.all()
    batch_id = request.GET.get('batch', '')
    semester = request.GET.get('semester', '')

    qs = Result.objects.all()
    if batch_id:
        qs = qs.filter(subject__batch_id=batch_id)
    if semester:
        qs = qs.filter(subject__semester=semester)

    stats = qs.aggregate(
        total=Count('id'),
        avg=Avg('marks_obtained'),
        pass_count=Count('id', filter=Q(grade__in=['O', 'A+', 'A', 'B+', 'B', 'C'])),
    )
    total      = stats['total'] or 0
    pass_count = stats['pass_count'] or 0

    # Batch-wise averages for comparison table
    batch_stats = (
        Result.objects.values('subject__batch__id', 'subject__batch__name')
              .annotate(avg=Avg('marks_obtained'), count=Count('id'))
              .order_by('-avg')
    )

    # Subject list filtered by selected batch — clickable for drill-down
    subjects_qs = Subject.objects.select_related('batch', 'faculty').order_by('semester', 'code')
    if batch_id:
        subjects_qs = subjects_qs.filter(batch_id=batch_id)

    return render(request, 'hod/dashboard.html', {
        'batches':     batches,
        'batch_id':    batch_id,
        'semester':    semester,
        'semesters':   range(1, 9),
        'total':       total,
        'avg_marks':   round(stats['avg'] or 0, 2),
        'pass_count':  pass_count,
        'fail_count':  total - pass_count,
        'pass_rate':   round((pass_count / total * 100) if total else 0, 1),
        'batch_stats': batch_stats,
        'subjects':    subjects_qs,
    })


@hod_required
def hod_subject_detail(request, subject_id):
    """All student results for a specific subject — HOD drill-down."""
    subject = get_object_or_404(Subject, id=subject_id)

    results = (
        Result.objects
              .filter(subject=subject)
              .select_related('student')
              .order_by('-marks_obtained')
    )

    stats = results.aggregate(
        total=Count('id'),
        avg=Avg('marks_obtained'),
        pass_count=Count('id', filter=Q(grade__in=['O', 'A+', 'A', 'B+', 'B', 'C'])),
        highest=Max('marks_obtained'),
        lowest=Min('marks_obtained'),
    )
    total      = stats['total'] or 0
    pass_count = stats['pass_count'] or 0

    return render(request, 'hod/subject_detail.html', {
        'subject':    subject,
        'results':    results,
        'total':      total,
        'avg':        round(stats['avg'] or 0, 2),
        'pass_count': pass_count,
        'fail_count': total - pass_count,
        'pass_rate':  round((pass_count / total * 100) if total else 0, 1),
        'highest':    stats['highest'],
        'lowest':     stats['lowest'],
    })
