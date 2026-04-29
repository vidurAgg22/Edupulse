"""
core/views/faculty_views.py  –  Faculty Dashboard & Subject Detail
Faculty RBAC: all queries filter subject__faculty=request.user
"""
import csv as _csv
from django.shortcuts import render, get_object_or_404
from django.http import StreamingHttpResponse
from django.db.models import Avg, Count, Q, Max, Min

from core.decorators import faculty_required
from core.models import Result, Subject, Batch


@faculty_required
def faculty_dashboard(request):
    """Analytics for subjects assigned to this faculty member."""
    my_subjects = Subject.objects.filter(faculty=request.user).select_related('batch')

    selected_subject  = request.GET.get('subject', '')
    selected_semester = request.GET.get('semester', '')

    qs = Result.objects.filter(subject__faculty=request.user)
    if selected_subject:
        qs = qs.filter(subject_id=selected_subject)
    if selected_semester:
        qs = qs.filter(subject__semester=selected_semester)

    stats = qs.aggregate(
        total=Count('id'),
        avg_marks=Avg('marks_obtained'),
        pass_count=Count('id', filter=Q(grade__in=['O', 'A+', 'A', 'B+', 'B', 'C'])),
    )
    total      = stats['total'] or 0
    pass_count = stats['pass_count'] or 0

    return render(request, 'faculty/dashboard.html', {
        'my_subjects':       my_subjects,
        'selected_subject':  selected_subject,
        'selected_semester': selected_semester,
        'semesters':         range(1, 9),
        'total_results':     total,
        'avg_marks':         round(stats['avg_marks'] or 0, 2),
        'pass_count':        pass_count,
        'fail_count':        total - pass_count,
        'pass_rate':         round((pass_count / total * 100) if total else 0, 1),
    })


@faculty_required
def faculty_subject_detail(request, subject_id):
    """All student results for a single subject taught by this faculty."""
    # RBAC: faculty can only access their own subjects
    subject = get_object_or_404(Subject, id=subject_id, faculty=request.user)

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

    return render(request, 'faculty/subject_detail.html', {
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


@faculty_required
def faculty_export_csv(request):
    """Download CSV of results for subjects this faculty teaches only."""
    subject_id = request.GET.get('subject', '')
    semester   = request.GET.get('semester', '')

    qs = (
        Result.objects
              .filter(subject__faculty=request.user)
              .select_related('student', 'subject', 'subject__batch')
              .order_by('subject__semester', 'subject__code', 'student__username')
    )
    if subject_id:
        qs = qs.filter(subject_id=subject_id)
    if semester:
        qs = qs.filter(subject__semester=semester)

    def generate():
        yield 'Student,Subject Code,Subject Name,Semester,Batch,Marks,Max Marks,Percentage,Grade,Exam Date\n'
        for r in qs.iterator():
            yield (
                f'{r.student.username},{r.subject.code},'
                f'"{r.subject.name}",{r.subject.semester},'
                f'"{r.subject.batch.name}",{r.marks_obtained},'
                f'{r.max_marks},{r.percentage}%,{r.grade},{r.exam_date}\n'
            )

    response = StreamingHttpResponse(generate(), content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="my_subject_results.csv"'
    return response
